"""HTTP layer of the competition workflow (/api/v2): auth, CSRF, error mapping, the full
judging flow over HTTP, files, and state surviving a restart via journal replay.
The domain rules themselves are specified in tests/spec; these tests check the wiring."""
import datetime as dt
import io
from pathlib import Path

import pytest
from openpyxl import Workbook, load_workbook
from rest_framework.test import APIClient

from competition.models import StaffProfile
from competition.runtime import registry

FIXTURE = Path(__file__).resolve().parents[2] / "tests" / "spec" / "fixtures" / "lkm_augsburg_2026.yaml"
CID = "lkm-augsburg-2026"
API = "/api/v2/"
ADMIN = ("admin", "admin-password-123")
LEVELS = {"Sprung": "P6", "Barren": "P6", "Balken": "P5", "Boden": "P6"}
MP3 = b"ID3\x04\x00\x00" + b"\x00" * 200


class Party:
    """One browser: own cookies (session + csrftoken), CSRF header sent automatically."""

    def __init__(self):
        self.client = APIClient(enforce_csrf_checks=True)
        self.client.get("/api/auth/csrf")

    def __call__(self, method: str, url: str, csrf: bool = True, json=None, content: bytes | None = None,
                 content_type: str = "application/octet-stream"):
        headers = {}
        if csrf and "csrftoken" in self.client.cookies:
            headers["HTTP_X_CSRFTOKEN"] = self.client.cookies["csrftoken"].value
        call = getattr(self.client, method.lower())
        path = url if url.startswith("/") else API + url
        if content is not None:
            return call(path, data=content, content_type=content_type, **headers)
        if json is not None:
            return call(path, data=json, format="json", **headers)
        return call(path, **headers)


def login(path: str, body: dict) -> Party:
    party = Party()
    response = party("POST", path, json=body)
    assert response.status_code == 200, response.content
    return party


@pytest.fixture
def admin(db, django_user_model):
    return django_user_model.objects.create_superuser(username=ADMIN[0], password=ADMIN[1])


def setup_competition():
    org = login("auth/staff", {"username": ADMIN[0], "password": ADMIN[1]})
    deadline = (dt.datetime.now(dt.UTC) + dt.timedelta(days=30)).isoformat()
    r = org("POST", "competitions", json={"config_yaml": FIXTURE.read_text(encoding="utf-8"),
                                          "registration_deadline": deadline})
    assert r.status_code == 201, r.content
    assert org("POST", f"competitions/{CID}/registration/open").status_code == 200
    token = org("POST", f"competitions/{CID}/club-invites", json={"club": "TSV Alpha"}).json()["token"]
    club = login("auth/club", {"token": token})
    anna = club("POST", f"competitions/{CID}/entries", json={
        "club": "TSV Alpha", "first_name": "Anna", "last_name": "Albrecht", "birth_year": 2015,
        "class_code": "W26", "levels": LEVELS}).json()
    return org, club, anna


def balken_panel(org: Party, entry_ids: list[str]):
    panel = org("POST", f"competitions/{CID}/panels", json={
        "apparatus": "Balken", "durchgang": 1, "seats": {"D1": ["D1", "E1"], "D2": ["D2", "E2"]}}).json()["panel"]
    r = org("PUT", f"competitions/{CID}/panels/{panel}/start-order", json={"entry_ids": entry_ids})
    assert r.status_code == 200
    pins = org("POST", f"competitions/{CID}/panels/{panel}/pins", json={}).json()["pins"]
    seats = {s: login("auth/seat", {"competition_id": CID, "pin": p}) for s, p in pins.items()}
    return panel, pins, seats


def judge_anna(seats, anna):
    perf = f"competitions/{CID}/performances/{anna['id']}/Balken"
    seats["D1"]("POST", perf + "/e-marks", json={"deduction": "1.0"})
    seats["D2"]("POST", perf + "/e-marks", json={"deduction": "1.4"})
    return perf, seats["D1"]("POST", perf + "/confirm")


def test_full_judging_flow_over_http(admin):
    org, club, anna = setup_competition()
    panel, _, seats = balken_panel(org, [anna["id"]])
    perf = f"competitions/{CID}/performances/{anna['id']}/Balken"

    current = seats["D1"]("GET", f"competitions/{CID}/panels/{panel}").json()["current"]
    assert (current["name"], current["level"]) == ("Anna Albrecht", "P5")

    assert seats["D1"]("POST", perf + "/e-marks", json={"deduction": "1.0"}).status_code == 200
    assert seats["D2"]("POST", perf + "/e-marks", json={"deduction": "1.4"}).status_code == 200
    view = seats["D1"]("GET", perf).json()
    assert view["marks"] == {"E1": "1.000", "E2": "1.400"} and view["final"] == "13.800"

    score = seats["D1"]("POST", perf + "/confirm").json()
    assert score == {"d": "5.000", "e": "8.800", "neutral": "0.000", "final": "13.800"}

    rows = club("GET", f"competitions/{CID}/results/W26").json()
    assert [(r["entry_id"], r["place"], r["total"]) for r in rows] == [(anna["id"], 1, "13.800")]
    events = club("GET", f"competitions/{CID}/events?cursor=0").json()["events"]
    assert any(e["type"] == "score_published" and e["data"]["final"] == "13.800" for e in events)
    audit = org("GET", perf + "/audit").json()
    assert [a["action"] for a in audit] == ["e_mark", "e_mark", "confirm"]
    assert club("GET", f"competitions/{CID}/results/W99").status_code == 404


def test_state_survives_a_restart(admin):
    org, club, anna = setup_competition()
    panel, pins, seats = balken_panel(org, [anna["id"]])
    perf = f"competitions/{CID}/performances/{anna['id']}/Balken"
    seats["D1"]("POST", perf + "/e-marks", json={"deduction": "1.0"})

    registry.clear()          # new process, same database

    assert [e["id"] for e in org("GET", f"competitions/{CID}/entries").json()] == [anna["id"]]
    # the old seat session is still valid, and the second judge continues
    assert seats["D2"]("POST", perf + "/e-marks", json={"deduction": "1.4"}).status_code == 200
    assert seats["D1"]("POST", perf + "/confirm").json()["final"] == "13.800"
    # PINs are the same as before the restart
    again = login("auth/seat", {"competition_id": CID, "pin": pins["D2"]})
    assert again("GET", f"competitions/{CID}/panels/{panel}").status_code == 200
    journal = org("GET", f"competitions/{CID}/export").json()["journal"]
    assert [j["command"] for j in journal][-3:] == ["submit_e", "confirm", "login"]


def test_mutations_need_the_csrf_header(admin):
    org, club, anna = setup_competition()
    r = club("PUT", f"competitions/{CID}/entries/{anna['id']}/levels", csrf=False, json={"levels": LEVELS})
    assert r.status_code == 403
    assert club("GET", f"competitions/{CID}/entries", csrf=False).status_code == 200
    anonymous = APIClient(enforce_csrf_checks=True)
    assert anonymous.post(API + "auth/staff", {"username": ADMIN[0], "password": ADMIN[1]},
                          format="json").status_code == 403          # logins need CSRF too


def test_domain_errors_map_to_http_codes(admin):
    org, club, anna = setup_competition()
    panel, _, seats = balken_panel(org, [anna["id"]])
    perf = f"competitions/{CID}/performances/{anna['id']}/Balken"

    r = club("POST", f"competitions/{CID}/panels",
             json={"apparatus": "Balken", "durchgang": 1, "seats": {"D1": ["D1", "E1"]}})
    assert (r.status_code, r.json()["code"]) == (403, "PERMISSION_DENIED")
    r = seats["D1"]("POST", perf + "/confirm")
    assert (r.status_code, r.json()["code"]) == (409, "INVALID_STATE")
    r = seats["D1"]("POST", perf + "/e-marks", json={"deduction": "0.03"})
    assert (r.status_code, r.json()["code"]) == (422, "INVALID_VALUE")
    r = club("POST", f"competitions/{CID}/entries", json={
        "club": "TV Beta", "first_name": "X", "last_name": "Y", "birth_year": 2015, "class_code": "W26",
        "levels": LEVELS})
    assert r.status_code == 403
    assert org("GET", f"competitions/{CID}/entries/E99999").status_code == 404
    assert org("GET", "competitions/no-such-competition").status_code == 404
    assert seats["D1"]("POST", perf + "/e-marks", json={"attempt": 9}).status_code == 400   # schema


def test_unknown_vault_value_is_reported_as_pending(admin):
    org, club, anna = setup_competition()
    panel = org("POST", f"competitions/{CID}/panels", json={
        "apparatus": "Sprung", "durchgang": 1, "seats": {"D1": ["D1", "E1"]}}).json()["panel"]
    org("PUT", f"competitions/{CID}/panels/{panel}/start-order", json={"entry_ids": [anna["id"]]})
    pin = org("POST", f"competitions/{CID}/panels/{panel}/pins", json={}).json()["pins"]["D1"]
    d1 = login("auth/seat", {"competition_id": CID, "pin": pin})
    perf = f"competitions/{CID}/performances/{anna['id']}/Sprung"
    assert d1("PUT", perf + "/vault", json={"code": "S4"}).status_code == 200
    d1("POST", perf + "/e-marks", json={"deduction": "1.0"})
    r = d1("POST", perf + "/confirm")
    assert (r.status_code, r.json()["code"]) == (409, "PENDING_RULE")
    assert d1("PUT", f"competitions/{CID}/performances/{anna['id']}/Balken/vault",
              json={"code": "S4"}).status_code == 422


def test_wrong_pins_are_rate_limited(admin):
    org, club, anna = setup_competition()
    _, pins, _ = balken_panel(org, [anna["id"]])
    wrong = next(p for p in ("000000", "111111", "222222") if p not in pins.values())
    stranger = Party()
    for _ in range(10):
        assert stranger("POST", "auth/seat", json={"competition_id": CID, "pin": wrong}).status_code == 401
    assert stranger("POST", "auth/seat", json={"competition_id": CID, "pin": pins["D1"]}).status_code == 429


def test_club_sessions_are_scoped_and_revocable(admin):
    org, club, anna = setup_competition()
    assert club("GET", "competitions/other-competition/entries").status_code == 403
    assert club("GET", "competitions").status_code == 403     # staff only
    assert club("GET", "/api/clubs/").status_code in (401, 403)    # no access to the tournament API
    org("POST", f"competitions/{CID}/club-invites/revoke", json={"club": "TSV Alpha"})
    assert club("GET", f"competitions/{CID}/entries").status_code == 401
    assert Party()("POST", "auth/club", json={"token": "x" * 20}).status_code == 401


def test_music_upload_and_playback_at_boden(admin):
    org, club, anna = setup_competition()
    url = f"competitions/{CID}/entries/{anna['id']}/music"
    r = club("PUT", url + "?filename=kuer.mp3", content=MP3)
    assert r.json() == {"music": "TSV-Alpha_Albrecht_Anna.mp3"}
    assert club("PUT", url + "?filename=kuer.exe", content=MP3).status_code == 422

    boden = org("POST", f"competitions/{CID}/panels", json={
        "apparatus": "Boden", "durchgang": 1, "seats": {"D1": ["D1", "E1"]}}).json()["panel"]
    pin = org("POST", f"competitions/{CID}/panels/{boden}/pins", json={}).json()["pins"]["D1"]
    boden_d1 = login("auth/seat", {"competition_id": CID, "pin": pin})
    played = boden_d1("GET", url)
    assert played.status_code == 200 and played.content == MP3
    assert played["Content-Type"] == "audio/mpeg"
    _, _, balken_seats = balken_panel(org, [anna["id"]])
    assert balken_seats["D1"]("GET", url).status_code == 403

    registry.clear()                                   # the music comes back from the blob store
    assert boden_d1("GET", url).content == MP3


def test_staff_accounts(admin):
    assert Party()("POST", "auth/staff", json={"username": "admin", "password": "wrong"}).status_code == 401
    org = login("auth/staff", {"username": ADMIN[0], "password": ADMIN[1]})
    r = org("POST", "staff", json={"username": "kampfrichter", "password": "a-long-password-1", "role": "head_judge"})
    assert r.status_code == 201
    assert StaffProfile.objects.get(user__username="kampfrichter").role == "head_judge"
    assert org("POST", "staff", json={"username": "kampfrichter", "password": "a-long-password-1",
                                      "role": "head_judge"}).status_code == 409
    head = login("auth/staff", {"username": "kampfrichter", "password": "a-long-password-1"})
    assert head("GET", "auth/me").json()["role"] == "head_judge"
    r = head("POST", "staff", json={"username": "someone", "password": "a-long-password-1", "role": "organiser"})
    assert r.status_code == 403
    assert head("POST", "auth/logout").status_code == 200
    assert head("GET", "auth/me").status_code == 401


def test_non_staff_users_are_not_staff(admin, django_user_model):
    django_user_model.objects.create_user(username="trainer", password="trainer-password-1")
    assert Party()("POST", "auth/staff", json={"username": "trainer",
                                              "password": "trainer-password-1"}).status_code == 401


def xlsx(*rows) -> bytes:
    wb = Workbook()
    for row in rows:
        wb.active.append(list(row))
    buffer = io.BytesIO()
    wb.save(buffer)
    return buffer.getvalue()


def test_excel_import_template_and_restart(admin):
    org, club, anna = setup_competition()
    template = club("GET", f"competitions/{CID}/entry-template.xlsx")
    assert template.status_code == 200 and template["Content-Type"].startswith("application/vnd.openxml")

    bad = club("POST", f"competitions/{CID}/entries-import",
               content=xlsx(("Vorname", "Nachname", "Jahrgang", "Wettkampfklasse"), ("Berta", "Brandl", 2015, "W99")))
    assert bad.status_code == 422 and bad.json()["errors"][0]["column"] == "Wettkampfklasse"
    assert club("POST", f"competitions/{CID}/entries-import", content=b"not excel").status_code == 422

    ok = club("POST", f"competitions/{CID}/entries-import", content=xlsx(
        ("Vorname", "Nachname", "Jahrgang", "Wettkampfklasse"),
        ("Anna", "Albrecht", 2015, "W26"),        # already registered → skipped
        ("Clara", "Christl", 2012, "WK35")))
    assert ok.status_code == 200, ok.content
    assert ok.json()["skipped"] == [2] and [e["last_name"] for e in ok.json()["created"]] == ["Christl"]

    registry.clear()
    assert [e["last_name"] for e in org("GET", f"competitions/{CID}/entries").json()] == ["Albrecht", "Christl"]


def test_certificates_and_results_excel(admin):
    org, club, anna = setup_competition()
    _, _, seats = balken_panel(org, [anna["id"]])
    judge_anna(seats, anna)

    layout = {"fields": {"name": {"x_mm": "105", "y_mm": "140", "size_pt": 24, "align": "center"},
                         "platz": {"x_mm": "105", "y_mm": "180", "size_pt": 20, "align": "center"}}}
    assert org("PUT", f"competitions/{CID}/certificate-layout", json=layout).status_code == 200
    assert org("GET", f"competitions/{CID}/certificate-layout").json()["fields"]["platz"]["y_mm"] == "180"
    bad = org("PUT", f"competitions/{CID}/certificate-layout", json={"fields": {"name": {"x_mm": "999", "y_mm": "1"}}})
    assert bad.status_code == 422

    # only Balken is judged → results are provisional
    assert org("GET", f"competitions/{CID}/certificates.pdf").status_code == 409
    pdf = org("GET", f"competitions/{CID}/certificates.pdf?provisional=true&classes=w26")
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF")
    assert org("GET", f"competitions/{CID}/certificates-calibration.pdf").content.startswith(b"%PDF")
    assert club("GET", f"competitions/{CID}/certificates.pdf?provisional=true").status_code == 403
    assert org("GET", f"competitions/{CID}/certificates.pdf?provisional=true&classes=WK35").status_code == 404

    excel = org("GET", f"competitions/{CID}/results.xlsx")
    sheet = load_workbook(io.BytesIO(excel.content))["W26"]
    assert [c.value for c in sheet[2]][2:4] == ["Anna", "Albrecht"]
    assert club("GET", f"competitions/{CID}/results.xlsx").status_code == 403
