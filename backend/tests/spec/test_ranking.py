"""Spec: rankings, all-around totals, cross-class titles.

Sources:
- Plan §0: "Gleicher Platz für gleiche Leistung", next place skipped (Thüringer Wettkampfregeln GT)
- Plan §0: all-around total = plain sum of apparatus Endnoten
- LKM Augsburg 2026: title = highest score across the title classes; if that level has no
  starters, the next occupied level moves up
"""
import pytest

from domain.points import pts
from domain.ranking import allaround_total, competition_ranking, title_holders

pytestmark = pytest.mark.phase(1)


def test_shared_places_and_skipped_next_place():
    places = competition_ranking({"a": pts("13.2"), "b": pts("14.0"), "c": pts("13.2"), "d": pts("12.0")})
    assert places == {"b": 1, "a": 2, "c": 2, "d": 4}


def test_three_way_tie():
    places = competition_ranking({"a": pts("10"), "b": pts("10"), "c": pts("10"), "d": pts("9")})
    assert places == {"a": 1, "b": 1, "c": 1, "d": 4}


def test_empty_ranking():
    assert competition_ranking({}) == {}


def test_allaround_is_exact_sum():
    assert allaround_total([pts("13.2"), pts("12.1"), pts("11.05"), pts("14.65")]) == pts("51.0")


def test_title_from_first_level():
    result = title_holders([
        {"x": pts("50.1"), "y": pts("52.3")},   # LK1 classes combined
        {"z": pts("55.0")},                     # LK2
    ])
    assert (result.holders, result.level_index, result.tie) == (["y"], 0, False)


def test_title_moves_to_next_occupied_level():
    result = title_holders([{}, {"z": pts("55.0"), "w": pts("54.0")}])
    assert (result.holders, result.level_index, result.tie) == (["z"], 1, False)


def test_title_tie_is_flagged_for_wettkampfleitung():
    result = title_holders([{"x": pts("52.3"), "y": pts("52.3")}])
    assert sorted(result.holders) == ["x", "y"]
    assert result.tie is True


def test_no_starters_no_title():
    result = title_holders([{}, {}])
    assert (result.holders, result.level_index) == ([], None)
