"""Fixtures for the legacy app tests; see support.py for the helpers."""
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import NullPool

import main
from tests.legacy.support import ADMIN_PERMISSIONS, Context, Seed, csrf, login


@pytest.fixture
def legacy(tmp_path, monkeypatch):
    """A running legacy app on an empty SQLite database. Yields (client, seed)."""
    engine = create_async_engine(f"sqlite+aiosqlite:///{(tmp_path / 'legacy.db').as_posix()}", poolclass=NullPool)
    sessions = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    monkeypatch.setattr(main, "engine", engine)
    monkeypatch.setattr(main, "AsyncSessionLocal", sessions)
    monkeypatch.setattr(main, "ENABLE_DEMO_AUTH", False)
    main.limiter.reset()
    # https: cookies are Secure by default and would not be sent back over http.
    with TestClient(main.app, base_url="https://testserver") as client:
        yield client, Seed(sessions)
    main.limiter.reset()


@pytest.fixture
def admin(legacy):
    """Logged-in organiser with every management permission. Yields (client, seed)."""
    client, seed = legacy
    seed.user("orga", "9000", Context("ADMIN", ADMIN_PERMISSIONS))
    assert login(client, "orga", "9000").status_code == 200
    return client, seed


@pytest.fixture
def setup(admin):
    """A competition with one club, one team, a female and a male gymnast (ids by name)."""
    client, seed = admin
    h = csrf(client)
    ids = {"competition": client.post("/competitions", json={"name": "LKM 2026"}, headers=h).json()["id"],
           "other_competition": client.post("/competitions", json={"name": "Gau 2026"}, headers=h).json()["id"],
           "club": client.post("/clubs", json={"name": "TSV Alpha"}, headers=h).json()["id"],
           "other_club": client.post("/clubs", json={"name": "TV Beta"}, headers=h).json()["id"]}
    ids["team"] = client.post("/teams", json={"name": "TSV Alpha 1", "club_id": ids["club"],
                                              "competition_id": ids["competition"]}, headers=h).json()["id"]
    ids["anna"] = client.post("/gymnasts", json={"name": "Anna Albrecht", "gender": "F", "team_id": ids["team"],
                                                 "birth_year": 2015}, headers=h).json()["id"]
    ids["max"] = client.post("/gymnasts", json={"name": "Max Maier", "gender": "M", "team_id": ids["team"]},
                             headers=h).json()["id"]
    return client, seed, ids
