"""Scoring rules: E-Note averaging, Endnote, P-Stufen, Kür modifiziert (w/m), vault helpers.

Specified by backend/tests/spec/test_scoring_*.py. Sources are cited there.
"""
from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal
from enum import Enum

from domain.errors import PendingRuleError
from domain.points import ZERO, pts, round_points

TEN = pts(10)
HALF = pts("0.5")
ONE = pts(1)


class Averaging(Enum):
    DTB_W = "dtb_w"  # GTw panels: 1 (grassroots), 2 or 4 E-judges
    DTB_M = "dtb_m"  # GTm: 4 → middle two, 3 → closest two, 2 → mean


@dataclass(frozen=True)
class Score:
    d: Decimal
    e: Decimal
    neutral: Decimal
    final: Decimal


def average_deduction(deductions: Sequence[Decimal], averaging: Averaging) -> Decimal:
    values = sorted(pts(v) for v in deductions)
    if any(v < 0 for v in values):
        raise ValueError("deductions must not be negative")
    n = len(values)
    if n == 0 or n > 4:
        raise ValueError(f"unsupported number of E-judges: {n}")
    if n == 1:
        return values[0]
    if n == 2:
        return round_points((values[0] + values[1]) / 2)
    if n == 3:
        if averaging is Averaging.DTB_W:
            raise ValueError("3 E-judges is not a GTw panel size (use 2 or 4)")
        low_gap, high_gap = values[1] - values[0], values[2] - values[1]
        if low_gap == high_gap:
            raise PendingRuleError("3 E-judges equidistant: 'two closest' is not defined")
        pair = values[:2] if low_gap < high_gap else values[1:]
        return round_points(sum(pair) / 2)
    return round_points((values[1] + values[2]) / 2)


def e_note(deductions: Sequence[Decimal], averaging: Averaging) -> Decimal:
    return max(ZERO, TEN - average_deduction(deductions, averaging))


def final_score(d: Decimal, e: Decimal, neutral: Decimal = ZERO) -> Score:
    d, e, neutral = pts(d), pts(e), pts(neutral)
    if d < 0 or neutral < 0 or not ZERO <= e <= TEN:
        raise ValueError("invalid D/E/neutral value")
    return Score(d=d, e=e, neutral=neutral, final=max(ZERO, d + e - neutral))


# --- P-Stufen --------------------------------------------------------------------

def p_stufen_wde(element_value: Decimal, replaced: bool) -> Decimal:
    """Deduction from D for a missing element; a replaced element costs +0.5 extra."""
    return pts(element_value) + (HALF if replaced else ZERO)


def p_stufen_score(
    level: int,
    e_deductions: Sequence[Decimal],
    averaging: Averaging,
    wde: Decimal = ZERO,
    neutral: Decimal = ZERO,
) -> Score:
    if isinstance(level, bool) or not isinstance(level, int) or not 1 <= level <= 9:
        raise ValueError(f"P-level must be 1..9, got {level!r}")
    d = max(ZERO, pts(level) - pts(wde))
    return final_score(d=d, e=e_note(e_deductions, averaging), neutral=neutral)


# --- shared vault helpers ----------------------------------------------------------

def best_vault(attempts: Sequence[Score]) -> Score:
    """The attempt with the higher Endnote counts (first one on a tie)."""
    if not attempts:
        raise ValueError("no vault attempts")
    best = attempts[0]
    for attempt in attempts[1:]:
        if attempt.final > best.final:
            best = attempt
    return best


def run_up_deduction(run_ups: int, required_vaults: int = 2) -> Decimal:
    """One extra run-up costs 1.00 (neutral); a further one is not allowed."""
    if not 0 <= run_ups <= required_vaults + 1:
        raise ValueError(f"{run_ups} run-ups not allowed for {required_vaults} vaults")
    return ONE if run_ups > required_vaults else ZERO


# --- Kür modifiziert weiblich ------------------------------------------------------

_W_VALUES = {
    "TE": "0", "NE": "0.05", "A": "0.1", "B": "0.2", "C": "0.3", "D": "0.4",
    "E": "0.5", "F": "0.5", "G": "0.5", "H": "0.5", "I": "0.5",
}
_W_COUNTING = {"LK1": 7, "LK2": 6, "LK3": 6, "LK4": 5}
_W_MINIMUM = {"LK1": 8, "LK2": 7, "LK3": 7, "LK4": 6}


def _check_level(level: str, table: dict) -> None:
    if level not in table:
        raise ValueError(f"unknown level {level!r}")


def _value(table: dict, element: str) -> Decimal:
    if element not in table:
        raise ValueError(f"unknown element value {element!r}")
    return pts(table[element])


def km_w_difficulty(level: str, elements: Sequence[str], dismount: str | None) -> Decimal:
    """SW = 2 × (hardest N elements + dismount)."""
    _check_level(level, _W_COUNTING)
    values = sorted((_value(_W_VALUES, e) for e in elements), reverse=True)
    total = sum(values[: _W_COUNTING[level]], ZERO)
    if dismount is not None:
        total += _value(_W_VALUES, dismount)
    return total * 2


def km_w_d_note(level: str, elements: Sequence[str], dismount: str | None, ka_fulfilled: int) -> Decimal:
    if not 0 <= ka_fulfilled <= 5:
        raise ValueError("composition requirements: 0..5")
    return km_w_difficulty(level, elements, dismount) + HALF * ka_fulfilled


def km_w_short_exercise_deduction(level: str, elements: Sequence[str]) -> Decimal:
    """Neutral deduction: 1.00 per missing element below the minimum; nothing shown → 10.00."""
    _check_level(level, _W_MINIMUM)
    for e in elements:
        _value(_W_VALUES, e)
    valid = [e for e in elements if e != "TE" or level == "LK4"]
    if not valid:
        return TEN
    return ONE * max(0, _W_MINIMUM[level] - len(valid))


def km_w_vault_d(base_value: Decimal, group: int) -> Decimal:
    if not 1 <= group <= 6:
        raise ValueError("vault group must be 1..6")
    return pts(base_value) + (pts("1.5") if group <= 5 else ZERO)


# --- Kür modifiziert männlich ------------------------------------------------------

_HIGH = ["D", "E", "F", "G", "H", "I", "J"]
_M_VALUES_LK13 = {"TE": "0", "NE": "0", "A": "0.2", "B": "0.4", "C": "0.6", **{k: "0.8" for k in _HIGH}}
_M_VALUES_LK4 = {"TE": "0", "NE": "0.3", "A": "0.5", "B": "0.7", "C": "0.9", **{k: "1.1" for k in _HIGH}}
_M_COUNTING = {"LK1": 7, "LK2": 6, "LK3": 5, "LK4": 5}
_M_APPARATUS = {"Boden", "Pauschenpferd", "Ringe", "Barren", "Reck"}


def _m_counting(level: str, ak70: bool) -> int:
    _check_level(level, _M_COUNTING)
    return 4 if (level == "LK4" and ak70) else _M_COUNTING[level]


def km_m_d_note(
    level: str,
    apparatus: str,
    elements: Sequence[str],
    dismount: str | None,
    groups_fulfilled: int,
    stuck: bool,
    ak70: bool = False,
) -> Decimal:
    if apparatus not in _M_APPARATUS:
        raise ValueError(f"unsupported apparatus for KM D-note: {apparatus!r}")
    count = _m_counting(level, ak70)
    table = _M_VALUES_LK4 if level == "LK4" else _M_VALUES_LK13
    values = sorted((_value(table, e) for e in elements), reverse=True)
    d = sum(values[:count], ZERO)
    if dismount is not None:
        d += _value(table, dismount)
    if level == "LK4":
        if groups_fulfilled != 0:
            raise ValueError("LK4 has no element groups")
    else:
        max_groups = 4 if apparatus == "Boden" else 3
        if not 0 <= groups_fulfilled <= max_groups:
            raise ValueError(f"element groups: 0..{max_groups}")
        d += HALF * groups_fulfilled
        if apparatus != "Boden" and dismount is not None:
            d += _value(_M_VALUES_LK13, dismount)
    if stuck and apparatus != "Pauschenpferd" and dismount not in (None, "NE", "TE"):
        d += pts("0.1")
    return d


def km_m_short_exercise_deduction(
    level: str, elements: Sequence[str], dismount_recognised: bool, ak70: bool = False
) -> Decimal:
    count = _m_counting(level, ak70)
    valid = [e for e in elements if e != "TE" or level == "LK4"]
    missing = max(0, count - len(valid)) + (0 if dismount_recognised else 1)
    return ONE * missing


def km_m_vault_d(base_value: Decimal, fell: bool, stuck: bool) -> Decimal:
    if fell and stuck:
        raise ValueError("a fall and a stuck landing exclude each other")
    base = pts(base_value)
    if fell:
        return base
    return round_points(base * pts("1.5")) + (pts("0.1") if stuck else ZERO)
