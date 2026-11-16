"""WebSocket push: open screens hear about every change and then fetch /events over HTTP."""
import pytest
from asgiref.sync import async_to_sync, sync_to_async
from channels.auth import AuthMiddlewareStack
from channels.routing import URLRouter
from channels.testing import WebsocketCommunicator

from competition.routing import websocket_urlpatterns
from competition.tests.test_api import ADMIN, CID, LEVELS, Party, balken_panel, setup_competition

APP = AuthMiddlewareStack(URLRouter(websocket_urlpatterns))
PATH = f"/ws/v2/competitions/{CID}/events"
# The socket's database lookups run in another thread: committed data is needed.
pytestmark = pytest.mark.django_db(transaction=True)


@pytest.fixture
def admin(django_user_model):
    return django_user_model.objects.create_superuser(username=ADMIN[0], password=ADMIN[1])


def cookie(party: Party) -> list[tuple[bytes, bytes]]:
    jar = party.client.cookies
    return [(b"cookie", f"sessionid={jar['sessionid'].value}".encode())] if "sessionid" in jar else []


def run(scenario):
    async_to_sync(scenario)()


def test_screens_are_told_about_changes(admin):
    org, _, anna = setup_competition()
    _, _, seats = balken_panel(org, [anna["id"]])
    perf = f"competitions/{CID}/performances/{anna['id']}/Balken"

    async def scenario():
        screen = WebsocketCommunicator(APP, PATH, headers=cookie(org))
        connected, _ = await screen.connect()
        assert connected
        start = await screen.receive_json_from()
        assert start["type"] == "changed" and start["cursor"] >= 0

        response = await sync_to_async(seats["D1"])("POST", perf + "/e-marks", json={"deduction": "1.0"})
        assert response.status_code == 200
        pushed = await screen.receive_json_from(timeout=3)
        assert pushed["type"] == "changed"
        assert pushed["cursor"] > start["cursor"]

        events = await sync_to_async(org)("GET", f"competitions/{CID}/events?cursor={start['cursor']}")
        assert events.json()["cursor"] == pushed["cursor"]
        await screen.disconnect()

    run(scenario)


def test_changes_without_judging_events_are_not_pushed(admin):
    """Registration and logins do not concern the live screens: no message, no wasted fetches."""
    org, club, _ = setup_competition()

    async def scenario():
        screen = WebsocketCommunicator(APP, PATH, headers=cookie(org))
        assert (await screen.connect())[0]
        await screen.receive_json_from()
        response = await sync_to_async(club)("POST", f"competitions/{CID}/entries", json={
            "club": "TSV Alpha", "first_name": "Berta", "last_name": "Bauer", "birth_year": 2015,
            "class_code": "W26", "levels": LEVELS})
        assert response.status_code == 201, response.content
        assert await screen.receive_nothing(timeout=0.5)
        await screen.disconnect()

    run(scenario)


def test_judge_seats_and_clubs_of_the_competition_may_listen(admin):
    org, club, anna = setup_competition()
    _, _, seats = balken_panel(org, [anna["id"]])

    async def scenario():
        for party in (club, seats["D2"]):
            screen = WebsocketCommunicator(APP, PATH, headers=cookie(party))
            connected, _ = await screen.connect()
            assert connected
            await screen.disconnect()

    run(scenario)


def test_anonymous_and_unknown_competitions_are_refused(admin):
    org, _, _ = setup_competition()

    async def scenario():
        anonymous = WebsocketCommunicator(APP, PATH, headers=cookie(Party()))
        assert await anonymous.connect() == (False, 4401)
        unknown = WebsocketCommunicator(APP, "/ws/v2/competitions/no-such-event/events", headers=cookie(org))
        assert await unknown.connect() == (False, 4401)

    run(scenario)


def test_foreign_origins_are_refused(admin):
    """Cross-site WebSocket hijacking: the browser would send the session cookie along."""
    from config.asgi import application
    org, _, _ = setup_competition()

    async def scenario():
        screen = WebsocketCommunicator(application, PATH,
                                       headers=[*cookie(org), (b"origin", b"https://evil.example")])
        connected, _ = await screen.connect()
        assert not connected

    run(scenario)
