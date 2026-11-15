"""Shared fixtures for the executable specification (covered by SPEC.lock).

Domain imports happen inside the fixtures so that a spec file of a later phase
never breaks collection of the earlier phases.
"""
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest

FIXTURES = Path(__file__).parent / "fixtures"
DEADLINE = datetime(2026, 10, 31, 22, 59, tzinfo=timezone.utc)  # 31.10.2026 23:59 MEZ

P_LEVELS = {"Sprung": "P6", "Barren": "P6", "Balken": "P5", "Boden": "P6"}
P7_LEVELS = {"Sprung": "P7", "Barren": "P7", "Balken": "P7", "Boden": "P7"}
LK3_LEVELS = {"Sprung": "LK3", "Barren": "LK3", "Balken": "LK3", "Boden": "LK3"}


class FakeClock:
    def __init__(self, now: datetime):
        self.now = now

    def __call__(self) -> datetime:
        return self.now

    def advance(self, **kwargs) -> None:
        self.now += timedelta(**kwargs)


@pytest.fixture
def lkm():
    from domain.competition import load_competition

    return load_competition(FIXTURES / "lkm_augsburg_2026.yaml")


@pytest.fixture
def clock():
    return FakeClock(datetime(2026, 10, 1, 10, 0, tzinfo=timezone.utc))


@pytest.fixture
def deadline():
    return DEADLINE


@pytest.fixture
def organiser():
    from domain.actors import Actor

    return Actor.organiser("Wettkampfleitung")


@pytest.fixture
def head_judge():
    from domain.actors import Actor

    return Actor.head_judge("Kampfrichtereinsatzleitung")


@pytest.fixture
def appeals():
    from domain.actors import Actor

    return Actor.appeals("Schiedsgericht")


@pytest.fixture
def secretary():
    from domain.actors import Actor

    return Actor.secretary("Rechenbüro")


@pytest.fixture
def club_a():
    from domain.actors import Actor

    return Actor.club_admin("TSV Alpha", "Meldung TSV Alpha")


@pytest.fixture
def club_b():
    from domain.actors import Actor

    return Actor.club_admin("TV Beta", "Meldung TV Beta")


@pytest.fixture
def registration(lkm, clock, organiser):
    from domain.registration import Registration

    reg = Registration(lkm, deadline=DEADLINE, clock=clock)
    reg.open(by=organiser)
    return reg


@pytest.fixture
def field(registration, club_a, club_b):
    """Four gymnasts: three in W26 (P-Stufen), one in WK35 (Kür modifiziert LK3)."""
    add = registration.add_entry
    return SimpleNamespace(
        anna=add(by=club_a, club="TSV Alpha", first_name="Anna", last_name="Albrecht",
                 birth_year=2015, class_code="W26", levels=P_LEVELS),
        berta=add(by=club_b, club="TV Beta", first_name="Berta", last_name="Brandl",
                  birth_year=2015, class_code="W26", levels=P7_LEVELS),
        clara=add(by=club_a, club="TSV Alpha", first_name="Clara", last_name="Christl",
                  birth_year=2012, class_code="WK35", levels=LK3_LEVELS),
        dora=add(by=club_b, club="TV Beta", first_name="Dora", last_name="Dietl",
                 birth_year=2015, class_code="W26", levels=P_LEVELS),
    )


@pytest.fixture
def desk(lkm, registration, clock):
    from domain.judging import JudgingDesk
    from domain.points import pts

    return JudgingDesk(lkm, registration, clock=clock, e_tolerance=pts("0.5"))


def _panel(desk, head_judge, field, apparatus, seats):
    panel = desk.create_panel(by=head_judge, apparatus=apparatus, durchgang=1, seats=seats)
    desk.set_start_order(by=head_judge, panel=panel,
                         entry_ids=[field.anna.id, field.berta.id, field.clara.id, field.dora.id])
    pins = desk.issue_pins(by=head_judge, panel=panel)
    return panel, {seat: desk.login(pin) for seat, pin in pins.items()}


TWO_JUDGES = {"D1": ["D1", "E1"], "D2": ["D2", "E2"]}  # LKM: D1 = E1, D2 = E2 (plan §1.8)


@pytest.fixture
def balken(desk, head_judge, field):
    """Balken panel with two judges; returns (panel id, {seat: logged-in actor})."""
    return _panel(desk, head_judge, field, "Balken", TWO_JUDGES)


@pytest.fixture
def all_panels(desk, head_judge, field):
    """One two-judge panel per apparatus: {apparatus: (panel id, {seat: actor})}."""
    return {app: _panel(desk, head_judge, field, app, TWO_JUDGES)
            for app in ("Sprung", "Barren", "Balken", "Boden")}
