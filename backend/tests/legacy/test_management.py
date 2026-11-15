"""Legacy app: roles and permissions (RBAC), competitions, clubs, teams, gymnasts.

Source: .github/copilot-instructions.md (management routes are protected with
RequirePermission, permissions are scoped per club/competition/apparatus), README
"Security Notes" (CSRF on state-changing requests). Conflicting writes answer 409, as
in the competition API v2.
"""
import pytest

from tests.legacy.support import Context, csrf, login

READ_ENDPOINTS = ["/roles", "/permissions", "/competitions", "/clubs", "/teams", "/gymnasts", "/scores",
                  "/rankings/individual", "/auth/me"]


@pytest.mark.parametrize("path", READ_ENDPOINTS)
def test_reading_needs_a_login(legacy, path):
    client, _ = legacy
    assert client.get(path).status_code == 401


def test_health_is_public(legacy):
    client, _ = legacy
    assert client.get("/health").json() == {"status": "ok", "environment": "development"}


@pytest.mark.parametrize("path, body", [
    ("/roles", {"name": "SECRETARY"}),
    ("/permissions", {"name": "print:certificates"}),
    ("/competitions", {"name": "LKM 2026"}),
    ("/clubs", {"name": "TSV Alpha"}),
    ("/users/context-roles", {"user_id": 1, "role_id": 1}),
])
def test_writes_need_login_permission_and_csrf(legacy, path, body):
    client, seed = legacy
    assert client.post(path, json=body).status_code == 401
    seed.user("judith", "1234", Context("JUDGE", ["submit:score"]))
    login(client, "judith")
    response = client.post(path, json=body, headers=csrf(client))
    assert (response.status_code, response.json()) == (403, {"detail": "Insufficient permissions"})
    seed.user("orga", "9000", Context("ADMIN", ["manage:roles", "manage:competitions", "manage:clubs",
                                               "manage:users"]))
    login(client, "orga", "9000")
    response = client.post(path, json=body)
    assert (response.status_code, response.json()) == (403, {"detail": "Invalid CSRF token"})
    assert client.post(path, json=body, headers=csrf(client)).status_code == 200


def test_a_role_grants_its_permissions_at_the_next_login(admin):
    client, seed = admin
    h = csrf(client)
    role = client.post("/roles", json={"name": "SECRETARY"}, headers=h).json()
    perm = client.post("/permissions", json={"name": "print:certificates"}, headers=h).json()
    for _ in range(2):                                                      # assigning twice is harmless
        assert client.post(f"/roles/{role['id']}/permissions/{perm['id']}", headers=h).json() == {"status": "ok"}
    user_id = seed.user("sekretariat", "5555")
    ctx = client.post("/users/context-roles", json={"user_id": user_id, "role_id": role["id"], "competition_id": 7},
                      headers=h).json()
    assert (ctx["user_id"], ctx["role_id"], ctx["competition_id"], ctx["club_id"]) == (user_id, role["id"], 7, None)
    assert "SECRETARY" in [r["name"] for r in client.get("/roles").json()]
    assert "print:certificates" in [p["name"] for p in client.get("/permissions").json()]
    assert login(client, "sekretariat", "5555").json()["permissions"] == [
        {"role": "SECRETARY", "club_id": None, "competition_id": 7, "apparatus": None,
         "permissions": ["print:certificates"]}]


@pytest.mark.parametrize("role_id, perm_id, status", [(0, 1, 400), (99, 1, 404), (1, 99, 404)])
def test_assigning_unknown_roles_or_permissions(admin, role_id, perm_id, status):
    client, _ = admin
    assert client.post(f"/roles/{role_id}/permissions/{perm_id}", headers=csrf(client)).status_code == status


@pytest.mark.parametrize("path, body", [
    ("/roles", {"name": "ADMIN"}),                                          # created by the admin fixture
    ("/permissions", {"name": "manage:roles"}),
])
def test_duplicate_names_are_a_conflict(admin, path, body):
    client, _ = admin
    response = client.post(path, json=body, headers=csrf(client))
    assert response.status_code == 409


def test_duplicate_club_is_a_conflict(admin):
    client, _ = admin
    h = csrf(client)
    assert client.post("/clubs", json={"name": "TSV Alpha"}, headers=h).status_code == 200
    assert client.post("/clubs", json={"name": "TSV Alpha"}, headers=h).status_code == 409
    assert [c["name"] for c in client.get("/clubs").json()] == ["TSV Alpha"]   # the session is still usable


def test_competition_structure_and_filters(setup):
    client, _, ids = setup
    assert {c["name"] for c in client.get("/competitions").json()} == {"LKM 2026", "Gau 2026"}
    assert [t["name"] for t in client.get("/teams", params={"competition_id": ids["competition"]}).json()] == ["TSV Alpha 1"]
    assert client.get("/teams", params={"competition_id": ids["other_competition"]}).json() == []
    gymnasts = client.get("/gymnasts", params={"team_id": ids["team"]}).json()
    assert [(g["name"], g["gender"], g["birth_year"]) for g in gymnasts] == [
        ("Anna Albrecht", "F", 2015), ("Max Maier", "M", None)]


@pytest.mark.parametrize("path, params", [
    ("/teams", {"competition_id": 0}), ("/teams", {"competition_id": 2**31}),
    ("/gymnasts", {"team_id": -1}), ("/gymnasts", {"team_id": 2**31}),
])
def test_out_of_range_filter_ids(admin, path, params):
    client, _ = admin
    assert client.get(path, params=params).status_code == 400


@pytest.mark.parametrize("body", [
    {"name": "", "gender": "F", "team_id": 1},
    {"name": "Anna", "gender": "X", "team_id": 1},
    {"name": "Anna", "gender": "F", "team_id": 0},
    {"name": "Anna", "gender": "F", "team_id": 1, "birth_year": 1800},
    {"name": "A" * 129, "gender": "F", "team_id": 1},
])
def test_invalid_gymnasts_are_rejected(admin, body):
    client, _ = admin
    assert client.post("/gymnasts", json=body, headers=csrf(client)).status_code == 422


def test_a_coach_manages_gymnasts_but_not_competitions(setup):
    client, seed, ids = setup
    seed.user("coach", "2222", Context("COACH", ["manage:gymnasts", "manage:teams"], club_id=ids["club"]))
    login(client, "coach", "2222")
    h = csrf(client)
    assert client.post("/gymnasts", json={"name": "Clara C", "gender": "F", "team_id": ids["team"]},
                       headers=h).status_code == 200
    assert client.post("/competitions", json={"name": "Eigener Wettkampf"}, headers=h).status_code == 403
