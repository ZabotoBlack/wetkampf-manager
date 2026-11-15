"""Spec: Kür modifiziert weiblich (LK1–LK4).

Source: DTB-Arbeitshilfe KM GTw 2026
- §2.1.3 short exercise: min. 8/7/7/6 elements, 1.00 neutral per missing element, none shown → 10.00;
  TE count only in LK4
- §2.2.2 SW: hardest 7/6/6/5 + dismount; TE 0, NE 0.05, A 0.1 … D 0.4, E–I 0.5; SW doubled
  (example LK1: C×2, B×3, A×2, NE → 1.45 × 2 = 2.90)
- §2.2.3 KA: 5 per apparatus, 0.50 each, max 2.50
- §3.1.1/3.1.3 vault: 2 vaults, higher Endnote counts; groups 1–5 +1.50 on D; 3rd run-up −1.00, no 4th
"""
import pytest

from domain.points import pts
from domain.scoring import (
    Averaging,
    Score,
    best_vault,
    e_note,
    final_score,
    km_w_d_note,
    km_w_difficulty,
    km_w_short_exercise_deduction,
    km_w_vault_d,
    run_up_deduction,
)


# --- Phase 1: what the judges need with direct D entry -----------------------

@pytest.mark.phase(1)
def test_full_arbeitshilfe_example():
    e = e_note([pts("2.00"), pts("2.50"), pts("1.80"), pts("2.20")], Averaging.DTB_W)
    assert final_score(d=pts("5.40"), e=e, neutral=pts("0.10")).final == pts("13.20")


@pytest.mark.phase(1)
@pytest.mark.parametrize(
    "level, elements, expected",
    [
        ("LK1", ["A"] * 8, "0"),
        ("LK1", ["A"] * 6, "2.0"),
        ("LK2", ["B"] * 7, "0"),
        ("LK3", ["A"] * 5 + ["TE"] * 2, "2.0"),   # TE don't count in LK1–3
        ("LK4", ["TE"] * 6, "0"),                 # TE count in LK4
        ("LK4", ["A"] * 4, "2.0"),
        ("LK2", [], "10.0"),                      # no element shown
        ("LK3", ["TE"] * 7, "10.0"),              # no valid element shown
    ],
)
def test_short_exercise_deduction(level, elements, expected):
    assert km_w_short_exercise_deduction(level, elements) == pts(expected)


@pytest.mark.phase(1)
def test_vault_d_bonus_for_groups_1_to_5():
    assert km_w_vault_d(pts("2.0"), group=1) == pts("3.5")
    assert km_w_vault_d(pts("2.4"), group=5) == pts("3.9")
    assert km_w_vault_d(pts("2.0"), group=6) == pts("2.0")   # national group 6: no bonus


@pytest.mark.phase(1)
@pytest.mark.parametrize("group", [0, 7])
def test_vault_group_out_of_range(group):
    with pytest.raises(ValueError):
        km_w_vault_d(pts("2.0"), group=group)


@pytest.mark.phase(1)
def test_better_of_two_vaults_counts():
    first = final_score(d=pts("3.5"), e=pts("8.6"), neutral=pts("0"))
    second = final_score(d=pts("3.5"), e=pts("8.9"), neutral=pts("0"))
    assert best_vault([first, second]) == second
    assert best_vault([second, first]) == second


@pytest.mark.phase(1)
def test_best_vault_needs_attempts():
    with pytest.raises(ValueError):
        best_vault([])


@pytest.mark.phase(1)
def test_run_up_deduction():
    assert run_up_deduction(2) == pts("0")
    assert run_up_deduction(3) == pts("1.0")
    with pytest.raises(ValueError):
        run_up_deduction(4)


# --- Phase 3: D-calculator ----------------------------------------------------

@pytest.mark.phase(3)
def test_difficulty_arbeitshilfe_example_lk1():
    assert km_w_difficulty("LK1", ["C", "C", "B", "B", "B", "A", "A"], dismount="NE") == pts("2.90")


@pytest.mark.phase(3)
def test_d_note_is_difficulty_plus_composition():
    d = km_w_d_note("LK1", ["C", "C", "B", "B", "B", "A", "A"], dismount="NE", ka_fulfilled=5)
    assert d == pts("5.40")


@pytest.mark.phase(3)
def test_only_hardest_elements_count():
    # LK2 counts 6 + dismount: the extra A is dropped
    assert km_w_difficulty("LK2", ["B", "B", "A", "A", "A", "A", "A"], dismount="A") == pts("1.80")


@pytest.mark.phase(3)
def test_e_to_i_are_worth_half_a_point():
    assert km_w_difficulty("LK1", ["E", "I"], dismount=None) == pts("2.0")


@pytest.mark.phase(3)
def test_te_are_worth_nothing():
    assert km_w_difficulty("LK4", ["A", "A", "TE", "TE", "TE"], dismount="A") == pts("0.6")
    assert km_w_difficulty("LK1", ["TE", "A"], dismount=None) == pts("0.2")


@pytest.mark.phase(3)
def test_composition_requirements_capped_at_five():
    with pytest.raises(ValueError):
        km_w_d_note("LK1", ["A"], dismount=None, ka_fulfilled=6)


@pytest.mark.phase(3)
def test_unknown_level_rejected():
    with pytest.raises(ValueError):
        km_w_difficulty("LK5", ["A"], dismount=None)
