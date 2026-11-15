"""Unit tests for the scoring module.

These functions are the product. A wrong number here means wrong winners
at a real tournament, with no good way to recover trust afterwards.
The rules themselves are specified in tests/spec (domain.scoring); these tests check
that the tournament app picks the right formula and uses exact points.
"""
from decimal import Decimal

import pytest

from tournament.scoring import (
    FEMALE_APPARATUS,
    MALE_APPARATUS,
    calculate_final,
    validate_gender_apparatus,
)

# ---------- P-Stufen: Ausgangswert − Abzüge ----------

class TestPStufen:
    def test_basic_subtraction(self):
        assert calculate_final("P_STUFEN", "13.0", "0", "1.5") == Decimal("11.500")

    def test_no_deductions(self):
        assert calculate_final("P_STUFEN", "12.0", "0", "0") == Decimal("12.000")

    def test_clamps_at_zero(self):
        """A gymnast should never get a negative final score."""
        assert calculate_final("P_STUFEN", "10.0", "0", "15.0") == Decimal("0.000")

    def test_e_note_is_ignored(self):
        """In P-Stufen, the formula is Startwert − Abzüge — e_note is irrelevant."""
        assert calculate_final("P_STUFEN", "13.0", "9.5", "1.5") == calculate_final("P_STUFEN", "13.0", "0", "1.5")


# ---------- LK: D + E − Neutral ----------

class TestLK:
    def test_basic_formula(self):
        assert calculate_final("LK", "4.5", "8.7", "0.3") == Decimal("12.900")

    def test_exact_points_not_floats(self):
        """4.1 + 8.2 is 12.299999999999999 in floating point; points are exact."""
        assert calculate_final("LK", "4.1", "8.2", "0") == Decimal("12.300")

    def test_three_decimals_from_averaged_e_notes(self):
        assert calculate_final("LK", "3.4", "8.625", "0.1") == Decimal("11.925")

    def test_clamps_at_zero(self):
        assert calculate_final("LK", "1.0", "2.0", "10.0") == Decimal("0.000")


# ---------- invalid input ----------

class TestInvalid:
    def test_unknown_mode_raises(self):
        with pytest.raises(ValueError, match="unknown competition mode"):
            calculate_final("SOMETHING_NEW", "4.5", "8.7", "0.3")

    def test_floats_are_rejected(self):
        with pytest.raises(TypeError):
            calculate_final("LK", 4.5, "8.7", "0.3")

    @pytest.mark.parametrize("d, e, neutral", [("4.1234", "8", "0"), ("4", "10.5", "0"), ("-1", "8", "0")])
    def test_impossible_marks_are_rejected(self, d, e, neutral):
        with pytest.raises(ValueError):
            calculate_final("LK", d, e, neutral)


# ---------- gender / apparatus validation ----------

class TestGenderApparatus:
    @pytest.mark.parametrize("apparatus", sorted(MALE_APPARATUS))
    def test_male_apparatus_allowed_for_male(self, apparatus):
        assert validate_gender_apparatus("M", apparatus) is True

    @pytest.mark.parametrize("apparatus", sorted(FEMALE_APPARATUS))
    def test_female_apparatus_allowed_for_female(self, apparatus):
        assert validate_gender_apparatus("F", apparatus) is True

    def test_male_cannot_use_stufenbarren(self):
        assert validate_gender_apparatus("M", "Stufenbarren") is False

    def test_male_cannot_use_balken(self):
        assert validate_gender_apparatus("M", "Balken") is False

    def test_female_cannot_use_pauschenpferd(self):
        assert validate_gender_apparatus("F", "Pauschenpferd") is False

    def test_female_cannot_use_ringe(self):
        assert validate_gender_apparatus("F", "Ringe") is False

    def test_female_cannot_use_barren(self):
        assert validate_gender_apparatus("F", "Barren") is False

    def test_female_cannot_use_reck(self):
        assert validate_gender_apparatus("F", "Reck") is False

    def test_unknown_gender(self):
        assert validate_gender_apparatus("X", "Boden") is False

    def test_unknown_apparatus(self):
        assert validate_gender_apparatus("M", "Trampolin") is False

    def test_boden_and_sprung_are_shared(self):
        """Vault and floor are the two apparatus done by both genders."""
        for shared in ("Boden", "Sprung"):
            assert validate_gender_apparatus("M", shared) is True
            assert validate_gender_apparatus("F", shared) is True
