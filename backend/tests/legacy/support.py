"""Helpers for the legacy app tests (backend/main.py: /auth, /roles, /competitions, /scores …).

The legacy app talks to its database through ``main.engine`` / ``main.AsyncSessionLocal``.
Each test swaps them for a fresh SQLite file, so tests never touch Postgres and never
share state. Users have no HTTP endpoint and are seeded directly (``seed``).
"""
from __future__ import annotations

import asyncio
import datetime as dt
from dataclasses import dataclass, field
from typing import Any

from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select

import models

ADMIN_PERMISSIONS = ["manage:squads", "submit:score", "manage:gymnasts", "manage:competitions",
                     "manage:clubs", "manage:teams", "manage:users", "manage:roles"]


@dataclass
class Context:
    """One role assignment: role name, its permissions and the optional scope."""
    role: str
    permissions: list[str]
    club_id: int | None = None
    competition_id: int | None = None
    apparatus: str | None = None


@dataclass
class Seed:
    """Direct database access for arranging and inspecting state."""
    sessions: Any
    _roles: dict[str, int] = field(default_factory=dict)

    def run(self, work):
        async def go():
            async with self.sessions() as session:
                result = await work(session)
                await session.commit()
                return result
        return asyncio.run(go())

    def user(self, username: str, pin: str | None = "1234", *contexts: Context,
             password_hash: str | None = None) -> int:
        async def work(session: AsyncSession) -> int:
            user = models.User(username=username, pin=pin, password_hash=password_hash)
            session.add(user)
            await session.flush()
            for ctx in contexts:
                role = (await session.execute(select(models.Role).where(models.Role.name == ctx.role))).scalars().first()
                if role is None:
                    role = models.Role(name=ctx.role)
                    session.add(role)
                    await session.flush()
                for name in ctx.permissions:
                    perm = (await session.execute(select(models.Permission).where(models.Permission.name == name))).scalars().first()
                    if perm is None:
                        perm = models.Permission(name=name)
                        session.add(perm)
                        await session.flush()
                    if await session.get(models.RolePermission, {"role_id": role.id, "permission_id": perm.id}) is None:
                        session.add(models.RolePermission(role_id=role.id, permission_id=perm.id))
                session.add(models.UserContextRole(user_id=user.id, role_id=role.id, club_id=ctx.club_id,
                                                   competition_id=ctx.competition_id, apparatus=ctx.apparatus))
            await session.flush()
            return user.id
        return self.run(work)

    def get(self, model, **where) -> list:
        async def work(session: AsyncSession):
            query = select(model)
            for column, value in where.items():
                query = query.where(getattr(model, column) == value)
            return list((await session.execute(query)).scalars().all())
        return self.run(work)

    def add(self, obj) -> int:
        async def work(session: AsyncSession):
            session.add(obj)
            await session.flush()
            return obj.id
        return self.run(work)

    def refresh_session(self, token_id: str, *, expires_in: dt.timedelta, revoked: bool = False) -> None:
        now = dt.datetime.now(dt.timezone.utc)
        self.add(models.RefreshSession(token_id=token_id, subject="1", user_id=None, expires_at=now + expires_in,
                                       revoked=revoked, revoked_at=now if revoked else None))


def login(client: TestClient, username: str, pin: str = "1234"):
    client.cookies.clear()
    return client.post("/auth/login", json={"username": username, "pin": pin})


def csrf(client: TestClient) -> dict:
    return {"X-CSRF-Token": client.cookies.get("csrf_token") or ""}
