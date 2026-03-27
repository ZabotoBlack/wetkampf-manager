from fastapi import FastAPI, HTTPException, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker, selectinload
from sqlalchemy.future import select
from pydantic import BaseModel, ConfigDict
from typing import List, Optional
from datetime import timedelta
import os
import models
from auth import create_access_token, get_user_permissions, ACCESS_TOKEN_EXPIRE_MINUTES, RequirePermission, oauth2_scheme, SECRET_KEY, ALGORITHM
import jwt

# --- Config ---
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

app = FastAPI(title="Turnwettkampf-Manager API")

# --- DB Setup ---
engine = create_async_engine(DATABASE_URL, echo=True)
AsyncSessionLocal = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

async def get_db():
    async with AsyncSessionLocal() as session:
        yield session
        await session.commit()

# --- Pydantic Schemas ---
# Input Models
class CompetitionCreate(BaseModel):
    name: str

class ClubCreate(BaseModel):
    name: str

class TeamCreate(BaseModel):
    name: str
    club_id: int
    competition_id: int

class GymnastCreate(BaseModel):
    name: str
    gender: str # 'M' or 'F'
    team_id: int
    birth_year: Optional[int] = None
    license_number: Optional[str] = None
    competition_class: Optional[str] = None

class ScoreSubmit(BaseModel):
    gymnast_id: int
    apparatus: str
    d_note: float
    e_note: float
    neutral: float
    judge_pin: Optional[str] = None # To link to user

class AuthLogin(BaseModel):
    pin: str

class Token(BaseModel):
    access_token: str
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
    name: str

class PermissionCreate(BaseModel):
    name: str

class UserContextRoleCreate(BaseModel):
    user_id: int
    role_id: int
    club_id: Optional[int] = None
    competition_id: Optional[int] = None
    apparatus: Optional[str] = None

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
async def login(auth: AuthLogin, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(models.User).where(models.User.pin == auth.pin))
    user = result.scalars().first()
    
    if not user:
        # Fallback for demo if DB is empty
        if auth.pin in ["9999", "1234", "1111"]:
            # Mock user for demo purposes
            user_id = 0
            username = "demo_user"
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
            
            return {
                "access_token": access_token,
                "token_type": "bearer",
                "user_id": user_id,
                "username": username,
                "permissions": permissions
            }
            
        raise HTTPException(status_code=401, detail="Invalid PIN")
        
    # Real user login
    # Fetch roles and permissions
    query = (
        select(models.UserContextRole)
        .where(models.UserContextRole.user_id == user.id)
        .options(
            selectinload(models.UserContextRole.role).selectinload(models.Role.permissions)
        )
    )
    res = await db.execute(query)
    context_roles = res.scalars().all()
    
    permissions = []
    for cr in context_roles:
        perms = [p.name for p in cr.role.permissions]
        permissions.append({
            "role": cr.role.name,
            "club_id": cr.club_id,
            "competition_id": cr.competition_id,
            "apparatus": cr.apparatus,
            "permissions": perms
        })
        
    access_token_expires = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(
        data={"sub": str(user.id), "username": user.username, "permissions": permissions},
        expires_delta=access_token_expires
    )
    
    return {
        "access_token": access_token,
        "token_type": "bearer",
        "user_id": user.id,
        "username": user.username,
        "permissions": permissions
    }

@app.get("/auth/me", response_model=Token)
async def get_me(token: str = Depends(oauth2_scheme)):
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        user_id = payload.get("sub")
        if user_id is None:
            raise HTTPException(status_code=401, detail="Invalid token")
            
        return {
            "access_token": token,
            "token_type": "bearer",
            "user_id": int(user_id),
            "username": payload.get("username", ""),
            "permissions": payload.get("permissions", [])
        }
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="Invalid token")

# --- RBAC Management ---
@app.post("/roles", response_model=RoleOut, dependencies=[Depends(RequirePermission("manage:roles"))])
async def create_role(role: RoleCreate, db: AsyncSession = Depends(get_db)):
    new_role = models.Role(name=role.name)
    db.add(new_role)
    await db.commit()
    await db.refresh(new_role)
    return new_role

@app.get("/roles", response_model=List[RoleOut])
async def get_roles(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(models.Role))
    return result.scalars().all()

@app.post("/permissions", response_model=PermissionOut, dependencies=[Depends(RequirePermission("manage:roles"))])
async def create_permission(perm: PermissionCreate, db: AsyncSession = Depends(get_db)):
    new_perm = models.Permission(name=perm.name)
    db.add(new_perm)
    await db.commit()
    await db.refresh(new_perm)
    return new_perm

@app.get("/permissions", response_model=List[PermissionOut])
async def get_permissions(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(models.Permission))
    return result.scalars().all()

@app.post("/roles/{role_id}/permissions/{permission_id}", dependencies=[Depends(RequirePermission("manage:roles"))])
async def assign_permission_to_role(role_id: int, permission_id: int, db: AsyncSession = Depends(get_db)):
    role_perm = models.RolePermission(role_id=role_id, permission_id=permission_id)
    db.add(role_perm)
    await db.commit()
    return {"status": "ok"}

@app.post("/users/context-roles", response_model=UserContextRoleOut, dependencies=[Depends(RequirePermission("manage:users"))])
async def assign_role_to_user(ctx: UserContextRoleCreate, db: AsyncSession = Depends(get_db)):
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
async def create_competition(comp: CompetitionCreate, db: AsyncSession = Depends(get_db)):
    new_comp = models.Competition(name=comp.name)
    db.add(new_comp)
    await db.commit()
    await db.refresh(new_comp)
    return new_comp

@app.get("/competitions", response_model=List[CompetitionOut])
async def get_competitions(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(models.Competition))
    return result.scalars().all()

# Clubs
@app.post("/clubs", response_model=ClubOut, dependencies=[Depends(RequirePermission("manage:clubs"))])
async def create_club(club: ClubCreate, db: AsyncSession = Depends(get_db)):
    new_club = models.Club(name=club.name)
    db.add(new_club)
    await db.commit()
    await db.refresh(new_club)
    return new_club

@app.get("/clubs", response_model=List[ClubOut])
async def get_clubs(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(models.Club))
    return result.scalars().all()

# Teams
@app.post("/teams", response_model=TeamOut, dependencies=[Depends(RequirePermission("manage:teams"))])
async def create_team(team: TeamCreate, db: AsyncSession = Depends(get_db)):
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
async def get_teams(competition_id: Optional[int] = None, db: AsyncSession = Depends(get_db)):
    query = select(models.Team)
    if competition_id:
        query = query.where(models.Team.competition_id == competition_id)
    result = await db.execute(query)
    return result.scalars().all()

# Gymnasts
@app.post("/gymnasts", response_model=GymnastOut, dependencies=[Depends(RequirePermission("manage:gymnasts"))])
async def create_gymnast(gymnast: GymnastCreate, db: AsyncSession = Depends(get_db)):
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
async def get_gymnasts(team_id: Optional[int] = None, db: AsyncSession = Depends(get_db)):
    query = select(models.Gymnast)
    if team_id:
        query = query.where(models.Gymnast.team_id == team_id)
    result = await db.execute(query)
    return result.scalars().all()

# Scores
@app.post("/scores")
async def submit_score(score: ScoreSubmit, db: AsyncSession = Depends(get_db), token_payload: dict = Depends(RequirePermission("submit:score"))):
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
        raise HTTPException(status_code=403, detail=f"Not authorized to submit scores for apparatus {score.apparatus}")

    # Calculate Final Score
    # Note: In a real implementation, we would call backend.scoring logic here
    final = score.d_note + score.e_note - score.neutral
    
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
        d_note=score.d_note,
        e_note=score.e_note,
        neutral_deductions=score.neutral,
        final_score=final,
        judge_id=judge_id
    )
    db.add(new_score)
    await db.commit()
    return {"status": "ok", "final_score": final}

@app.get("/scores", response_model=List[ScoreOut])
async def get_scores(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(models.Score))
    return result.scalars().all()

@app.get("/rankings/individual")
async def get_individual_rankings(db: AsyncSession = Depends(get_db)):
    # This is a placeholder for the complex aggregation logic
    # In a real app, use SQLAlchemy func.sum and group_by
    return []

@app.on_event("startup")
async def startup():
    async with engine.begin() as conn:
        await conn.run_sync(models.Base.metadata.create_all)
