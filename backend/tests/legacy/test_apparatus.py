"""Legacy app: which apparatus belong to which gender.

Source: .github/copilot-instructions.md "Scoring behavior should remain consistent with
backend rules in backend/scoring.py and shared apparatus constants in constants.ts".
The backend sets are checked against the frontend constants, so the two cannot drift.
"""
import re
from pathlib import Path

import pytest

from models import Gender
from scoring import FEMALE_APPARATUS, MALE_APPARATUS, ScoringService

ROOT = Path(__file__).resolve().parents[3]


def frontend_apparatus(list_name: str) -> set[str]:
    types = (ROOT / "types.ts").read_text(encoding="utf-8")
    enum = dict(re.findall(r"(\w+)\s*=\s*'([^']+)'", re.search(r"enum Apparatus \{(.*?)\}", types, re.S).group(1)))
    constants = (ROOT / "constants.ts").read_text(encoding="utf-8")
    members = re.search(rf"{list_name}\s*=\s*\[(.*?)\]", constants, re.S).group(1)
    return {enum[m] for m in re.findall(r"Apparatus\.(\w+)", members)}


def test_backend_and_frontend_agree_on_the_apparatus():
    assert MALE_APPARATUS == frontend_apparatus("APPARATUS_MALE")
    assert FEMALE_APPARATUS == frontend_apparatus("APPARATUS_FEMALE")


@pytest.mark.parametrize("gender, apparatus, valid", [
    (Gender.MALE, "Pauschenpferd", True), (Gender.MALE, "Reck", True), (Gender.MALE, "Balken", False),
    (Gender.FEMALE, "Stufenbarren", True), (Gender.FEMALE, "Balken", True), (Gender.FEMALE, "Ringe", False),
    (Gender.FEMALE, "Barren", False), (Gender.MALE, "boden", False),
    ("X", "Boden", False),
])
def test_apparatus_per_gender(gender, apparatus, valid):
    assert ScoringService.validate_gender_apparatus(gender, apparatus) is valid
