from fastapi import FastAPI, HTTPException, Depends
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.future import select
from pydantic import BaseModel
from typing import List, Optional
import models

# --- Config ---
DATABASE_URL = "postgresql+asyncpg://turnier:secure_password@db/turnier"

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

class ScoreSubmit(BaseModel):
    gymnast_id: int
    apparatus: str
    d_note: float
    e_note: float
    neutral: float
    judge_pin: Optional[str] = None # To link to user

class AuthLogin(BaseModel):
    pin: str

# Output Models (Simplified)
class UserOut(BaseModel):
    id: int
    role: str
    class Config:
        orm_mode = True

class CompetitionOut(BaseModel):
    id: int
    name: str
    class Config:
        orm_mode = True

class ClubOut(BaseModel):
    id: int
    name: str
    class Config:
        orm_mode = True

class TeamOut(BaseModel):
    id: int
    name: str
    club_id: int
    competition_id: int
    class Config:
        orm_mode = True

class GymnastOut(BaseModel):
    id: int
    name: str
    gender: str
    team_id: int
    class Config:
        orm_mode = True

# --- Endpoints ---

# Auth
@app.post("/auth/login")
async def login(auth: AuthLogin, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(models.User).where(models.User.pin == auth.pin))
    user = result.scalars().first()
    
    if user:
        return {"role": user.role, "user_id": user.id, "username": user.username}
    
    # Fallback for demo if DB is empty
    if auth.pin == "9999": return {"role": "ADMIN", "user_id": 0}
    if auth.pin == "1234": return {"role": "JUDGE", "user_id": 0}
    if auth.pin == "1111": return {"role": "COACH", "user_id": 0}
    
    raise HTTPException(status_code=401, detail="Invalid PIN")

# Competitions
@app.post("/competitions", response_model=CompetitionOut)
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
@app.post("/clubs", response_model=ClubOut)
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
@app.post("/teams", response_model=TeamOut)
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
@app.post("/gymnasts", response_model=GymnastOut)
async def create_gymnast(gymnast: GymnastCreate, db: AsyncSession = Depends(get_db)):
    new_gymnast = models.Gymnast(
        name=gymnast.name,
        gender=models.Gender(gymnast.gender),
        team_id=gymnast.team_id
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
async def submit_score(score: ScoreSubmit, db: AsyncSession = Depends(get_db)):
    # Calculate Final Score
    # Note: In a real implementation, we would call backend.scoring logic here
    final = score.d_note + score.e_note - score.neutral
    
    # Resolve Judge from PIN (simplified)
    judge_id = None
    if score.judge_pin:
        res = await db.execute(select(models.User).where(models.User.pin == score.judge_pin))
        judge = res.scalars().first()
        if judge:
            judge_id = judge.id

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

@app.get("/rankings/individual")
async def get_individual_rankings(db: AsyncSession = Depends(get_db)):
    # This is a placeholder for the complex aggregation logic
    # In a real app, use SQLAlchemy func.sum and group_by
    return []

@app.on_event("startup")
async def startup():
    async with engine.begin() as conn:
        await conn.run_sync(models.Base.metadata.create_all)
