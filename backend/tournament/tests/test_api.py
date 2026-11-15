"""HTTP API of the tournament app (/api/...): auth, CRUD, filters, rankings, demo seed."""

import pytest
from django.core.management import call_command
from rest_framework.test import APIClient

from tournament.models import (
    Club,
    Competition,
    CompetitionMode,
    Gender,
    Gymnast,
    Score,
    Team,
    User,
)


@pytest.fixture
def client():
    return APIClient()


@pytest.fixture
def admin(db):
    return User.objects.create_superuser(username="orga", password="orga-password-123")


@pytest.fixture
def logged_in(client, admin):
    client.force_authenticate(admin)
    return client


@pytest.fixture
def setup(db):
    competition = Competition.objects.create(name="LKM 2026", mode=CompetitionMode.LK)
    other = Competition.objects.create(name="Gau 2026", mode=CompetitionMode.LK)
    club = Club.objects.create(name="TSV Alpha")
    team = Team.objects.create(name="TSV Alpha 1", club=club, competition=competition)
    team_b = Team.objects.create(name="TSV Alpha 2", club=club, competition=other)
    anna = Gymnast.objects.create(name="Anna", gender=Gender.FEMALE, team=team)
    berta = Gymnast.objects.create(name="Berta", gender=Gender.FEMALE, team=team)
    return {"competition": competition, "other": other, "club": club, "team": team, "team_b": team_b,
            "anna": anna, "berta": berta}


def test_health_is_public(client):
    assert client.get("/api/health").json() == {"status": "ok"}


def test_csrf_endpoint_sets_the_cookie(client):
    response = client.get("/api/auth/csrf")
    assert response.status_code == 200 and "csrftoken" in response.cookies


@pytest.mark.django_db
@pytest.mark.parametrize("path", ["/api/clubs/", "/api/competitions/", "/api/teams/", "/api/gymnasts/",
                                  "/api/scores/", "/api/rankings/individual", "/api/rankings/team"])
def test_data_needs_a_login(client, path):
    assert client.get(path).status_code in (401, 403)


@pytest.mark.django_db
def test_login_with_password_then_me_then_logout(client, admin):
    assert client.post("/api/auth/login", {"username": "orga", "password": "wrong"}, format="json").status_code == 401
    response = client.post("/api/auth/login", {"username": "orga", "password": "orga-password-123"}, format="json")
    assert response.status_code == 200
    body = response.json()
    assert body["username"] == "orga" and body["permissions"][0]["role"] == "ADMIN"
    assert client.get("/api/auth/me").json()["user_id"] == admin.id
    assert client.post("/api/auth/logout").status_code == 204
    assert client.get("/api/auth/me").status_code == 401


@pytest.mark.django_db
def test_login_with_pin(client):
    User.objects.create_user(username="judith", pin="4711")
    assert client.post("/api/auth/login", {"pin": "0000"}, format="json").status_code == 401
    assert client.post("/api/auth/login", {"pin": "4711"}, format="json").json()["username"] == "judith"


@pytest.mark.django_db
def test_login_without_credentials(client):
    assert client.post("/api/auth/login", {}, format="json").status_code == 401


def test_create_and_list_structure(logged_in, db):
    club = logged_in.post("/api/clubs/", {"name": "TV Beta"}, format="json").json()
    competition = logged_in.post("/api/competitions/", {"name": "LKM", "mode": "LK"}, format="json").json()
    team = logged_in.post("/api/teams/", {"name": "TV Beta 1", "club": club["id"],
                                          "competition": competition["id"]}, format="json")
    assert team.status_code == 201
    assert [c["name"] for c in logged_in.get("/api/clubs/").json()] == ["TV Beta"]


def test_filters(logged_in, setup):
    teams = logged_in.get("/api/teams/", {"competition_id": setup["competition"].id}).json()
    assert [t["name"] for t in teams] == ["TSV Alpha 1"]
    gymnasts = logged_in.get("/api/gymnasts/", {"team_id": setup["team"].id}).json()
    assert sorted(g["name"] for g in gymnasts) == ["Anna", "Berta"]


def test_score_apparatus_must_fit_the_gender(logged_in, setup, admin):
    bad = logged_in.post("/api/scores/", {"gymnast": setup["anna"].id, "apparatus": "Ringe",
                                          "d_note": "4", "e_note": "8", "neutral_deductions": "0"}, format="json")
    assert bad.status_code == 400
    good = logged_in.post("/api/scores/", {"gymnast": setup["anna"].id, "apparatus": "Balken",
                                           "d_note": "4", "e_note": "8", "neutral_deductions": "0"}, format="json")
    assert good.status_code == 201
    assert Score.objects.get().judge == admin


def test_individual_ranking(logged_in, setup):
    Score.objects.create(gymnast=setup["anna"], apparatus="Balken", d_note=4, e_note=8)
    Score.objects.create(gymnast=setup["berta"], apparatus="Balken", d_note=5, e_note=8)
    ranking = logged_in.get("/api/rankings/individual").json()
    assert [(r["name"], r["total_score"]) for r in ranking[:2]] == [("Berta", 13.0), ("Anna", 12.0)]


def test_team_ranking_counts_the_best_n_per_apparatus(logged_in, setup):
    for gymnast, d in ((setup["anna"], 4), (setup["berta"], 5)):
        Score.objects.create(gymnast=gymnast, apparatus="Balken", d_note=d, e_note=8)
    ranking = {t["name"]: t["total_score"] for t in logged_in.get("/api/rankings/team", {"top_n": 1}).json()}
    assert ranking == {"TSV Alpha 1": 13.0, "TSV Alpha 2": 0.0}
    assert logged_in.get("/api/rankings/team", {"top_n": "drei"}).status_code == 400


@pytest.mark.django_db
def test_seed_demo_creates_users_roles_and_a_competition():
    call_command("seed_demo")
    call_command("seed_demo")                         # running it twice is harmless
    assert {u.username for u in User.objects.all()} == {"admin", "judge", "coach"}
    assert Competition.objects.get().name == "Demo-Wettkampf 2026"
    assert Gymnast.objects.count() == 1
