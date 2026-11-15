"""Spec: Riegen and the Olympic rotation.

Sources: plan §1.3 (Olympic apparatus order), §2.1.7 (auto-build Riegen, start
apparatus, rotation per Durchgang).
"""
import pytest

from domain.rotation import build_riegen, olympic_order, rotation, rotation_plan

pytestmark = pytest.mark.phase(1)

W = ["Sprung", "Barren", "Balken", "Boden"]


def test_olympic_order_per_gender():
    assert olympic_order("F") == W
    assert olympic_order("M") == ["Boden", "Pauschenpferd", "Ringe", "Sprung", "Barren", "Reck"]
    with pytest.raises(ValueError):
        olympic_order("X")


def test_a_riege_rotates_in_olympic_order_from_its_start_apparatus():
    assert rotation(W, start="Balken") == ["Balken", "Boden", "Sprung", "Barren"]
    assert rotation(W, start="Sprung") == W
    with pytest.raises(ValueError):
        rotation(W, start="Reck")


def test_rotation_plan_puts_every_riege_on_every_apparatus_once():
    plan = rotation_plan(["R1", "R2", "R3", "R4"], W)
    assert plan[0] == {"R1": "Sprung", "R2": "Barren", "R3": "Balken", "R4": "Boden"}
    assert plan[1] == {"R1": "Barren", "R2": "Balken", "R3": "Boden", "R4": "Sprung"}
    assert len(plan) == 4
    for riege in ("R1", "R2", "R3", "R4"):
        assert sorted(rnd[riege] for rnd in plan) == sorted(W)
    for rnd in plan:   # never two Riegen at one apparatus
        assert len(set(rnd.values())) == len(rnd)


def test_fewer_riegen_than_apparatus_means_rest_rounds():
    plan = rotation_plan(["R1", "R2", "R3"], W)
    assert len(plan) == 4
    for riege in ("R1", "R2", "R3"):
        assert sorted(rnd[riege] for rnd in plan if riege in rnd) == sorted(W)


def test_more_riegen_than_apparatus_need_another_durchgang():
    with pytest.raises(ValueError):
        rotation_plan(["R1", "R2", "R3", "R4", "R5"], W)


def test_build_riegen(registration, club_a, club_b):
    levels = {"Sprung": "P6", "Barren": "P6", "Balken": "P6", "Boden": "P6"}
    entries = []
    for i in range(7):   # W26: 7 gymnasts
        entries.append(registration.add_entry(by=club_a if i % 2 else club_b, club="TSV Alpha" if i % 2 else "TV Beta",
                                              first_name=f"A{i}", last_name="W26", birth_year=2015,
                                              class_code="W26", levels=levels))
    for i in range(3):   # W25: 3 gymnasts
        entries.append(registration.add_entry(by=club_a, club="TSV Alpha", first_name=f"B{i}", last_name="W25",
                                              birth_year=2016, class_code="W25", levels=levels))
    riegen = build_riegen(entries, max_size=5)
    assigned = [entry_id for riege in riegen for entry_id in riege]
    assert sorted(assigned) == sorted(e.id for e in entries)        # everyone exactly once
    assert all(1 <= len(riege) <= 5 for riege in riegen)
    w25 = {e.id for e in entries if e.class_code == "W25"}
    assert any(w25 <= set(riege) for riege in riegen)                 # a class that fits stays together
    assert build_riegen(entries, max_size=5) == riegen                # deterministic
