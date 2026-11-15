"""Spec: competition configuration and entry checks, using the LKM Augsburg 2026 Ausschreibung.

Source: fixtures/lkm_augsburg_2026.yaml (transcribed from the official Ausschreibung).
"""
from pathlib import Path

import pytest

from domain.competition import PendingRuleError, load_competition
from domain.points import pts

pytestmark = pytest.mark.phase(1)

FIXTURE = Path(__file__).parent / "fixtures" / "lkm_augsburg_2026.yaml"


@pytest.fixture(scope="module")
def lkm():
    return load_competition(FIXTURE)


def issue_codes(issues):
    return sorted(i.code for i in issues)


# --- settings -------------------------------------------------------------------

def test_competition_settings(lkm):
    assert lkm.id == "lkm-augsburg-2026"
    assert lkm.ruleset == "dtb-2025"
    assert lkm.apparatus == ["Sprung", "Barren", "Balken", "Boden"]
    assert lkm.display_decimals == 3
    assert lkm.vault_counts == "best"
    assert len(lkm.classes) == 21


# --- class assignment -------------------------------------------------------------

@pytest.mark.parametrize(
    "program, birth_year, level, expected",
    [
        ("P_W", 2021, None, "W20"),
        ("P_W", 2022, None, "W20"),     # "2021 und jünger"
        ("P_W", 2017, None, "W24"),
        ("P_W", 2015, None, "W26"),
        ("P_W", 2014, None, None),      # too old for the P classes
        ("KM_W", 2016, "LK3", "WK34"),
        ("KM_W", 2008, "LK3", "WK37"),
        ("KM_W", 1990, "LK3", "WK37"),  # "2008 und älter"
        ("KM_W", 2010, "LK1", "WK46"),
        ("KM_W", 2016, "LK4", None),    # LK4 starts with Jahrgang 2015
    ],
)
def test_find_class(lkm, program, birth_year, level, expected):
    assert lkm.find_class(program=program, birth_year=birth_year, level=level) == expected


# --- allowed levels ---------------------------------------------------------------

def test_allowed_levels_differ_per_apparatus(lkm):
    assert lkm.allowed_levels("W25", "Sprung") == ["S3", "S4", "P5B", "P6", "P7", "P8A", "P8B"]
    assert lkm.allowed_levels("W25", "Boden") == ["P3", "P4", "P5", "P6", "P7", "P8"]


def test_km_class_allows_only_its_level(lkm):
    assert lkm.allowed_levels("WK34", "Balken") == ["LK3"]


# --- entry checks -----------------------------------------------------------------

def test_valid_p_entry(lkm):
    issues = lkm.check_entry("W24", 2017, {"Sprung": "P6", "Barren": "P5", "Balken": "P2", "Boden": "P7"})
    assert issues == []


def test_level_below_class_minimum(lkm):
    issues = lkm.check_entry("W26", 2015, {"Sprung": "P6", "Barren": "P5", "Balken": "P5", "Boden": "P3"})
    assert issue_codes(issues) == ["LEVEL_NOT_ALLOWED"]
    assert issues[0].apparatus == "Boden"


def test_vault_above_class_maximum(lkm):
    issues = lkm.check_entry("W24", 2017, {"Sprung": "P8A", "Barren": "P5", "Balken": "P5", "Boden": "P5"})
    assert issue_codes(issues) == ["LEVEL_NOT_ALLOWED"]


def test_wrong_jahrgang(lkm):
    issues = lkm.check_entry("W24", 2016, {"Sprung": "P6", "Barren": "P5", "Balken": "P5", "Boden": "P5"})
    assert issue_codes(issues) == ["BIRTH_YEAR_NOT_IN_CLASS"]


def test_vierkampf_requires_all_apparatus(lkm):
    issues = lkm.check_entry("W24", 2017, {"Sprung": "P6", "Barren": "P5", "Balken": "P5"})
    assert issue_codes(issues) == ["APPARATUS_MISSING"]
    assert issues[0].apparatus == "Boden"


def test_unknown_apparatus(lkm):
    issues = lkm.check_entry(
        "W24", 2017, {"Sprung": "P6", "Barren": "P5", "Balken": "P5", "Boden": "P5", "Ringe": "P5"}
    )
    assert issue_codes(issues) == ["UNKNOWN_APPARATUS"]


def test_valid_km_entry_and_wrong_level(lkm):
    ok = {"Sprung": "LK3", "Barren": "LK3", "Balken": "LK3", "Boden": "LK3"}
    assert lkm.check_entry("WK34", 2015, ok) == []
    issues = lkm.check_entry("WK34", 2015, {**ok, "Boden": "LK2"})
    assert issue_codes(issues) == ["LEVEL_NOT_ALLOWED"]


def test_unknown_class(lkm):
    with pytest.raises(KeyError):
        lkm.check_entry("W99", 2017, {})


# --- devices and vaults -----------------------------------------------------------

@pytest.mark.parametrize(
    "level, devices",
    [
        ("P5", {"Reck"}),
        ("P6", {"Reck", "Stufenbarren"}),
        ("P7", {"Stufenbarren"}),
        ("LK4", {"Reck", "Stufenbarren"}),
        ("LK1", {"Stufenbarren"}),
    ],
)
def test_bars_device_per_level(lkm, level, devices):
    assert lkm.bars_devices(level) == devices


def test_vault_d_values(lkm):
    assert lkm.vault_d("P5B") == pts("5.0")
    assert lkm.vault_d("P8A") == lkm.vault_d("P8B") == pts("8.0")
    assert lkm.vault_d("P9B") == pts("9.0")


def test_unknown_turngau_vault_value_refuses_to_guess(lkm):
    with pytest.raises(PendingRuleError):
        lkm.vault_d("S2")


def test_unknown_vault_code(lkm):
    with pytest.raises(KeyError):
        lkm.vault_d("P10")


# --- judges -----------------------------------------------------------------------

@pytest.mark.parametrize("gymnasts, judges", [(0, 0), (1, 1), (5, 1), (6, 2), (11, 3)])
def test_judge_quota_per_club(lkm, gymnasts, judges):
    assert lkm.required_judges(gymnasts) == judges


# --- titles -----------------------------------------------------------------------

def test_landkreismeisterin_is_best_lk1_across_classes(lkm):
    totals = {
        "WK44": {"anna": pts("48.0")},
        "WK46": {"magali": pts("50.5")},
        "WK39": {"lena": pts("53.0")},  # LK2 is higher but does not count while LK1 has starters
    }
    result = lkm.title("Landkreismeisterin", totals)
    assert (result.holders, result.level_index) == (["magali"], 0)


def test_landkreismeisterin_falls_back_to_lk2(lkm):
    totals = {"WK40": {"lena": pts("53.0"), "mia": pts("52.0")}}
    result = lkm.title("Landkreismeisterin", totals)
    assert (result.holders, result.level_index) == (["lena"], 1)


def test_landkreissiegerin_from_lk3(lkm):
    totals = {"WK34": {"vanessa": pts("47.5")}, "WK36": {"sara": pts("46.0")}, "WK30": {"tom": pts("49.0")}}
    assert lkm.title("Landkreissiegerin", totals).holders == ["vanessa"]


def test_unknown_title(lkm):
    with pytest.raises(KeyError):
        lkm.title("Gaumeisterin", {})
