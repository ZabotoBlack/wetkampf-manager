"""Spec: team scoring N : M : K and class merging. Phase 2.

Sources:
- STB Mannschaft P-Stufen w 2025: 8 compete, 5 per apparatus, best 3 count
- BTV Schwaben Bezirksmannschaftsmeisterschaft w 2026: max 6, 5 per apparatus, 4 count;
  classes merged when fewer than 3 teams
- BTV Schwaben Bezirksmeisterschaft w 2026: fewer than 3 entries → into the next higher age class
"""
import pytest

from domain.points import pts
from domain.ranking import TeamMode, merge_small_classes, team_apparatus_score, team_total

pytestmark = pytest.mark.phase(2)

BEZIRK = TeamMode(team_size=6, per_apparatus=5, counting=4)
STB_P = TeamMode(team_size=8, per_apparatus=5, counting=3)


def test_best_k_scores_count():
    scores = [pts("13.2"), pts("12.1"), pts("14.0"), pts("11.0"), pts("12.5")]
    assert team_apparatus_score(BEZIRK, scores) == pts("51.8")
    assert team_apparatus_score(STB_P, scores) == pts("39.7")


def test_fewer_scores_than_counting_just_sums():
    assert team_apparatus_score(BEZIRK, [pts("13.0"), pts("12.0")]) == pts("25.0")


def test_more_than_m_gymnasts_on_an_apparatus_is_rejected():
    with pytest.raises(ValueError):
        team_apparatus_score(BEZIRK, [pts("10")] * 6)


def test_team_total_sums_apparatus():
    total = team_total(BEZIRK, {
        "Sprung": [pts("13"), pts("13"), pts("13"), pts("13"), pts("1")],
        "Boden": [pts("12"), pts("12"), pts("12"), pts("12")],
    })
    assert total == pts("100")


def test_invalid_team_mode():
    with pytest.raises(ValueError):
        TeamMode(team_size=6, per_apparatus=7, counting=4)
    with pytest.raises(ValueError):
        TeamMode(team_size=6, per_apparatus=5, counting=6)


def test_small_classes_merge_into_next_older_class():
    counts = [("W20", 2), ("W21", 5), ("W22", 4)]
    assert merge_small_classes(counts, minimum=3) == {"W20": "W21"}


def test_last_class_merges_backwards():
    counts = [("W25", 6), ("W26", 1)]
    assert merge_small_classes(counts, minimum=3) == {"W26": "W25"}


def test_chain_of_small_classes_merges_into_first_big_enough_one():
    counts = [("A", 1), ("B", 1), ("C", 5)]
    assert merge_small_classes(counts, minimum=3) == {"A": "C", "B": "C"}
