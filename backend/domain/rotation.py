"""Riegen and the Olympic rotation. Specified by tests/spec/test_rotation.py."""
from __future__ import annotations

import math
from collections import OrderedDict
from collections.abc import Sequence

_OLYMPIC = {
    "F": ["Sprung", "Barren", "Balken", "Boden"],
    "M": ["Boden", "Pauschenpferd", "Ringe", "Sprung", "Barren", "Reck"],
}


def olympic_order(gender: str) -> list[str]:
    if gender not in _OLYMPIC:
        raise ValueError(f"unknown gender {gender!r}")
    return list(_OLYMPIC[gender])


def rotation(apparatus: Sequence[str], start: str) -> list[str]:
    """Order in which a Riege visits the apparatus, starting at ``start``."""
    if start not in apparatus:
        raise ValueError(f"{start!r} is not one of {list(apparatus)}")
    i = list(apparatus).index(start)
    return list(apparatus[i:]) + list(apparatus[:i])


def rotation_plan(riegen: Sequence[str], apparatus: Sequence[str]) -> list[dict[str, str]]:
    """One dict per round: Riege -> apparatus. Riege i starts at apparatus i."""
    n = len(apparatus)
    if len(riegen) > n:
        raise ValueError("more Riegen than apparatus: split into another Durchgang")
    return [{riege: apparatus[(i + rnd) % n] for i, riege in enumerate(riegen)} for rnd in range(n)]


def build_riegen(entries: Sequence, max_size: int) -> list[list[str]]:
    """Group by class (in input order of first appearance); split classes larger than
    ``max_size`` evenly; pack the groups first-fit into Riegen of at most ``max_size``."""
    if max_size < 1:
        raise ValueError("max_size must be at least 1")
    by_class: OrderedDict[str, list] = OrderedDict()
    for entry in entries:
        by_class.setdefault(entry.class_code, []).append(entry)
    groups: list[list[str]] = []
    for members in by_class.values():
        members = sorted(members, key=lambda e: (e.club, e.last_name, e.first_name, e.id))
        parts = math.ceil(len(members) / max_size)
        size = math.ceil(len(members) / parts)
        groups += [[e.id for e in members[i:i + size]] for i in range(0, len(members), size)]
    riegen: list[list[str]] = []
    for group in groups:
        target = next((r for r in riegen if len(r) + len(group) <= max_size), None)
        if target is None:
            riegen.append(list(group))
        else:
            target.extend(group)
    return riegen
