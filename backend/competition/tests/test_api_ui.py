"""Endpoints the browser screens need besides the workflow itself: the public competition
list for the seat login, competition templates with id/name/date overrides, the invite
list, the registration state, and the live-event cursor of a new screen."""
import datetime as dt

import pytest

from competition.tests.test_api import ADMIN, CID, FIXTURE, Party, balken_panel, judge_anna, login, setup_competition
from competition.views import TEMPLATE_DIR
from domain.competition import parse_competition

DEADLINE = "2026-12-01T10:00:00+01:00"


@pytest.fixture
def admin(db, django_user_model):
    return django_user_model.objects.create_superuser(username=ADMIN[0], password=ADMIN[1])


def test_bundled_template_is_the_lkm_reference_event():
    """The template is a copy of the spec fixture (the Ausschreibung) and must not drift."""
    template = parse_competition((TEMPLATE_DIR / "lkm_augsburg_2026.yaml").read_text(encoding="utf-8"))
    assert template == parse_competition(FIXTURE.read_text(encoding="utf-8"))


def test_templates_and_overrides(admin):
    org = login("auth/staff", {"username": ADMIN[0], "password": ADMIN[1]})
    templates = org("GET", "competition-templates").json()
    lkm = next(t for t in templates if t["key"] == "lkm_augsburg_2026")
    assert (lkm["id"], lkm["date"]) == (CID, "2026-11-21")

    r = org("POST", "competitions", json={"config_yaml": lkm["config_yaml"], "registration_deadline": DEADLINE,
                                          "id": "lkm-augsburg-2027", "name": "LKM 2027", "date": "2027-11-20"})
    assert r.status_code == 201 and r.json() == {"id": "lkm-augsburg-2027", "name": "LKM 2027"}
    details = org("GET", "competitions/lkm-augsburg-2027").json()
    assert (details["name"], details["date"], details["registration_open"]) == ("LKM 2027", "2027-11-20", False)
    assert details["vaults"]["P6"] == "6.000" and details["vaults"]["S2"] is None
    assert len(details["classes"]) == len(parse_competition(lkm["config_yaml"]).classes)

    bad = org("POST", "competitions", json={"config_yaml": "- a list", "registration_deadline": DEADLINE,
                                            "id": "abc-def"})
    assert bad.status_code == 422


def test_templates_are_for_organisers_only(admin):
    _, club, _ = setup_competition()
    assert club("GET", "competition-templates").status_code == 403
    assert Party()("GET", "competition-templates").status_code == 401


def test_public_competition_list_has_names_only(admin):
    setup_competition()
    assert Party()("GET", "public/competitions").json() == [
        {"id": CID, "name": "Landkreismeisterschaft Gerätturnen weiblich 2026"}]


def test_registration_state_and_invite_list(admin):
    org, club, _ = setup_competition()
    assert club("GET", f"competitions/{CID}").json()["registration_open"] is True
    org("POST", f"competitions/{CID}/club-invites", json={"club": "TV Beta"})
    org("POST", f"competitions/{CID}/club-invites/revoke", json={"club": "TV Beta"})
    invites = org("GET", f"competitions/{CID}/club-invites").json()
    assert [(i["club"], i["revoked"]) for i in invites] == [("TSV Alpha", False), ("TV Beta", True)]
    assert "token" not in invites[0] and dt.datetime.fromisoformat(invites[0]["created_at"])
    assert club("GET", f"competitions/{CID}/club-invites").status_code == 403


def test_latest_event_cursor(admin):
    org, club, anna = setup_competition()
    _, _, seats = balken_panel(org, [anna["id"]])
    judge_anna(seats, anna)
    everything = club("GET", f"competitions/{CID}/events?cursor=0").json()
    latest = club("GET", f"competitions/{CID}/events?latest=1").json()
    assert latest == {"events": [], "cursor": everything["cursor"]} and everything["cursor"] > 0


def test_d1_sees_own_difficulty_inputs_again(admin):
    """After a reload D1 needs the performed level and W.d.E., which only D1 entered."""
    org, _, anna = setup_competition()
    _, _, seats = balken_panel(org, [anna["id"]])
    perf = f"competitions/{CID}/performances/{anna['id']}/Balken"
    assert seats["D1"]("GET", perf).json()["difficulty"] == {"level": None, "wde": "0.000", "vault": None, "d": None}
    seats["D1"]("PUT", perf + "/p-difficulty", json={"level": "P4", "wde": ["0.5", "1.0"]})
    view = seats["D1"]("GET", perf).json()
    assert view["difficulty"] == {"level": "P4", "wde": "1.500", "vault": None, "d": None} and view["d"] == "2.500"
    assert "difficulty" not in seats["D2"]("GET", perf).json()
    assert org("GET", perf).json()["difficulty"]["level"] == "P4"
