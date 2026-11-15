"""Legacy app: score submission (/scores).

Source: project rule "Domain rules live in backend/domain/ (Decimal points, no floats).
API/DB code calls the domain; it does not re-implement scoring"
(.github/copilot-instructions.md). So the legacy endpoint must give the same Endnote as
domain.scoring.final_score: D + E − neutral, never below 0, exactly 3 decimals, E between
0 and 10 (spec: tests/spec/test_scoring_core.py). Permission scoping per apparatus,
competition and club: copilot-instructions "Preserve RBAC patterns".
"""
import pytest

import models
from tests.legacy.support import Context, csrf, login


def judge(client, seed, name="judith", **scope):
    seed.user(name, "1234", Context(f"JUDGE_{name}", ["submit:score"], **scope))
    login(client, name)
    return csrf(client)


def score(gymnast_id, apparatus="Balken", d=4.0, e=8.0, neutral=0.0):
    return {"gymnast_id": gymnast_id, "apparatus": apparatus, "d_note": d, "e_note": e, "neutral": neutral}


@pytest.mark.parametrize("d, e, neutral, final", [
    (4.1, 8.2, 0, 12.3),        # 4.1 + 8.2 is 12.299999999999999 in floats; points are exact
    (16, 0, 1.5, 14.5),         # P-Stufen as entered by the frontend: D = Ausgangswert, deductions as neutral
    (3.4, 7.65, 0.3, 10.75),
    (0.5, 0, 1.0, 0),           # never below 0
])
def test_endnote_follows_the_domain_rule(setup, d, e, neutral, final):
    client, seed, ids = setup
    h = judge(client, seed)
    response = client.post("/scores", json=score(ids["anna"], d=d, e=e, neutral=neutral), headers=h)
    assert response.json() == {"status": "ok", "final_score": final}
    (stored,) = client.get("/scores").json()
    assert (stored["d_note"], stored["e_note"], stored["neutral_deductions"], stored["final_score"]) == (d, e, neutral, final)


@pytest.mark.parametrize("field, value", [
    ("d_note", 4.1234),         # more than 3 decimals
    ("e_note", 10.5),           # E-Note is at most 10
    ("e_note", -0.1),
    ("neutral", -1),
    ("d_note", 25),
])
def test_impossible_marks_are_rejected(setup, field, value):
    client, seed, ids = setup
    h = judge(client, seed)
    body = score(ids["anna"]) | {field: value}
    assert client.post("/scores", json=body, headers=h).status_code == 422
    assert seed.get(models.Score) == []


def test_the_judge_is_recorded(setup):
    client, seed, ids = setup
    h = judge(client, seed)
    client.post("/scores", json=score(ids["anna"]), headers=h)
    (user,) = seed.get(models.User, username="judith")
    assert client.get("/scores").json()[0]["judge_id"] == user.id


def test_demo_judges_are_not_recorded_as_users(setup, monkeypatch):
    import main
    client, seed, ids = setup
    monkeypatch.setattr(main, "ENABLE_DEMO_AUTH", True)
    login(client, "demo", "1234")
    assert client.post("/scores", json=score(ids["anna"]), headers=csrf(client)).status_code == 200
    assert client.get("/scores").json()[0]["judge_id"] is None


@pytest.mark.parametrize("scope, apparatus, allowed", [
    ({"apparatus": "Balken"}, "Balken", True),
    ({"apparatus": "Balken"}, "Boden", False),
    ({}, "Boden", True),                                     # no apparatus in the role: every apparatus
])
def test_judges_score_only_their_apparatus(setup, scope, apparatus, allowed):
    client, seed, ids = setup
    h = judge(client, seed, **scope)
    status = client.post("/scores", json=score(ids["anna"], apparatus=apparatus), headers=h).status_code
    assert status == (200 if allowed else 403)


@pytest.mark.parametrize("scope_key, own, other", [
    ("competition_id", "competition", "other_competition"),
    ("club_id", "club", "other_club"),
])
def test_judges_score_only_their_competition_and_club(setup, scope_key, own, other):
    client, seed, ids = setup
    h = judge(client, seed, "outsider", **{scope_key: ids[other]})
    assert client.post("/scores", json=score(ids["anna"]), headers=h).status_code == 403
    h = judge(client, seed, "insider", **{scope_key: ids[own]})
    assert client.post("/scores", json=score(ids["anna"]), headers=h).status_code == 200


def test_scoring_needs_the_submit_permission_and_csrf(setup):
    client, seed, ids = setup
    seed.user("coach", "2222", Context("COACH", ["manage:gymnasts"]))
    login(client, "coach", "2222")
    assert client.post("/scores", json=score(ids["anna"]), headers=csrf(client)).status_code == 403
    h = judge(client, seed)
    assert client.post("/scores", json=score(ids["anna"])).status_code == 403
    assert client.post("/scores", json=score(ids["anna"]), headers=h).status_code == 200


def test_gymnast_and_apparatus_must_fit(setup):
    client, seed, ids = setup
    loner = seed.add(models.Gymnast(name="Ohne Team", gender=models.Gender.FEMALE, team_id=None))
    h = judge(client, seed)
    assert client.post("/scores", json=score(999), headers=h).status_code == 404
    assert client.post("/scores", json=score(loner), headers=h).status_code == 400
    assert client.post("/scores", json=score(ids["anna"], apparatus="Ringe"), headers=h).status_code == 400
    assert client.post("/scores", json=score(ids["max"], apparatus="Balken"), headers=h).status_code == 400
    assert client.post("/scores", json=score(ids["max"], apparatus="Ringe"), headers=h).status_code == 200


@pytest.mark.parametrize("params", [{"skip": -1}, {"limit": 0}, {"limit": 501}])
def test_score_list_paging_limits(admin, params):
    client, _ = admin
    assert client.get("/scores", params=params).status_code == 400


def test_score_list_pages(setup):
    client, seed, ids = setup
    h = judge(client, seed)
    for d in (1.0, 2.0, 3.0):
        client.post("/scores", json=score(ids["anna"], d=d), headers=h)
    assert [s["d_note"] for s in client.get("/scores", params={"skip": 1, "limit": 1}).json()] == [2.0]
