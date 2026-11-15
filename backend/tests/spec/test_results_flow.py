"""Spec: live and final results built from confirmed scores.

Sources: plan §2.3.1 (rankings per class), §0 (shared places, exact sums),
§1.11 (cross-class titles with fallback). Only confirmed scores count (§2.2.3).
"""
import pytest

from domain.points import pts

pytestmark = pytest.mark.phase(1)

APPARATUS = ("Sprung", "Barren", "Balken", "Boden")


def judge(desk, panels, entry, deductions, d=None, only=APPARATUS):
    """Score ``entry`` on each apparatus in ``only``: deductions = (E1, E2); d for Kür."""
    for app in only:
        _, seats = panels[app]
        if d is not None:
            desk.set_d(by=seats["D1"], entry_id=entry.id, apparatus=app, value=d)
        e1, e2 = deductions[app] if isinstance(deductions, dict) else deductions
        desk.submit_e(by=seats["D1"], entry_id=entry.id, apparatus=app, deduction=e1)
        desk.submit_e(by=seats["D2"], entry_id=entry.id, apparatus=app, deduction=e2)
        desk.confirm(by=seats["D1"], entry_id=entry.id, apparatus=app)


ANNA = {"Sprung": ("1.0", "1.0"), "Barren": ("1.0", "1.2"), "Balken": ("1.0", "1.4"), "Boden": ("0.8", "1.0")}
# anna (P6/P6/P5/P6): 15.0 + 14.9 + 13.8 + 15.1 = 58.8; berta (P7 ×4) with 2.0/2.0: 4 × 15.0 = 60.0


def test_class_ranking_by_all_around_total(desk, all_panels, field):
    judge(desk, all_panels, field.anna, ANNA)
    judge(desk, all_panels, field.berta, ("2.0", "2.0"))
    rows = desk.class_results("W26")
    assert [(r.entry_id, r.place, r.total) for r in rows] == [
        (field.berta.id, 1, pts("60.0")),
        (field.anna.id, 2, pts("58.8")),
    ]
    assert rows[1].scores == {"Sprung": pts("15.0"), "Barren": pts("14.9"), "Balken": pts("13.8"), "Boden": pts("15.1")}
    assert rows[1].club == "TSV Alpha"
    assert all(r.complete for r in rows)


def test_gymnasts_without_any_confirmed_score_are_not_listed(desk, all_panels, field):
    judge(desk, all_panels, field.anna, ANNA)
    assert [r.entry_id for r in desk.class_results("W26")] == [field.anna.id]


def test_equal_totals_share_the_place(desk, all_panels, field):
    judge(desk, all_panels, field.anna, ANNA)
    judge(desk, all_panels, field.dora, ANNA)
    judge(desk, all_panels, field.berta, ("3.0", "3.0"))     # 4 × 14.0 = 56.0
    rows = desk.class_results("W26")
    assert [(r.entry_id, r.place) for r in rows] == [
        (field.anna.id, 1), (field.dora.id, 1), (field.berta.id, 3)]   # ties ordered by name


def test_live_results_are_provisional_until_every_apparatus_is_done(desk, all_panels, field):
    judge(desk, all_panels, field.anna, ANNA, only=("Sprung", "Barren"))
    (row,) = desk.class_results("W26")
    assert row.total == pts("29.9") and row.complete is False


def test_not_started_apparatus_counts_nothing_but_completes_the_row(desk, all_panels, field):
    judge(desk, all_panels, field.anna, ANNA, only=("Sprung", "Barren", "Balken"))
    boden, seats = all_panels["Boden"]
    desk.mark_not_started(by=seats["D1"], panel=boden, entry_id=field.anna.id)
    (row,) = desk.class_results("W26")
    assert row.total == pts("43.7") and row.complete is True
    assert "Boden" not in row.scores


def test_a_correction_changes_the_ranking(desk, all_panels, field):
    judge(desk, all_panels, field.anna, ANNA)
    judge(desk, all_panels, field.berta, ("2.0", "2.0"))
    _, seats = all_panels["Balken"]
    desk.correct(by=seats["D1"], entry_id=field.berta.id, apparatus="Balken", reason="Anfrage", d="5.0")
    assert [(r.entry_id, r.place) for r in desk.class_results("W26")] == [(field.anna.id, 1), (field.berta.id, 2)]


def test_titles_use_the_class_totals_with_fallback(desk, all_panels, field):
    judge(desk, all_panels, field.clara, ("1.5", "1.7"), d="5.0")   # LK3: 4 × 13.4
    siegerin = desk.title("Landkreissiegerin")
    assert (siegerin.holders, siegerin.level_index, siegerin.tie) == ([field.clara.id], 0, False)
    assert desk.title("Landkreismeisterin").holders == []           # no LK1/LK2 starters
