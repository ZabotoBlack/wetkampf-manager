import os
import jwt
from datetime import datetime, timedelta, timezone
from typing import Optional, List, Dict, Any
from fastapi import Depends, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy.orm import selectinload
import models

ENV = os.getenv("ENV", "development")
SECRET_KEY = os.getenv("SECRET_KEY")

if ENV.lower() == "development" and not SECRET_KEY:
    SECRET_KEY = "insecure-dev-secret-change-me"

if ENV.lower() != "development" and not SECRET_KEY:
    raise RuntimeError("SECRET_KEY must be set when ENV is not 'development'")
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "15"))
REFRESH_TOKEN_EXPIRE_MINUTES = int(os.getenv("REFRESH_TOKEN_EXPIRE_MINUTES", str(60 * 24 * 7)))
ACCESS_COOKIE_NAME = "access_token"
REFRESH_COOKIE_NAME = "refresh_token"


def _extract_bearer_token(request: Request) -> Optional[str]:
    auth_header = request.headers.get("Authorization")
    if not auth_header:
        return None
    prefix = "Bearer "
    if not auth_header.startswith(prefix):
        return None
    return auth_header[len(prefix):].strip()


def get_request_token(request: Request, cookie_name: str = ACCESS_COOKIE_NAME) -> Optional[str]:
    bearer = _extract_bearer_token(request)
    if bearer:
        return bearer
    return request.cookies.get(cookie_name)

def create_access_token(data: dict, expires_delta: Optional[timedelta] = None):
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.now(timezone.utc) + expires_delta
    else:
        expire = datetime.now(timezone.utc) + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire, "type": "access"})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt


def create_refresh_token(data: dict, expires_delta: Optional[timedelta] = None):
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.now(timezone.utc) + expires_delta
    else:
        expire = datetime.now(timezone.utc) + timedelta(minutes=REFRESH_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire, "type": "refresh"})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt


def decode_token(token: str, expected_type: str = "access") -> dict:
    payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
    token_type = payload.get("type")
    if token_type != expected_type:
        raise jwt.InvalidTokenError("Invalid token type")
    return payload

async def get_current_user(request: Request, db: AsyncSession = None):
    # This is a placeholder, db dependency needs to be passed properly from main.py
    # We will inject db in the actual route or dependency wrapper
    token = get_request_token(request)
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if not token:
        raise credentials_exception
    try:
        payload = decode_token(token, expected_type="access")
        user_id: str = payload.get("sub")
        if user_id is None:
            raise credentials_exception
    except jwt.InvalidTokenError:
        raise credentials_exception
    
    if db is None:
        return payload # Just return payload if db is not provided
        
    result = await db.execute(select(models.User).where(models.User.id == int(user_id)))
    user = result.scalars().first()
    if user is None:
        raise credentials_exception
    return user

async def get_user_permissions(user_id: int, db: AsyncSession) -> List[Dict[str, Any]]:
    # Fetch user context roles with roles and permissions
    query = (
        select(models.UserContextRole)
        .where(models.UserContextRole.user_id == user_id)
        .options(
            selectinload(models.UserContextRole.role).selectinload(models.Role.permissions)
        )
    )
    result = await db.execute(query)
    context_roles = result.scalars().all()
    
    permissions_list = []
    for cr in context_roles:
        perms = [p.name for p in cr.role.permissions]
        permissions_list.append({
            "role": cr.role.name,
            "club_id": cr.club_id,
            "competition_id": cr.competition_id,
            "apparatus": cr.apparatus,
            "permissions": perms
        })
        
    return permissions_list

class RequirePermission:
    def __init__(self, permission: str):
        self.permission = permission

    async def __call__(self, request: Request):
        # In a real app, we would fetch the user and check permissions against the DB
        # For performance, permissions can be encoded in the JWT payload
        token = get_request_token(request)
        credentials_exception = HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )
        if not token:
            raise credentials_exception
        try:
            payload = decode_token(token, expected_type="access")
            user_perms = payload.get("permissions", [])
            
            # Check if the required permission is in any of the user's contexts
            has_perm = False
            for ctx in user_perms:
                if self.permission in ctx.get("permissions", []):
                    has_perm = True
                    break
                    
            if not has_perm:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Insufficient permissions"
                )
            return payload
        except jwt.InvalidTokenError:
            raise credentials_exception
