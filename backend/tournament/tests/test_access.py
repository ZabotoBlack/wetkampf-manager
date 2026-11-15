"""Role-based access to the tournament API (tournament/access.py) and login hardening.

Source: the RBAC concept of the project (copilot-instructions "Preserve RBAC patterns"):
writes need the role permission of the resource; a judge's submit:score is limited to
the apparatus, competition and club of the role context.
"""
import pytest
from rest_framework.test import APIClient

from competition.security import login_limiter
from tournament.models import (
    Club,
    Competition,
    CompetitionMode,
    Gender,
    Gymnast,
    Permission,
    Role,
    RolePermission,
    Team,
    User,
    UserContextRole,
)


@pytest.fixture(autouse=True)
def no_login_failures():
    login_limiter.clear()
    yield
    login_limiter.clear()


def with_role(username, role_name, permissions, **scope):
    user = User.objects.create_user(username=username, password=f"{username}-password-1")
    role, _ = Role.objects.get_or_create(name=role_name)
    for name in permissions:
        RolePermission.objects.get_or_create(role=role, permission=Permission.objects.get_or_create(name=name)[0])
    UserContextRole.objects.create(user=user, role=role, **scope)
    client = APIClient()
    client.force_authenticate(user)
    return client


@pytest.fixture
def world(db):
    lkm = Competition.objects.create(name="LKM", mode=CompetitionMode.LK)
    gau = Competition.objects.create(name="Gau", mode=CompetitionMode.LK)
    alpha, beta = Club.objects.create(name="TSV Alpha"), Club.objects.create(name="TV Beta")
    team = Team.objects.create(name="Alpha 1", club=alpha, competition=lkm)
    anna = Gymnast.objects.create(name="Anna", gender=Gender.FEMALE, team=team)
    return {"lkm": lkm, "gau": gau, "alpha": alpha, "beta": beta, "team": team, "anna": anna}


def score(gymnast, apparatus="Balken"):
    return {"gymnast": gymnast.id, "apparatus": apparatus, "d_note": "4", "e_note": "8", "neutral_deductions": "0"}


@pytest.mark.parametrize("path, body", [
    ("/api/clubs/", {"name": "TV Gamma"}),
    ("/api/competitions/", {"name": "Neu", "mode": "LK"}),
    ("/api/roles/", {"name": "SECRETARY"}),
    ("/api/permissions/", {"name": "print:certificates"}),
])
def test_a_judge_cannot_manage_the_competition(world, path, body):
    judge = with_role("judith", "JUDGE", ["submit:score"])
    assert judge.get(path).status_code == 200                       # reading is fine
    response = judge.post(path, body, format="json")
    assert (response.status_code, response.json()["detail"]) == (403, "Insufficient permissions")


def test_a_coach_registers_teams_and_gymnasts_but_nothing_else(world):
    coach = with_role("coach", "COACH", ["manage:gymnasts", "manage:teams"], club=world["alpha"])
    assert coach.post("/api/teams/", {"name": "Alpha 2", "club": world["alpha"].id,
                                      "competition": world["lkm"].id}, format="json").status_code == 201
    assert coach.post("/api/gymnasts/", {"name": "Berta", "gender": "F", "team": world["team"].id},
                      format="json").status_code == 201
    assert coach.post("/api/scores/", score(world["anna"]), format="json").status_code == 403
    assert coach.delete(f"/api/clubs/{world['alpha'].id}/").status_code == 403


@pytest.mark.parametrize("scope, apparatus, allowed", [
    ({"apparatus": "Balken"}, "Balken", True),
    ({"apparatus": "Balken"}, "Boden", False),
    ({}, "Boden", True),                           # no apparatus in the context: every apparatus
])
def test_judges_score_only_their_apparatus(world, scope, apparatus, allowed):
    judge = with_role("judith", "JUDGE", ["submit:score"], **scope)
    status = judge.post("/api/scores/", score(world["anna"], apparatus), format="json").status_code
    assert status == (201 if allowed else 403)


@pytest.mark.parametrize("field, own, other", [("competition", "lkm", "gau"), ("club", "alpha", "beta")])
def test_judges_score_only_their_competition_and_club(world, field, own, other):
    outsider = with_role("outsider", "JUDGE_O", ["submit:score"], **{field: world[other]})
    assert outsider.post("/api/scores/", score(world["anna"]), format="json").status_code == 403
    insider = with_role("insider", "JUDGE_I", ["submit:score"], **{field: world[own]})
    assert insider.post("/api/scores/", score(world["anna"]), format="json").status_code == 201


def test_score_corrections_stay_in_scope(world):
    judge = with_role("judith", "JUDGE", ["submit:score"], apparatus="Balken")
    created = judge.post("/api/scores/", score(world["anna"]), format="json").json()
    corrected = judge.patch(f"/api/scores/{created['id']}/", {"e_note": "8.5"}, format="json").json()
    assert corrected["final_score"] == "12.500"
    assert judge.patch(f"/api/scores/{created['id']}/", {"apparatus": "Boden"}, format="json").status_code == 403


def test_login_is_rate_limited(db):
    User.objects.create_user(username="judith", password="judith-password-1")
    client = APIClient()
    statuses = [client.post("/api/auth/login", {"username": "judith", "password": "wrong"}, format="json").status_code
                for _ in range(11)]
    assert statuses == [401] * 10 + [429]


def test_login_needs_csrf(db):
    User.objects.create_user(username="judith", password="judith-password-1")
    client = APIClient(enforce_csrf_checks=True)
    body = {"username": "judith", "password": "judith-password-1"}
    assert client.post("/api/auth/login", body, format="json").status_code == 403
    client.get("/api/auth/csrf")
    token = client.cookies["csrftoken"].value
    assert client.post("/api/auth/login", body, format="json", HTTP_X_CSRFTOKEN=token).status_code == 200


@pytest.mark.django_db
@pytest.mark.parametrize("payload", ['"9999"', "[1, 2]", '{"pin": ["9999"]}', '{"username": {"x": 1}}'])
def test_malformed_login_bodies_are_rejected_not_crashing(payload):
    """Found by the DAST scan: a JSON string as body raised AttributeError (500)."""
    response = APIClient().post("/api/auth/login", payload, content_type="application/json")
    assert response.status_code == 400
