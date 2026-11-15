from sqlalchemy import Column, Integer, String, Float, ForeignKey, Enum, DateTime, Boolean
from sqlalchemy.orm import relationship, declarative_base
import enum
import datetime

Base = declarative_base()


def utc_now_naive() -> datetime.datetime:
    """Current UTC time for the timezone-less DateTime columns (stored as UTC)."""
    return datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)

class Gender(str, enum.Enum):
    MALE = "M"
    FEMALE = "F"

class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True, index=True)
    username = Column(String, unique=True, index=True)
    pin = Column(String, unique=True, index=True) # Simple auth
    password_hash = Column(String, nullable=True) # For future real passwords
    
    # Relationships
    context_roles = relationship("UserContextRole", back_populates="user")
    scores_judged = relationship("Score", back_populates="judge")
    refresh_sessions = relationship("RefreshSession", back_populates="user")


class RefreshSession(Base):
    __tablename__ = "refresh_sessions"
    id = Column(Integer, primary_key=True, index=True)
    token_id = Column(String, unique=True, index=True, nullable=False)
    subject = Column(String, index=True, nullable=False)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    expires_at = Column(DateTime(timezone=True), nullable=False, index=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.datetime.now(datetime.timezone.utc), nullable=False)
    revoked = Column(Boolean, default=False, index=True, nullable=False)
    revoked_at = Column(DateTime(timezone=True), nullable=True)

    user = relationship("User", back_populates="refresh_sessions")

class Role(Base):
    __tablename__ = "roles"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, unique=True, index=True) # e.g. "ADMIN", "COACH", "JUDGE", "COMPETITION_ADMIN", "HEAD_JUDGE"
    
    permissions = relationship("Permission", secondary="role_permissions", back_populates="roles")

class Permission(Base):
    __tablename__ = "permissions"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, unique=True, index=True) # e.g. "submit:e_note", "manage:squads"
    
    roles = relationship("Role", secondary="role_permissions", back_populates="permissions")

class RolePermission(Base):
    __tablename__ = "role_permissions"
    role_id = Column(Integer, ForeignKey("roles.id"), primary_key=True)
    permission_id = Column(Integer, ForeignKey("permissions.id"), primary_key=True)

class UserContextRole(Base):
    __tablename__ = "user_context_roles"
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"))
    role_id = Column(Integer, ForeignKey("roles.id"))
    club_id = Column(Integer, ForeignKey("clubs.id"), nullable=True)
    competition_id = Column(Integer, ForeignKey("competitions.id"), nullable=True)
    apparatus = Column(String, nullable=True) # e.g. "Boden"
    
    user = relationship("User", back_populates="context_roles")
    role = relationship("Role")
    club = relationship("Club")
    competition = relationship("Competition")

class Competition(Base):
    __tablename__ = "competitions"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String)
    date = Column(DateTime, default=utc_now_naive)
    active = Column(Boolean, default=True)
    
    teams = relationship("Team", back_populates="competition")

class Club(Base):
    __tablename__ = "clubs"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, unique=True, index=True)
    teams = relationship("Team", back_populates="club")

class Team(Base):
    __tablename__ = "teams"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String)
    
    club_id = Column(Integer, ForeignKey("clubs.id"))
    club = relationship("Club", back_populates="teams")
    
    competition_id = Column(Integer, ForeignKey("competitions.id"))
    competition = relationship("Competition", back_populates="teams")
    
    gymnasts = relationship("Gymnast", back_populates="team")

class Squad(Base):
    __tablename__ = "squads"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String) # e.g. "Riege 1"
    starting_apparatus = Column(String) # e.g. "Boden"
    
    competition_id = Column(Integer, ForeignKey("competitions.id"))
    competition = relationship("Competition")
    
    gymnasts = relationship("Gymnast", back_populates="squad")

class Gymnast(Base):
    __tablename__ = "gymnasts"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String)
    gender = Column(Enum(Gender))
    birth_year = Column(Integer, nullable=True)
    license_number = Column(String, nullable=True)
    competition_class = Column(String, nullable=True)
    
    team_id = Column(Integer, ForeignKey("teams.id"))
    team = relationship("Team", back_populates="gymnasts")
    
    squad_id = Column(Integer, ForeignKey("squads.id"), nullable=True)
    squad = relationship("Squad", back_populates="gymnasts")
    
    scores = relationship("Score", back_populates="gymnast")

class Score(Base):
    __tablename__ = "scores"
    id = Column(Integer, primary_key=True, index=True)
    gymnast_id = Column(Integer, ForeignKey("gymnasts.id"))
    apparatus = Column(String) # e.g. "Boden"
    
    # Scoring components
    d_note = Column(Float, default=0.0)
    e_note = Column(Float, default=0.0) 
    neutral_deductions = Column(Float, default=0.0)
    final_score = Column(Float, nullable=False)
    
    timestamp = Column(DateTime, default=utc_now_naive)
    
    judge_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    judge = relationship("User", back_populates="scores_judged")
    
    gymnast = relationship("Gymnast", back_populates="scores")
