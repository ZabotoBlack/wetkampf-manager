"""HTTP layer tests (not part of the frozen spec): auth, CSRF, error mapping,
end-to-end judging over HTTP, and state surviving a restart via journal replay."""
import datetime as dt
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from api import create_api
from api.security import CSRF_HEADER
from api.settings import Settings

FIXTURE = Path(__file__).resolve().parents[1] / "spec" / "fixtures" / "lkm_augsburg_2026.yaml"
CID = "lkm-augsburg-2026"
ADMIN = ("admin", "admin-password-123")
LEVELS = {"Sprung": "P6", "Barren": "P6", "Balken": "P5", "Boden": "P6"}
MP3 = b"ID3\x04\x00\x00" + b"\x00" * 200


class As:
    """One logged-in party sharing the single TestClient (own cookie jar)."""

    def __init__(self, client: TestClient, cookies: dict):
        self.client, self.cookies = client, dict(cookies)

    def __call__(self, method: str, url: str, csrf: bool = True, **kwargs):
        self.client.cookies.clear()
        for name, value in self.cookies.items():
            self.client.cookies.set(name, value)
        headers = kwargs.pop("headers", {})
        if csrf:
            headers[CSRF_HEADER] = self.cookies.get("wk_csrf", "")
        response = self.client.request(method, "/" + url.lstrip("/"), headers=headers, **kwargs)
        self.client.cookies.clear()
        return response


def login(client: TestClient, path: str, body: dict) -> As:
    client.cookies.clear()
    response = client.post(path, json=body)
    assert response.status_code == 200, response.text
    return As(client, dict(response.cookies))


@pytest.fixture
def app_factory(tmp_path):
    clients = []

    def start() -> TestClient:
        settings = Settings(
            database_url=f"sqlite+aiosqlite:///{(tmp_path / 'wk.db').as_posix()}",
            secret_key="s" * 40, cookie_secure=False,
            bootstrap_username=ADMIN[0], bootstrap_password=ADMIN[1],
        )
        client = TestClient(create_api(settings))
        client.__enter__()
        clients.append(client)
        return client

    def stop(client: TestClient) -> None:
        client.__exit__(None, None, None)
        clients.remove(client)

    start.stop = stop
    yield start
    for client in list(clients):
        client.__exit__(None, None, None)


def setup_competition(client: TestClient):
    org = login(client, "/auth/staff", {"username": ADMIN[0], "password": ADMIN[1]})
    deadline = (dt.datetime.now(dt.timezone.utc) + dt.timedelta(days=30)).isoformat()
    r = org("POST", "competitions", json={"config_yaml": FIXTURE.read_text(encoding="utf-8"),
                                          "registration_deadline": deadline})
    assert r.status_code == 201, r.text
    assert org("POST", f"competitions/{CID}/registration/open").status_code == 200
    token = org("POST", f"competitions/{CID}/club-invites", json={"club": "TSV Alpha"}).json()["token"]
    club = login(client, "/auth/club", {"token": token})
    anna = club("POST", f"competitions/{CID}/entries", json={
        "club": "TSV Alpha", "first_name": "Anna", "last_name": "Albrecht", "birth_year": 2015,
        "class_code": "W26", "levels": LEVELS}).json()
    return org, club, anna


def balken_panel(client: TestClient, org: As, entry_ids: list[str]):
    panel = org("POST", f"competitions/{CID}/panels", json={
        "apparatus": "Balken", "durchgang": 1, "seats": {"D1": ["D1", "E1"], "D2": ["D2", "E2"]}}).json()["panel"]
    assert org("PUT", f"competitions/{CID}/panels/{panel}/start-order", json={"entry_ids": entry_ids}).status_code == 200
    pins = org("POST", f"competitions/{CID}/panels/{panel}/pins", json={}).json()["pins"]
    seats = {s: login(client, "/auth/seat", {"competition_id": CID, "pin": p}) for s, p in pins.items()}
    return panel, pins, seats


def test_full_judging_flow_over_http(app_factory):
    client = app_factory()
    org, club, anna = setup_competition(client)
    panel, _, seats = balken_panel(client, org, [anna["id"]])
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


def test_state_survives_a_restart(app_factory):
    client = app_factory()
    org, club, anna = setup_competition(client)
    panel, pins, seats = balken_panel(client, org, [anna["id"]])
    perf = f"competitions/{CID}/performances/{anna['id']}/Balken"
    seats["D1"]("POST", perf + "/e-marks", json={"deduction": "1.0"})
    app_factory.stop(client)

    client = app_factory()   # new process, same database
    org.client = club.client = client
    for seat in seats.values():
        seat.client = client
    assert [e["id"] for e in org("GET", f"competitions/{CID}/entries").json()] == [anna["id"]]
    # the old seat session is still valid, and the second judge continues
    assert seats["D2"]("POST", perf + "/e-marks", json={"deduction": "1.4"}).status_code == 200
    assert seats["D1"]("POST", perf + "/confirm").json()["final"] == "13.800"
    # PINs are the same as before the restart
    again = login(client, "/auth/seat", {"competition_id": CID, "pin": pins["D2"]})
    assert again("GET", f"competitions/{CID}/panels/{panel}").status_code == 200
    journal = org("GET", f"competitions/{CID}/export").json()["journal"]
    assert [j["command"] for j in journal][-3:] == ["submit_e", "confirm", "login"]


def test_mutations_need_the_csrf_header(app_factory):
    client = app_factory()
    org, club, anna = setup_competition(client)
    r = club("PUT", f"competitions/{CID}/entries/{anna['id']}/levels", csrf=False, json={"levels": LEVELS})
    assert r.status_code == 403
    assert club("GET", f"competitions/{CID}/entries", csrf=False).status_code == 200


def test_domain_errors_map_to_http_codes(app_factory):
    client = app_factory()
    org, club, anna = setup_competition(client)
    panel, _, seats = balken_panel(client, org, [anna["id"]])
    perf = f"competitions/{CID}/performances/{anna['id']}/Balken"

    r = club("POST", f"competitions/{CID}/panels", json={"apparatus": "Balken", "durchgang": 1, "seats": {"D1": ["D1", "E1"]}})
    assert (r.status_code, r.json()["code"]) == (403, "PERMISSION_DENIED")
    r = seats["D1"]("POST", perf + "/confirm")
    assert (r.status_code, r.json()["code"]) == (409, "INVALID_STATE")
    r = seats["D1"]("POST", perf + "/e-marks", json={"deduction": "0.03"})
    assert (r.status_code, r.json()["code"]) == (422, "INVALID_VALUE")
    assert seats["D1"]("POST", perf + "/e-marks", json={"deduction": 1.0}).status_code == 422   # numbers must be strings
    r = club("POST", f"competitions/{CID}/entries", json={
        "club": "TV Beta", "first_name": "X", "last_name": "Y", "birth_year": 2015, "class_code": "W26", "levels": LEVELS})
    assert r.status_code == 403
    assert org("GET", f"competitions/{CID}/entries/E99999").status_code == 404


def test_unknown_vault_value_is_reported_as_pending(app_factory):
    client = app_factory()
    org, club, anna = setup_competition(client)
    panel = org("POST", f"competitions/{CID}/panels", json={
        "apparatus": "Sprung", "durchgang": 1, "seats": {"D1": ["D1", "E1"]}}).json()["panel"]
    org("PUT", f"competitions/{CID}/panels/{panel}/start-order", json={"entry_ids": [anna["id"]]})
    d1 = login(client, "/auth/seat", {"competition_id": CID,
                                      "pin": org("POST", f"competitions/{CID}/panels/{panel}/pins", json={}).json()["pins"]["D1"]})
    perf = f"competitions/{CID}/performances/{anna['id']}/Sprung"
    assert d1("PUT", perf + "/vault", json={"code": "S4"}).status_code == 200
    d1("POST", perf + "/e-marks", json={"deduction": "1.0"})
    r = d1("POST", perf + "/confirm")
    assert (r.status_code, r.json()["code"]) == (409, "PENDING_RULE")


def test_wrong_pins_are_rate_limited(app_factory):
    client = app_factory()
    org, club, anna = setup_competition(client)
    _, pins, _ = balken_panel(client, org, [anna["id"]])
    wrong = next(p for p in ("000000", "111111", "222222") if p not in pins.values())
    for _ in range(10):
        assert client.post("/auth/seat", json={"competition_id": CID, "pin": wrong}).status_code == 401
    assert client.post("/auth/seat", json={"competition_id": CID, "pin": pins["D1"]}).status_code == 429


def test_club_sessions_are_scoped_and_revocable(app_factory):
    client = app_factory()
    org, club, anna = setup_competition(client)
    assert club("GET", "competitions/other-competition/entries").status_code == 403
    assert club("GET", "competitions").status_code == 403     # staff only
    org("POST", f"competitions/{CID}/club-invites/revoke", json={"club": "TSV Alpha"})
    assert club("GET", f"competitions/{CID}/entries").status_code == 401


def test_music_upload_and_playback_at_boden(app_factory):
    client = app_factory()
    org, club, anna = setup_competition(client)
    url = f"competitions/{CID}/entries/{anna['id']}/music"
    r = club("PUT", url + "?filename=kuer.mp3", content=MP3, headers={"Content-Type": "application/octet-stream"})
    assert r.json() == {"music": "TSV-Alpha_Albrecht_Anna.mp3"}
    assert club("PUT", url + "?filename=kuer.exe", content=MP3).status_code == 422

    boden = org("POST", f"competitions/{CID}/panels", json={
        "apparatus": "Boden", "durchgang": 1, "seats": {"D1": ["D1", "E1"]}}).json()["panel"]
    pin = org("POST", f"competitions/{CID}/panels/{boden}/pins", json={}).json()["pins"]["D1"]
    boden_d1 = login(client, "/auth/seat", {"competition_id": CID, "pin": pin})
    played = boden_d1("GET", url)
    assert played.status_code == 200 and played.content == MP3
    assert played.headers["content-type"] == "audio/mpeg"
    _, _, balken_seats = balken_panel(client, org, [anna["id"]])
    assert balken_seats["D1"]("GET", url).status_code == 403


def test_staff_accounts(app_factory):
    client = app_factory()
    assert client.post("/auth/staff", json={"username": "admin", "password": "wrong"}).status_code == 401
    org = login(client, "/auth/staff", {"username": ADMIN[0], "password": ADMIN[1]})
    r = org("POST", "staff", json={"username": "kampfrichter", "password": "a-long-password", "role": "head_judge"})
    assert r.status_code == 201
    head = login(client, "/auth/staff", {"username": "kampfrichter", "password": "a-long-password"})
    assert head("GET", "auth/me").json()["role"] == "head_judge"
    r = head("POST", "staff", json={"username": "someone", "password": "a-long-password", "role": "organiser"})
    assert r.status_code == 403


def xlsx(*rows) -> bytes:
    import io
    from openpyxl import Workbook
    wb = Workbook()
    for row in rows:
        wb.active.append(list(row))
    buffer = io.BytesIO()
    wb.save(buffer)
    return buffer.getvalue()


def test_excel_import_template_and_restart(app_factory):
    client = app_factory()
    org, club, anna = setup_competition(client)
    template = club("GET", f"competitions/{CID}/entry-template.xlsx")
    assert template.status_code == 200 and template.headers["content-type"].startswith("application/vnd.openxml")

    bad = club("POST", f"competitions/{CID}/entries-import",
               content=xlsx(("Vorname", "Nachname", "Jahrgang", "Wettkampfklasse"), ("Berta", "Brandl", 2015, "W99")))
    assert bad.status_code == 422 and bad.json()["errors"][0]["column"] == "Wettkampfklasse"
    assert club("POST", f"competitions/{CID}/entries-import", content=b"not excel").status_code == 422

    ok = club("POST", f"competitions/{CID}/entries-import", content=xlsx(
        ("Vorname", "Nachname", "Jahrgang", "Wettkampfklasse"),
        ("Anna", "Albrecht", 2015, "W26"),        # already registered → skipped
        ("Clara", "Christl", 2012, "WK35")))
    assert ok.status_code == 200, ok.text
    assert ok.json()["skipped"] == [2] and [e["last_name"] for e in ok.json()["created"]] == ["Christl"]

    app_factory.stop(client)
    client = app_factory()
    org.client = client
    assert [e["last_name"] for e in org("GET", f"competitions/{CID}/entries").json()] == ["Albrecht", "Christl"]


def test_certificates_and_results_excel(app_factory):
    import io
    from openpyxl import load_workbook
    client = app_factory()
    org, club, anna = setup_competition(client)
    _, _, seats = balken_panel(client, org, [anna["id"]])
    perf = f"competitions/{CID}/performances/{anna['id']}/Balken"
    seats["D1"]("POST", perf + "/e-marks", json={"deduction": "1.0"})
    seats["D2"]("POST", perf + "/e-marks", json={"deduction": "1.4"})
    seats["D1"]("POST", perf + "/confirm")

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

    excel = org("GET", f"competitions/{CID}/results.xlsx")
    sheet = load_workbook(io.BytesIO(excel.content))["W26"]
    assert [c.value for c in sheet[2]][2:4] == ["Anna", "Albrecht"]
    assert club("GET", f"competitions/{CID}/results.xlsx").status_code == 403
