"""HTTP wiring of the remaining workflow endpoints: registration management, panel control,
D1 inputs, paper sheets, corrections, titles, limits, and the staff command."""
import io

import pytest
from django.core.management import CommandError, call_command

from competition.models import JournalEntry, StaffProfile
from competition.tests.test_api import CID, LEVELS, Party, balken_panel, judge_anna, login, setup_competition
from competition.views import MAX_IMPORT_BYTES


@pytest.fixture
def admin(db, django_user_model):
    return django_user_model.objects.create_superuser(username="admin", password="admin-password-123")


def test_competition_details_and_list(admin):
    org, club, _ = setup_competition()
    details = club("GET", f"competitions/{CID}").json()
    assert details["id"] == CID and "W26" in [c["code"] for c in details["classes"]]
    assert [c["id"] for c in org("GET", "competitions").json()] == [CID]
    assert club("GET", "auth/me").json() == {
        "kind": "club", "competition_id": CID, "role": "club", "name": "Meldung TSV Alpha", "club": "TSV Alpha",
        "panel": None, "seat": None, "apparatus": None, "roles": []}


@pytest.mark.parametrize("yaml_text, status", [
    ("not: [valid", 422),                                  # broken YAML
    ("id: X!\nname: y\n", 422),                            # incomplete / bad id
])
def test_invalid_competitions_are_rejected(admin, yaml_text, status):
    org = login("auth/staff", {"username": "admin", "password": "admin-password-123"})
    r = org("POST", "competitions",
            json={"config_yaml": yaml_text, "registration_deadline": "2026-12-01T10:00:00+01:00"})
    assert r.status_code == status


def test_duplicate_competition_and_naive_deadline(admin):
    org, _, _ = setup_competition()
    from competition.tests.test_api import FIXTURE
    body = {"config_yaml": FIXTURE.read_text(encoding="utf-8"), "registration_deadline": "2026-12-01T10:00:00+01:00"}
    assert org("POST", "competitions", json=body).status_code == 409
    assert org("POST", "competitions", json={**body, "registration_deadline": "2026-12-01T10:00:00"}).status_code == 400
    assert org("POST", "competitions", json={**body, "registration_deadline": "next friday"}).status_code == 400


def test_registration_management(admin):
    org, club, anna = setup_competition()
    entry_url = f"competitions/{CID}/entries/{anna['id']}"
    assert club("GET", entry_url).json()["last_name"] == "Albrecht"

    r = club("PUT", entry_url + "/levels", json={"levels": {**LEVELS, "Balken": "P3"}})
    assert r.status_code == 200 and r.json()["issues"]
    assert [e["id"] for e in org("GET", f"competitions/{CID}/entries?issues=true").json()] == [anna["id"]]
    r = org("POST", entry_url + "/overrides", json={"code": "LEVEL_NOT_ALLOWED", "apparatus": "Balken",
                                                     "reason": "Absprache mit dem Turngau"})
    assert r.status_code == 200 and r.json()["issues"] == []

    assert club("POST", f"competitions/{CID}/judges", json={
        "club": "TSV Alpha", "name": "Kim Richter", "area": "P", "license": "C-Lizenz"}).status_code == 201
    assert [j["name"] for j in club("GET", f"competitions/{CID}/judges").json()] == ["Kim Richter"]
    assert len(org("GET", f"competitions/{CID}/judges").json()) == 1
    assert set(club("GET", f"competitions/{CID}/judge-quota").json()) == {"TSV Alpha"}
    assert "TSV Alpha" in org("GET", f"competitions/{CID}/judge-quota").json()

    assert org("POST", f"competitions/{CID}/start-numbers").status_code == 200
    assert org("GET", f"competitions/{CID}/entries").json()[0]["start_number"] == 1
    assert org("GET", f"competitions/{CID}/riegen?max_size=6").json() == [[anna["id"]]]
    assert org("GET", f"competitions/{CID}/riegen").status_code == 422
    assert org("GET", f"competitions/{CID}/riegen?max_size=99").status_code == 422
    assert club("GET", f"competitions/{CID}/riegen?max_size=6").status_code == 403

    assert club("DELETE", entry_url).status_code == 200
    assert club("GET", f"competitions/{CID}/entries").json() == []


def test_entry_visibility_between_clubs(admin):
    org, club, anna = setup_competition()
    token = org("POST", f"competitions/{CID}/club-invites", json={"club": "TV Beta"}).json()["token"]
    beta = login("auth/club", {"token": token})
    assert beta("GET", f"competitions/{CID}/entries/{anna['id']}").status_code == 403
    assert beta("GET", f"competitions/{CID}/entries").json() == []


def test_panel_control_by_d1(admin):
    org, club, anna = setup_competition()
    token = org("POST", f"competitions/{CID}/club-invites", json={"club": "TV Beta"}).json()["token"]
    beta = login("auth/club", {"token": token})
    dora = beta("POST", f"competitions/{CID}/entries", json={
        "club": "TV Beta", "first_name": "Dora", "last_name": "Dietl", "birth_year": 2015, "class_code": "W26",
        "levels": LEVELS}).json()
    panel, _, seats = balken_panel(org, [anna["id"], dora["id"]])
    base = f"competitions/{CID}/panels/{panel}"
    assert [p["id"] for p in org("GET", f"competitions/{CID}/panels").json()] == [panel]
    assert club("GET", base).status_code == 403
    assert seats["D1"]("POST", base + "/defer", json={"entry_id": anna["id"]}).status_code == 200
    assert seats["D1"]("GET", base).json()["current"]["entry_id"] == dora["id"]
    assert seats["D1"]("POST", base + "/not-started", json={"entry_id": dora["id"]}).status_code == 200
    assert seats["D1"]("POST", base + "/start-signal").status_code in (200, 409)
    me = seats["D1"]("GET", "auth/me").json()
    assert (me["kind"], me["panel"], me["apparatus"]) == ("seat", panel, "Balken")


def test_d1_inputs_paper_sheets_and_corrections(admin):
    org, club, anna = setup_competition()
    _, _, seats = balken_panel(org, [anna["id"]])
    perf = f"competitions/{CID}/performances/{anna['id']}/Balken"
    d1 = seats["D1"]
    assert d1("PUT", perf + "/p-difficulty", json={"level": "P5", "wde": ["0.5"]}).status_code == 200
    assert d1("PUT", perf + "/neutral", json={"value": "0.3"}).status_code == 200
    d1("POST", perf + "/e-marks", json={"deduction": "1.0"})
    seats["D2"]("POST", perf + "/e-marks", json={"deduction": "1.4"})
    assert d1("GET", perf + "?attempt=1").json()["neutral"] == "0.300"
    assert d1("POST", perf + "/confirm").json()["final"] == "13.000"
    corrected = d1("POST", perf + "/corrections", json={"reason": "schriftliche Anfrage", "d": "4.0"})
    assert corrected.status_code == 200 and corrected.json()["final"] == "12.500"
    assert d1("POST", perf + "/corrections", json={"reason": "x", "e_marks": {"E1": "1.0", "E2": "1.4"}}
              ).status_code == 200
    assert d1("PUT", perf + "/d", json={"value": "5.0"}).status_code == 422          # P-Stufen: D from the level
    assert d1("GET", perf + "?attempt=7").status_code == 422


def test_secretary_enters_a_paper_sheet(admin, django_user_model):
    org, club, anna = setup_competition()
    org("POST", "staff", json={"username": "buero", "password": "buero-password-1", "role": "secretary"})
    secretary = login("auth/staff", {"username": "buero", "password": "buero-password-1"})
    panel = org("POST", f"competitions/{CID}/panels", json={
        "apparatus": "Balken", "durchgang": 1, "seats": {"D1": ["D1", "E1"], "D2": ["D2", "E2"]},
        "mode": "paper"}).json()["panel"]
    org("PUT", f"competitions/{CID}/panels/{panel}/start-order", json={"entry_ids": [anna["id"]]})
    perf = f"competitions/{CID}/performances/{anna['id']}/Balken"
    assert secretary("POST", perf + "/paper-entry", json={"e_marks": {"E1": "1.0", "E2": "1.4"},
                                                          "neutral": "0.1"}).status_code == 200
    assert secretary("POST", perf + "/confirm").json()["final"] == "13.700"


def test_titles_and_results_access(admin):
    org, club, anna = setup_competition()
    _, _, seats = balken_panel(org, [anna["id"]])
    judge_anna(seats, anna)
    assert club("GET", f"competitions/{CID}/titles/Landkreismeisterin").status_code == 200
    assert club("GET", f"competitions/{CID}/titles/Weltmeisterin").status_code == 404


def test_request_limits(admin):
    org, club, anna = setup_competition()
    url = f"competitions/{CID}/entries/{anna['id']}/music"
    assert club("PUT", url, content=b"ID3").status_code == 422                       # filename missing
    big = club("POST", f"competitions/{CID}/entries-import", content=b"x" * (MAX_IMPORT_BYTES + 1))
    assert big.status_code == 413
    assert org("GET", f"competitions/{CID}/results.xlsx?classes=" + "W26," * 200).status_code == 422
    assert org("GET", f"competitions/{CID}/events?cursor=abc").status_code == 422
    assert club("GET", f"competitions/{CID}/entries/{anna['id']}/music").status_code == 404   # none uploaded


def test_export_of_an_unknown_competition(admin):
    org = login("auth/staff", {"username": "admin", "password": "admin-password-123"})
    assert org("GET", "competitions/unknown-one/export").status_code == 404
    assert org("POST", "competitions/unknown-one/club-invites", json={"club": "X"}).status_code == 404


def test_journal_is_read_only_in_the_admin(admin, client):
    setup_competition()
    client.force_login(admin)
    entry = JournalEntry.objects.first()
    assert client.get("/admin/competition/journalentry/").status_code == 200
    assert client.get(f"/admin/competition/journalentry/{entry.pk}/delete/").status_code == 403
    assert client.get("/admin/competition/journalentry/add/").status_code == 403


def test_wk_staff_command_creates_and_updates_accounts(db, monkeypatch):
    def staff(username, role, password):
        monkeypatch.setattr("sys.stdin", io.StringIO(password + "\n"))
        out = io.StringIO()
        call_command("wk_staff", username, role, "--password-stdin", stdout=out)
        return out.getvalue()

    assert "Created oberkampfrichter as head_judge" in staff("oberkampfrichter", "head_judge", "a-long-password-1")
    assert "Updated" in staff("oberkampfrichter", "appeals", "another-long-password")
    assert StaffProfile.objects.get(user__username="oberkampfrichter").role == "appeals"
    with pytest.raises(CommandError, match="at least 12"):
        staff("x", "secretary", "short")
    monkeypatch.setattr("getpass.getpass", lambda prompt: "interactive-password-1")
    call_command("wk_staff", "z", "secretary", stdout=io.StringIO())
    assert StaffProfile.objects.get(user__username="z").role == "secretary"
    assert Party()("POST", "auth/staff", json={"username": "oberkampfrichter",
                                              "password": "another-long-password"}).status_code == 200
