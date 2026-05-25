"""Unit tests for the scoring module.

These functions are the product. A wrong number here means wrong winners
at a real tournament, with no good way to recover trust afterwards.
"""

import pytest

from tournament.scoring import (
    FEMALE_APPARATUS,
    MALE_APPARATUS,
    calculate_final,
    calculate_lk,
    calculate_p_stufen,
    validate_gender_apparatus,
)


# ---------- P-Stufen ----------

class TestPStufen:
    def test_basic_subtraction(self):
        assert calculate_p_stufen(startwert=13.0, deductions=1.5) == pytest.approx(11.5)

    def test_no_deductions(self):
        assert calculate_p_stufen(startwert=12.0, deductions=0.0) == pytest.approx(12.0)

    def test_clamps_at_zero(self):
        """A gymnast should never get a negative final score."""
        assert calculate_p_stufen(startwert=10.0, deductions=15.0) == 0.0

    def test_zero_startwert(self):
        assert calculate_p_stufen(startwert=0.0, deductions=0.5) == 0.0


# ---------- LK ----------

class TestLK:
    def test_basic_formula(self):
        # D + E - Neutral
        assert calculate_lk(d_note=4.5, e_note=8.7, neutral=0.3) == pytest.approx(12.9)

    def test_no_deductions(self):
        assert calculate_lk(d_note=5.0, e_note=10.0, neutral=0.0) == pytest.approx(15.0)

    def test_clamps_at_zero(self):
        assert calculate_lk(d_note=1.0, e_note=2.0, neutral=10.0) == 0.0


# ---------- mode dispatch ----------

class TestCalculateFinal:
    def test_p_stufen_ignores_e_note(self):
        """In P-Stufen, the formula is Startwert − Abzüge — e_note is irrelevant."""
        with_e = calculate_final(mode="P_STUFEN", d_note=13.0, e_note=9.5, neutral=1.5)
        without_e = calculate_final(mode="P_STUFEN", d_note=13.0, e_note=0.0, neutral=1.5)
        assert with_e == without_e == pytest.approx(11.5)

    def test_lk_uses_e_note(self):
        result = calculate_final(mode="LK", d_note=4.5, e_note=8.7, neutral=0.3)
        assert result == pytest.approx(12.9)

    def test_unknown_mode_falls_back_to_lk(self):
        """An unrecognized mode shouldn't silently zero out scores."""
        result = calculate_final(mode="SOMETHING_NEW", d_note=4.5, e_note=8.7, neutral=0.3)
        assert result == pytest.approx(12.9)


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
