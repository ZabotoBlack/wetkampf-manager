"""Integration test: Score.save() must pick the right formula from
Competition.mode. The previous (FastAPI) backend had this wired wrong and
silently used the LK formula for P-Stufen too.
"""

from decimal import Decimal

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
    assert score.final_score == Decimal("12.900")


@pytest.mark.django_db
def test_score_save_uses_p_stufen_formula_for_p_competition(club, p_competition):
    gymnast = _make_gymnast(club, p_competition)
    # In P-Stufen e_note is ignored — only startwert (d_note) and deductions matter.
    score = Score.objects.create(
        gymnast=gymnast, apparatus="Boden",
        d_note=13.0, e_note=9.5, neutral_deductions=1.5,
    )
    assert score.final_score == Decimal("11.500")


@pytest.mark.django_db
def test_score_save_clamps_at_zero(club, lk_competition):
    gymnast = _make_gymnast(club, lk_competition)
    score = Score.objects.create(
        gymnast=gymnast, apparatus="Boden",
        d_note=1.0, e_note=1.0, neutral_deductions=10.0,
    )
    assert score.final_score == Decimal("0.000")


@pytest.mark.django_db
def test_score_is_exact_and_stored_with_three_decimals(club, lk_competition):
    gymnast = _make_gymnast(club, lk_competition)
    score = Score.objects.create(gymnast=gymnast, apparatus="Boden", d_note="4.1", e_note="8.625",
                                 neutral_deductions="0")
    score.refresh_from_db()
    assert (score.e_note, score.final_score) == (Decimal("8.625"), Decimal("12.725"))


@pytest.mark.django_db
def test_impossible_e_note_is_rejected_by_the_api(club, lk_competition, django_user_model):
    from rest_framework.test import APIClient
    gymnast = _make_gymnast(club, lk_competition)
    client = APIClient()
    client.force_authenticate(django_user_model.objects.create_superuser("orga", password="orga-password-123"))
    response = client.post("/api/scores/", {"gymnast": gymnast.id, "apparatus": "Boden", "d_note": "4",
                                            "e_note": "10.5", "neutral_deductions": "0"}, format="json")
    assert response.status_code == 400 and "e_note" in response.json()
