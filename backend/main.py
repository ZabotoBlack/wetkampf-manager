from fastapi import FastAPI, HTTPException, Depends, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker, selectinload
from sqlalchemy.future import select
from pydantic import BaseModel, ConfigDict, Field
from decimal import Decimal
from typing import List, Optional
from datetime import datetime, timedelta, timezone
from contextlib import asynccontextmanager
import secrets
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address
from sqlalchemy.exc import IntegrityError
import bcrypt
import jwt
import logging
import os
import models
from scoring import ScoringService
from api import create_api
from api.security import DUMMY_HASH, hash_password, verify_password
from domain.scoring import final_score
from auth import (
    ACCESS_COOKIE_NAME,
    ACCESS_TOKEN_EXPIRE_MINUTES,
    DEV_SECRET_KEY,
    REFRESH_COOKIE_NAME,
    REFRESH_TOKEN_EXPIRE_MINUTES,
    RequirePermission,
    SECRET_KEY,
    create_access_token,
    create_refresh_token,
    decode_token,
    get_request_token,
    get_user_permissions,
)

# --- Config ---
ENV = os.getenv("ENV", "development").lower()
DEBUG = os.getenv("DEBUG", "false").lower() == "true"
IS_PRODUCTION = ENV == "production"
ENABLE_DEMO_AUTH = os.getenv("ENABLE_DEMO_AUTH", "false").lower() == "true" and not IS_PRODUCTION
COOKIE_SECURE = os.getenv("COOKIE_SECURE", "true").lower() == "true"
CSRF_COOKIE_NAME = "csrf_token"
CSRF_HEADER_NAME = "X-CSRF-Token"
CORS_ORIGINS = [
    origin.strip()
    for origin in os.getenv("CORS_ORIGINS", "http://localhost:3000").split(",")
    if origin.strip()
]

# Prefer a full DATABASE_URL from environment/secret store.
DATABASE_URL = os.getenv("DATABASE_URL")
if not DATABASE_URL:
    # Dev-only fallback: no embedded real secret; set DB_PASSWORD in env when needed.
    db_user = os.getenv("DB_USER", "turnier")
    db_password = os.getenv("DB_PASSWORD", "")
    db_host = os.getenv("DB_HOST", "localhost")
    db_port = os.getenv("DB_PORT", "5432")
    db_name = os.getenv("DB_NAME", "turnier")

    if db_password:
        DATABASE_URL = f"postgresql+asyncpg://{db_user}:{db_password}@{db_host}:{db_port}/{db_name}"
    else:
        DATABASE_URL = f"postgresql+asyncpg://{db_user}@{db_host}:{db_port}/{db_name}"

limiter = Limiter(key_func=get_remote_address)
logger = logging.getLogger(__name__)

# --- DB Setup ---
engine = create_async_engine(DATABASE_URL, echo=DEBUG)
AsyncSessionLocal = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


@asynccontextmanager
async def lifespan(_: FastAPI):
    if IS_PRODUCTION:
        if SECRET_KEY == DEV_SECRET_KEY or len(SECRET_KEY) < 32:
            raise RuntimeError("SECRET_KEY must be set to a strong value in production")
        if ENABLE_DEMO_AUTH:
            raise RuntimeError("ENABLE_DEMO_AUTH cannot be enabled in production")

    async with engine.begin() as conn:
        await conn.run_sync(models.Base.metadata.create_all)

    async with AsyncSessionLocal() as session:
        await cleanup_expired_refresh_sessions(session)
        await session.commit()

    yield


app = FastAPI(title="Turnwettkampf-Manager API", lifespan=lifespan)
# Competition workflow API v2 (domain rules + command journal), see backend/api/.
app.mount("/api", create_api())
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)


async def _conflict(_: Request, __: IntegrityError):
    # Unique names (roles, permissions, clubs …) and references: the request clashes with stored data.
    return JSONResponse(status_code=409, content={"detail": "Conflicts with existing data"})


app.add_exception_handler(IntegrityError, _conflict)
app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization", "X-CSRF-Token"],
)

async def get_db():
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


def set_auth_cookies(response: Response, access_token: str, refresh_token: str):
    csrf_token = secrets.token_urlsafe(32)

    response.set_cookie(
        key=ACCESS_COOKIE_NAME,
        value=access_token,
        httponly=True,
        secure=COOKIE_SECURE,
        samesite="lax",
        max_age=ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        path="/",
    )
    response.set_cookie(
        key=REFRESH_COOKIE_NAME,
        value=refresh_token,
        httponly=True,
        secure=COOKIE_SECURE,
        samesite="lax",
        max_age=REFRESH_TOKEN_EXPIRE_MINUTES * 60,
        path="/auth",
    )
    response.set_cookie(
        key=CSRF_COOKIE_NAME,
        value=csrf_token,
        httponly=False,
        secure=COOKIE_SECURE,
        samesite="lax",
        max_age=REFRESH_TOKEN_EXPIRE_MINUTES * 60,
        path="/",
    )


def clear_auth_cookies(response: Response):
    response.delete_cookie(ACCESS_COOKIE_NAME, path="/")
    response.delete_cookie(REFRESH_COOKIE_NAME, path="/auth")
    response.delete_cookie(CSRF_COOKIE_NAME, path="/")


def get_authenticated_payload(request: Request) -> dict:
    token = get_request_token(request, cookie_name=ACCESS_COOKIE_NAME)
    if not token:
        raise HTTPException(status_code=401, detail="Could not validate credentials")
    try:
        return decode_token(token, expected_type="access")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="Could not validate credentials")


def require_csrf(request: Request):
    cookie_token = request.cookies.get(CSRF_COOKIE_NAME)
    header_token = request.headers.get(CSRF_HEADER_NAME)
    if not cookie_token or not header_token or cookie_token != header_token:
        raise HTTPException(status_code=403, detail="Invalid CSRF token")


def _check_pin(user: Optional[models.User], pin: str) -> bool:
    """Verify a login PIN. Stored form: scrypt hash (current), bcrypt hash (older
    installations) or plain PIN (seeded users). Older forms are upgraded to scrypt and
    the plain PIN is removed on the first successful login."""
    if user is None:
        verify_password(pin, DUMMY_HASH)          # same work as for a wrong PIN
        return False
    stored = user.password_hash
    if stored and stored.startswith("scrypt$"):
        return verify_password(pin, stored)
    if stored and stored.startswith("$2"):
        ok = bcrypt.checkpw(pin.encode(), stored.encode())
    elif stored is None and user.pin:
        ok = secrets.compare_digest(user.pin, pin)
    else:
        ok = False
    if ok:
        user.password_hash = hash_password(pin)
        user.pin = None
    return ok


def _as_utc(value: datetime) -> datetime:
    """SQLite returns naive datetimes; they are stored as UTC."""
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


async def create_refresh_session(db: AsyncSession, token_id: str, subject: str, user_id: Optional[int]):
    session = models.RefreshSession(
        token_id=token_id,
        subject=subject,
        user_id=user_id,
        expires_at=datetime.now(timezone.utc) + timedelta(minutes=REFRESH_TOKEN_EXPIRE_MINUTES),
        revoked=False,
    )
    db.add(session)


async def revoke_refresh_session(db: AsyncSession, token_id: str):
    result = await db.execute(
        select(models.RefreshSession).where(models.RefreshSession.token_id == token_id)
    )
    session = result.scalars().first()
    if session and not session.revoked:
        session.revoked = True
        session.revoked_at = datetime.now(timezone.utc)


async def cleanup_expired_refresh_sessions(db: AsyncSession) -> int:
    now = datetime.now(timezone.utc)
    result = await db.execute(
        select(models.RefreshSession).where(
            (models.RefreshSession.expires_at <= now) |
            (models.RefreshSession.revoked.is_(True) & models.RefreshSession.revoked_at.is_not(None))
        )
    )
    stale_sessions = result.scalars().all()
    for session in stale_sessions:
        await db.delete(session)
    return len(stale_sessions)

# --- Pydantic Schemas ---
# Input Models
class CompetitionCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=128)

class ClubCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=128)

class TeamCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=128)
    club_id: int = Field(..., gt=0)
    competition_id: int = Field(..., gt=0)

class GymnastCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=128)
    gender: str = Field(..., pattern=r"^(M|F)$")
    team_id: int = Field(..., gt=0)
    birth_year: Optional[int] = Field(None, ge=1900, le=2100)
    license_number: Optional[str] = Field(None, min_length=1, max_length=64)
    competition_class: Optional[str] = Field(None, min_length=1, max_length=64)

class ScoreSubmit(BaseModel):
    gymnast_id: int = Field(..., gt=0)
    apparatus: str = Field(..., min_length=1, max_length=64)
    # Exact points (max. 3 decimals), computed by domain.scoring like everywhere else.
    d_note: Decimal = Field(..., ge=0, le=20, decimal_places=3)
    e_note: Decimal = Field(..., ge=0, le=10, decimal_places=3)
    neutral: Decimal = Field(..., ge=0, le=20, decimal_places=3)
    judge_pin: Optional[str] = None # To link to user

class AuthLogin(BaseModel):
    username: str = Field(..., min_length=2, max_length=64)
    pin: str = Field(..., min_length=4, max_length=4, pattern=r"^[0-9]{4}$")

class Token(BaseModel):
    access_token: Optional[str] = None
    token_type: str
    user_id: int
    username: str
    permissions: List[dict]

# Output Models (Simplified)
class UserOut(BaseModel):
    id: int
    role: str
    model_config = ConfigDict(from_attributes=True)

class CompetitionOut(BaseModel):
    id: int
    name: str
    model_config = ConfigDict(from_attributes=True)

class ClubOut(BaseModel):
    id: int
    name: str
    model_config = ConfigDict(from_attributes=True)

class TeamOut(BaseModel):
    id: int
    name: str
    club_id: int
    competition_id: int
    model_config = ConfigDict(from_attributes=True)

class GymnastOut(BaseModel):
    id: int
    name: str
    gender: str
    team_id: int
    birth_year: Optional[int] = None
    license_number: Optional[str] = None
    competition_class: Optional[str] = None
    model_config = ConfigDict(from_attributes=True)

class RoleCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=64)

class PermissionCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=64)

class UserContextRoleCreate(BaseModel):
    user_id: int = Field(..., gt=0)
    role_id: int = Field(..., gt=0)
    club_id: Optional[int] = None
    competition_id: Optional[int] = None
    apparatus: Optional[str] = Field(None, min_length=1, max_length=64)

class RoleOut(BaseModel):
    id: int
    name: str
    model_config = ConfigDict(from_attributes=True)

class PermissionOut(BaseModel):
    id: int
    name: str
    model_config = ConfigDict(from_attributes=True)

class UserContextRoleOut(BaseModel):
    id: int
    user_id: int
    role_id: int
    club_id: Optional[int] = None
    competition_id: Optional[int] = None
    apparatus: Optional[str] = None
    model_config = ConfigDict(from_attributes=True)

class ScoreOut(BaseModel):
    id: int
    gymnast_id: int
    apparatus: str
    d_note: float
    e_note: float
    neutral_deductions: float
    final_score: float
    judge_id: Optional[int] = None
    model_config = ConfigDict(from_attributes=True)

# --- Endpoints ---

# Auth
@app.post("/auth/login", response_model=Token)
@limiter.limit("10/minute")
async def login(request: Request, response: Response, auth: AuthLogin, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(models.User).where(models.User.username == auth.username))
    user = result.scalars().first()
    authenticated = _check_pin(user, auth.pin)

    if not authenticated:
        # Demo auth is explicit opt-in and never enabled in production.
        if ENABLE_DEMO_AUTH and auth.pin in ["9999", "1234", "1111"]:
            # Mock user for demo purposes
            user_id = 0
            username = auth.username
            role_name = "ADMIN" if auth.pin == "9999" else "JUDGE" if auth.pin == "1234" else "COACH"

            demo_permissions_by_role = {
                "ADMIN": [
                    "manage:squads",
                    "submit:score",
                    "manage:gymnasts",
                    "manage:competitions",
                    "manage:clubs",
                    "manage:teams",
                    "manage:users",
                    "manage:roles"
                ],
                "JUDGE": [
                    "submit:score"
                ],
                "COACH": [
                    "manage:squads",
                    "manage:gymnasts",
                    "manage:teams"
                ]
            }
            
            # Create a mock permission payload
            permissions = [{
                "role": role_name,
                "club_id": None,
                "competition_id": None,
                "apparatus": None,
                "permissions": demo_permissions_by_role[role_name]
            }]
            
            access_token_expires = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
            access_token = create_access_token(
                data={"sub": str(user_id), "username": username, "permissions": permissions},
                expires_delta=access_token_expires
            )
            refresh_token = create_refresh_token(
                data={
                    "sub": str(user_id),
                    "username": username,
                    "jti": secrets.token_urlsafe(24),
                }
            )

            demo_refresh_payload = decode_token(refresh_token, expected_type="refresh")
            await create_refresh_session(
                db,
                token_id=demo_refresh_payload["jti"],
                subject=str(user_id),
                user_id=None,
            )

            set_auth_cookies(response, access_token, refresh_token)
            
            return {
                "access_token": None,
                "token_type": "bearer",
                "user_id": user_id,
                "username": username,
                "permissions": permissions
            }
            
        raise HTTPException(status_code=401, detail="Invalid credentials")
        
    permissions = await get_user_permissions(user.id, db)
    access_token_expires = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(
        data={"sub": str(user.id), "username": user.username, "permissions": permissions},
        expires_delta=access_token_expires
    )
    refresh_token = create_refresh_token(
        data={
            "sub": str(user.id),
            "username": user.username,
            "jti": secrets.token_urlsafe(24),
        }
    )

    refresh_payload = decode_token(refresh_token, expected_type="refresh")
    await create_refresh_session(
        db,
        token_id=refresh_payload["jti"],
        subject=str(user.id),
        user_id=user.id,
    )

    set_auth_cookies(response, access_token, refresh_token)
    
    return {
        "access_token": None,
        "token_type": "bearer",
        "user_id": user.id,
        "username": user.username,
        "permissions": permissions
    }

@app.get("/auth/me", response_model=Token)
async def get_me(request: Request, response: Response):
    try:
        token = get_request_token(request, cookie_name=ACCESS_COOKIE_NAME)
        if not token:
            raise HTTPException(status_code=401, detail="Invalid token")
        payload = decode_token(token, expected_type="access")
        user_id = payload.get("sub")
        if user_id is None:
            raise HTTPException(status_code=401, detail="Invalid token")

        if not request.cookies.get(CSRF_COOKIE_NAME):
            response.set_cookie(
                key=CSRF_COOKIE_NAME,
                value=secrets.token_urlsafe(32),
                httponly=False,
                secure=COOKIE_SECURE,
                samesite="lax",
                max_age=REFRESH_TOKEN_EXPIRE_MINUTES * 60,
                path="/",
            )
            
        return {
            "access_token": None,
            "token_type": "bearer",
            "user_id": int(user_id),
            "username": payload.get("username", ""),
            "permissions": payload.get("permissions", [])
        }
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="Invalid token")


@app.post("/auth/refresh", response_model=Token)
@limiter.limit("5/minute")
async def refresh_auth(request: Request, response: Response, db: AsyncSession = Depends(get_db)):
    refresh_token = request.cookies.get(REFRESH_COOKIE_NAME)
    if not refresh_token:
        raise HTTPException(status_code=401, detail="Invalid token")

    try:
        payload = decode_token(refresh_token, expected_type="refresh")
        user_id = payload.get("sub")
        token_id = payload.get("jti")
        if user_id is None:
            raise HTTPException(status_code=401, detail="Invalid token")
        if not token_id:
            raise HTTPException(status_code=401, detail="Invalid token")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="Invalid token")

    refresh_session_result = await db.execute(
        select(models.RefreshSession).where(
            models.RefreshSession.token_id == token_id,
            models.RefreshSession.revoked.is_(False),
        )
    )
    refresh_session = refresh_session_result.scalars().first()
    if not refresh_session:
        raise HTTPException(status_code=401, detail="Invalid token")
    if _as_utc(refresh_session.expires_at) <= datetime.now(timezone.utc):
        refresh_session.revoked = True
        refresh_session.revoked_at = datetime.now(timezone.utc)
        await db.commit()       # get_db rolls back on the exception below; keep the revocation
        raise HTTPException(status_code=401, detail="Invalid token")

    username = payload.get("username", "")
    permissions = await get_user_permissions(int(user_id), db) if int(user_id) > 0 else []

    access_token = create_access_token(
        data={"sub": str(user_id), "username": username, "permissions": permissions},
        expires_delta=timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES),
    )
    await revoke_refresh_session(db, token_id)

    rotated_refresh_token = create_refresh_token(
        data={
            "sub": str(user_id),
            "username": username,
            "jti": secrets.token_urlsafe(24),
        }
    )
    rotated_refresh_payload = decode_token(rotated_refresh_token, expected_type="refresh")
    persisted_user_id = int(user_id) if int(user_id) > 0 else None
    await create_refresh_session(
        db,
        token_id=rotated_refresh_payload["jti"],
        subject=str(user_id),
        user_id=persisted_user_id,
    )

    set_auth_cookies(response, access_token, rotated_refresh_token)

    return {
        "access_token": None,
        "token_type": "bearer",
        "user_id": int(user_id),
        "username": username,
        "permissions": permissions,
    }


@app.post("/auth/logout")
async def logout(request: Request, response: Response, db: AsyncSession = Depends(get_db), _: None = Depends(require_csrf)):
    refresh_token = request.cookies.get(REFRESH_COOKIE_NAME)
    if refresh_token:
        try:
            payload = decode_token(refresh_token, expected_type="refresh")
            token_id = payload.get("jti")
            if token_id:
                await revoke_refresh_session(db, token_id)
        except jwt.InvalidTokenError:
            logger.warning("logout received invalid refresh token")

    clear_auth_cookies(response)
    return {"status": "ok"}


@app.post("/auth/sessions/cleanup", dependencies=[Depends(RequirePermission("manage:users"))])
@limiter.limit("10/hour")
async def cleanup_refresh_sessions_endpoint(request: Request, db: AsyncSession = Depends(get_db), _: None = Depends(require_csrf)):
    deleted = await cleanup_expired_refresh_sessions(db)
    return {"status": "ok", "deleted": deleted}

# --- RBAC Management ---
@app.post("/roles", response_model=RoleOut, dependencies=[Depends(RequirePermission("manage:roles"))])
async def create_role(role: RoleCreate, db: AsyncSession = Depends(get_db), _: None = Depends(require_csrf)):
    new_role = models.Role(name=role.name)
    db.add(new_role)
    await db.commit()
    await db.refresh(new_role)
    return new_role

@app.get("/roles", response_model=List[RoleOut])
async def get_roles(db: AsyncSession = Depends(get_db), _: dict = Depends(get_authenticated_payload)):
    result = await db.execute(select(models.Role))
    return result.scalars().all()

@app.post("/permissions", response_model=PermissionOut, dependencies=[Depends(RequirePermission("manage:roles"))])
async def create_permission(perm: PermissionCreate, db: AsyncSession = Depends(get_db), _: None = Depends(require_csrf)):
    new_perm = models.Permission(name=perm.name)
    db.add(new_perm)
    await db.commit()
    await db.refresh(new_perm)
    return new_perm

@app.get("/permissions", response_model=List[PermissionOut])
async def get_permissions(db: AsyncSession = Depends(get_db), _: dict = Depends(get_authenticated_payload)):
    result = await db.execute(select(models.Permission))
    return result.scalars().all()

@app.post("/roles/{role_id}/permissions/{permission_id}", dependencies=[Depends(RequirePermission("manage:roles"))])
async def assign_permission_to_role(role_id: int, permission_id: int, db: AsyncSession = Depends(get_db), _: None = Depends(require_csrf)):
    if role_id < 1 or permission_id < 1:
        raise HTTPException(status_code=400, detail="Invalid role or permission id")

    role = await db.get(models.Role, role_id)
    if not role:
        raise HTTPException(status_code=404, detail="Role not found")

    permission = await db.get(models.Permission, permission_id)
    if not permission:
        raise HTTPException(status_code=404, detail="Permission not found")

    existing = await db.get(models.RolePermission, {"role_id": role_id, "permission_id": permission_id})
    if existing:
        return {"status": "ok"}

    role_perm = models.RolePermission(role_id=role_id, permission_id=permission_id)
    db.add(role_perm)
    await db.commit()
    return {"status": "ok"}

@app.post("/users/context-roles", response_model=UserContextRoleOut, dependencies=[Depends(RequirePermission("manage:users"))])
async def assign_role_to_user(ctx: UserContextRoleCreate, db: AsyncSession = Depends(get_db), _: None = Depends(require_csrf)):
    new_ctx = models.UserContextRole(
        user_id=ctx.user_id,
        role_id=ctx.role_id,
        club_id=ctx.club_id,
        competition_id=ctx.competition_id,
        apparatus=ctx.apparatus
    )
    db.add(new_ctx)
    await db.commit()
    await db.refresh(new_ctx)
    return new_ctx

# Competitions
@app.post("/competitions", response_model=CompetitionOut, dependencies=[Depends(RequirePermission("manage:competitions"))])
async def create_competition(comp: CompetitionCreate, db: AsyncSession = Depends(get_db), _: None = Depends(require_csrf)):
    new_comp = models.Competition(name=comp.name)
    db.add(new_comp)
    await db.commit()
    await db.refresh(new_comp)
    return new_comp

@app.get("/competitions", response_model=List[CompetitionOut])
async def get_competitions(db: AsyncSession = Depends(get_db), _: dict = Depends(get_authenticated_payload)):
    result = await db.execute(select(models.Competition))
    return result.scalars().all()

# Clubs
@app.post("/clubs", response_model=ClubOut, dependencies=[Depends(RequirePermission("manage:clubs"))])
async def create_club(club: ClubCreate, db: AsyncSession = Depends(get_db), _: None = Depends(require_csrf)):
    new_club = models.Club(name=club.name)
    db.add(new_club)
    await db.commit()
    await db.refresh(new_club)
    return new_club

@app.get("/clubs", response_model=List[ClubOut])
async def get_clubs(db: AsyncSession = Depends(get_db), _: dict = Depends(get_authenticated_payload)):
    result = await db.execute(select(models.Club))
    return result.scalars().all()

# Teams
@app.post("/teams", response_model=TeamOut, dependencies=[Depends(RequirePermission("manage:teams"))])
async def create_team(team: TeamCreate, db: AsyncSession = Depends(get_db), _: None = Depends(require_csrf)):
    new_team = models.Team(
        name=team.name, 
        club_id=team.club_id, 
        competition_id=team.competition_id
    )
    db.add(new_team)
    await db.commit()
    await db.refresh(new_team)
    return new_team

@app.get("/teams", response_model=List[TeamOut])
async def get_teams(competition_id: Optional[int] = None, db: AsyncSession = Depends(get_db), _: dict = Depends(get_authenticated_payload)):
    if competition_id is not None and (competition_id < 1 or competition_id > 2147483647):
        raise HTTPException(status_code=400, detail="Invalid competition_id")
    query = select(models.Team)
    if competition_id:
        query = query.where(models.Team.competition_id == competition_id)
    result = await db.execute(query)
    return result.scalars().all()

# Gymnasts
@app.post("/gymnasts", response_model=GymnastOut, dependencies=[Depends(RequirePermission("manage:gymnasts"))])
async def create_gymnast(gymnast: GymnastCreate, db: AsyncSession = Depends(get_db), _: None = Depends(require_csrf)):
    new_gymnast = models.Gymnast(
        name=gymnast.name,
        gender=models.Gender(gymnast.gender),
        team_id=gymnast.team_id,
        birth_year=gymnast.birth_year,
        license_number=gymnast.license_number,
        competition_class=gymnast.competition_class
    )
    db.add(new_gymnast)
    await db.commit()
    await db.refresh(new_gymnast)
    return new_gymnast

@app.get("/gymnasts", response_model=List[GymnastOut])
async def get_gymnasts(team_id: Optional[int] = None, db: AsyncSession = Depends(get_db), _: dict = Depends(get_authenticated_payload)):
    if team_id is not None and (team_id < 1 or team_id > 2147483647):
        raise HTTPException(status_code=400, detail="Invalid team_id")
    query = select(models.Gymnast)
    if team_id:
        query = query.where(models.Gymnast.team_id == team_id)
    result = await db.execute(query)
    return result.scalars().all()

# Scores
@app.post("/scores")
@limiter.limit("60/minute")
async def submit_score(request: Request, score: ScoreSubmit, db: AsyncSession = Depends(get_db), token_payload: dict = Depends(RequirePermission("submit:score")), _: None = Depends(require_csrf)):
    # Context-aware check: Does the user have "submit:score" for this specific apparatus?
    user_perms = token_payload.get("permissions", [])
    has_context_perm = False
    for ctx in user_perms:
        if "submit:score" in ctx.get("permissions", []):
            # If apparatus is specified in context, it must match. If None, it's a global permission.
            if not ctx.get("apparatus") or ctx.get("apparatus") == score.apparatus:
                has_context_perm = True
                break
                
    if not has_context_perm:
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    gymnast_result = await db.execute(
        select(models.Gymnast)
        .where(models.Gymnast.id == score.gymnast_id)
        .options(selectinload(models.Gymnast.team))
    )
    gymnast = gymnast_result.scalars().first()
    if not gymnast:
        raise HTTPException(status_code=404, detail="Gymnast not found")

    if gymnast.team is None:
        raise HTTPException(status_code=400, detail="Gymnast has no assigned team")

    if not ScoringService.validate_gender_apparatus(gymnast.gender, score.apparatus):
        raise HTTPException(status_code=400, detail="Apparatus not valid for gymnast")

    submit_contexts = [ctx for ctx in user_perms if "submit:score" in ctx.get("permissions", [])]
    allowed_competitions = {
        ctx.get("competition_id") for ctx in submit_contexts if ctx.get("competition_id") is not None
    }
    allowed_clubs = {
        ctx.get("club_id") for ctx in submit_contexts if ctx.get("club_id") is not None
    }

    if allowed_competitions and gymnast.team.competition_id not in allowed_competitions:
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    if allowed_clubs and gymnast.team.club_id not in allowed_clubs:
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    result = final_score(score.d_note, score.e_note, score.neutral)
    
    # Resolve judge from token only when it points to a real persisted user.
    judge_id = None
    judge_sub = token_payload.get("sub")
    if judge_sub is not None:
        try:
            candidate_judge_id = int(judge_sub)
            if candidate_judge_id > 0:
                user_exists = await db.execute(
                    select(models.User.id).where(models.User.id == candidate_judge_id)
                )
                if user_exists.scalar_one_or_none() is not None:
                    judge_id = candidate_judge_id
        except (TypeError, ValueError):
            judge_id = None

    new_score = models.Score(
        gymnast_id=score.gymnast_id,
        apparatus=score.apparatus,
        d_note=float(result.d),
        e_note=float(result.e),
        neutral_deductions=float(result.neutral),
        final_score=float(result.final),
        judge_id=judge_id
    )
    db.add(new_score)
    await db.commit()
    return {"status": "ok", "final_score": float(result.final)}

@app.get("/scores", response_model=List[ScoreOut])
async def get_scores(skip: int = 0, limit: int = 100, db: AsyncSession = Depends(get_db), _: dict = Depends(get_authenticated_payload)):
    if skip < 0:
        raise HTTPException(status_code=400, detail="Invalid skip")
    if limit < 1 or limit > 500:
        raise HTTPException(status_code=400, detail="Invalid limit")

    result = await db.execute(select(models.Score).offset(skip).limit(limit))
    return result.scalars().all()

@app.get("/rankings/individual")
async def get_individual_rankings(db: AsyncSession = Depends(get_db), _: dict = Depends(get_authenticated_payload)):
    # This is a placeholder for the complex aggregation logic
    # In a real app, use SQLAlchemy func.sum and group_by
    return []


@app.get("/health")
async def health():
    return {"status": "ok", "environment": ENV}
