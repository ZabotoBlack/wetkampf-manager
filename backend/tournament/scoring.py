"""Scoring for the tournament app. The rules live in ``domain.scoring`` (exact points,
3 decimals, never below 0); this module only picks the formula for the competition mode.
"""
from decimal import Decimal

from domain.points import ZERO, pts
from domain.scoring import final_score

MALE_APPARATUS = {"Boden", "Pauschenpferd", "Ringe", "Sprung", "Barren", "Reck"}
FEMALE_APPARATUS = {"Sprung", "Stufenbarren", "Balken", "Boden"}


def validate_gender_apparatus(gender: str, apparatus: str) -> bool:
    if gender == "M":
        return apparatus in MALE_APPARATUS
    if gender == "F":
        return apparatus in FEMALE_APPARATUS
    return False


def calculate_final(mode: str, d_note: Decimal | str, e_note: Decimal | str, neutral: Decimal | str) -> Decimal:
    """Endnote for one performance.

    - ``P_STUFEN``: Ausgangswert (D) − Abzüge (entered as neutral); the E-Note is not used.
    - ``LK``: D + E − neutral.
    Floats are rejected (``domain.points.pts``); values must have at most 3 decimals.
    """
    d, e, neutral = pts(d_note), pts(e_note), pts(neutral)
    if mode == "P_STUFEN":
        return final_score(d, ZERO, neutral).final
    if mode == "LK":
        return final_score(d, e, neutral).final
    raise ValueError(f"unknown competition mode {mode!r}; expected 'P_STUFEN' or 'LK'")
