"""Integration test: Score.save() must pick the right formula from
Competition.mode. The previous (FastAPI) backend had this wired wrong and
silently used the LK formula for P-Stufen too.
"""

import pytest

from tournament.models import (
    Club,
    Competition,
    CompetitionMode,
    Gender,
    Gymnast,
    Score,
    Team,
)


@pytest.fixture
def club(db):
    return Club.objects.create(name="TV Test")


@pytest.fixture
def lk_competition(db):
    return Competition.objects.create(name="LK Test", mode=CompetitionMode.LK)


@pytest.fixture
def p_competition(db):
    return Competition.objects.create(name="P-Stufen Test", mode=CompetitionMode.P_STUFEN)


def _make_gymnast(club, competition, gender=Gender.MALE):
    team = Team.objects.create(name="Team A", club=club, competition=competition)
    return Gymnast.objects.create(name="Tester", gender=gender, team=team)


@pytest.mark.django_db
def test_score_save_uses_lk_formula_for_lk_competition(club, lk_competition):
    gymnast = _make_gymnast(club, lk_competition)
    score = Score.objects.create(
        gymnast=gymnast, apparatus="Boden",
        d_note=4.5, e_note=8.7, neutral_deductions=0.3,
    )
    assert float(score.final_score) == pytest.approx(12.9)


@pytest.mark.django_db
def test_score_save_uses_p_stufen_formula_for_p_competition(club, p_competition):
    gymnast = _make_gymnast(club, p_competition)
    # In P-Stufen e_note is ignored — only startwert (d_note) and deductions matter.
    score = Score.objects.create(
        gymnast=gymnast, apparatus="Boden",
        d_note=13.0, e_note=9.5, neutral_deductions=1.5,
    )
    assert float(score.final_score) == pytest.approx(11.5)


@pytest.mark.django_db
def test_score_save_clamps_at_zero(club, lk_competition):
    gymnast = _make_gymnast(club, lk_competition)
    score = Score.objects.create(
        gymnast=gymnast, apparatus="Boden",
        d_note=1.0, e_note=1.0, neutral_deductions=10.0,
    )
    assert float(score.final_score) == 0.0
