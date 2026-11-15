"""Readable names of models (Django admin, history, logs)."""

import pytest

from tournament.models import (
    Club,
    Competition,
    CompetitionMode,
    Gender,
    Gymnast,
    Permission,
    Role,
    RolePermission,
    Score,
    Team,
)


@pytest.mark.django_db
def test_role_permission_names_role_and_permission():
    link = RolePermission.objects.create(role=Role.objects.create(name="JUDGE"),
                                         permission=Permission.objects.create(name="submit:score"))
    assert str(link) == f"{link.role} → {link.permission}"


@pytest.mark.django_db
def test_score_names_gymnast_apparatus_and_final_score():
    competition = Competition.objects.create(name="LK", mode=CompetitionMode.LK)
    team = Team.objects.create(name="Team A", club=Club.objects.create(name="TV Test"), competition=competition)
    gymnast = Gymnast.objects.create(name="Anna", gender=Gender.FEMALE, team=team)
    score = Score.objects.create(gymnast=gymnast, apparatus="Balken", d_note=4, e_note=8, neutral_deductions=0)
    assert str(score) == f"Anna @ Balken: {score.final_score}"
