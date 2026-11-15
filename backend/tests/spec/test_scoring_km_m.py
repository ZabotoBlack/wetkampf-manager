"""Spec: Kür modifiziert männlich (LK1–LK4). Optional, phase 3.

Source: DTB-Arbeitshilfe KM GTm 2026
- §1.1.2 SW: LK1–3 NE 0 / A 0.2 / B 0.4 / C 0.6 / D+ 0.8; LK4 TE 0 / NE 0.3 / A 0.5 / B 0.7 / C 0.9 / D+ 1.1
- elements: LK1 7, LK2 6, LK3 5, LK4 5 (AK70+: 4) + dismount; missing element or dismount 1.00 nA
- §1.1.3 EG I–III (Boden I–IV) 0.50 each; EG IV (not Boden) = dismount value; LK4 has no EG
- Standbonus +0.10 for a stuck landing after a dismount of at least A, not on Pauschenpferd
- §2.4 vault: D × 1.5 unless the gymnast falls; Standbonus on all vaults
"""
import pytest

from domain.points import pts
from domain.scoring import km_m_d_note, km_m_short_exercise_deduction, km_m_vault_d

pytestmark = pytest.mark.phase(3)


def test_lk2_reck_example():
    # SW: B .4 + A .2 ×3 + NE 0 ×2 + dismount A .2 = 1.2; EG I–III 1.5; EG IV (A) 0.2; Stand 0.1
    d = km_m_d_note("LK2", "Reck", ["B", "A", "A", "A", "NE", "NE"], dismount="A", groups_fulfilled=3, stuck=True)
    assert d == pts("3.0")


def test_lk4_values_and_no_element_groups():
    d = km_m_d_note("LK4", "Barren", ["A", "NE", "TE", "TE", "TE"], dismount="NE", groups_fulfilled=0, stuck=False)
    assert d == pts("1.1")
    with pytest.raises(ValueError):
        km_m_d_note("LK4", "Barren", ["A"], dismount="NE", groups_fulfilled=1, stuck=False)


def test_no_stand_bonus_on_pommel_horse():
    with_stand = km_m_d_note("LK3", "Pauschenpferd", ["A"], dismount="A", groups_fulfilled=0, stuck=True)
    without = km_m_d_note("LK3", "Pauschenpferd", ["A"], dismount="A", groups_fulfilled=0, stuck=False)
    assert with_stand == without


def test_floor_has_four_groups_and_no_dismount_group_value():
    # Boden: 4 EG × 0.5 = 2.0; SW A .2 + dismount B .4 = 0.6; no EG IV value; Stand 0.1
    d = km_m_d_note("LK1", "Boden", ["A"], dismount="B", groups_fulfilled=4, stuck=True)
    assert d == pts("2.7")


def test_short_exercise():
    assert km_m_short_exercise_deduction("LK1", ["A"] * 5, dismount_recognised=False) == pts("3.0")
    assert km_m_short_exercise_deduction("LK3", ["NE"] * 5, dismount_recognised=True) == pts("0")
    assert km_m_short_exercise_deduction("LK4", ["TE"] * 4, dismount_recognised=True, ak70=True) == pts("0")
    assert km_m_short_exercise_deduction("LK2", ["TE"] * 6, dismount_recognised=True) == pts("6.0")


def test_vault_d_multiplied_unless_fall():
    assert km_m_vault_d(pts("2.0"), fell=False, stuck=False) == pts("3.0")
    assert km_m_vault_d(pts("2.0"), fell=False, stuck=True) == pts("3.1")
    assert km_m_vault_d(pts("2.0"), fell=True, stuck=False) == pts("2.0")
    with pytest.raises(ValueError):
        km_m_vault_d(pts("2.0"), fell=True, stuck=True)
