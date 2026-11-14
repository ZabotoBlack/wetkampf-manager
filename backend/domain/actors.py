"""Who acts. Authentication happens outside the domain; seat actors come only from
``JudgingDesk.login`` and are re-validated by the desk on every call."""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class Role(str, Enum):
    ORGANISER = "organiser"     # Wettkampfleitung
    CLUB = "club"               # Meldeverantwortliche of one club
    HEAD_JUDGE = "head_judge"   # Kampfrichtereinsatzleitung
    APPEALS = "appeals"         # Schiedsgericht
    SECRETARY = "secretary"     # Rechenbüro (paper fallback)
    JUDGE = "judge"             # a seat on an apparatus panel (D1, D2, E1–E4)


@dataclass(frozen=True)
class Actor:
    role: Role
    name: str
    club: str | None = None
    apparatus: str | None = None
    durchgang: int | None = None
    panel: str | None = None
    seat: str | None = None
    seat_roles: frozenset[str] = frozenset()
    session: str | None = None

    @classmethod
    def organiser(cls, name: str) -> "Actor":
        return cls(Role.ORGANISER, name)

    @classmethod
    def club_admin(cls, club: str, name: str) -> "Actor":
        return cls(Role.CLUB, name, club=club)

    @classmethod
    def head_judge(cls, name: str) -> "Actor":
        return cls(Role.HEAD_JUDGE, name)

    @classmethod
    def appeals(cls, name: str) -> "Actor":
        return cls(Role.APPEALS, name)

    @classmethod
    def secretary(cls, name: str) -> "Actor":
        return cls(Role.SECRETARY, name)
