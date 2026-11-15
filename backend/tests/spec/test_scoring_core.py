"""Spec: E-Note averaging and Endnote formula.

Sources:
- DTB-Arbeitshilfe KM GTw 2026 §2.1.2 (Endnote = D + E − neutral, E example 2.10 → 7.90)
- DTB-Arbeitshilfe KM GTm 2026 §1.2 (4 → middle two, 3 → closest two, 2 → mean)
- DTB-Arbeitshilfe KM GTw 2026 §1.3.3 (GTw panels have 2 or 4 E-judges)
- Plan decision: a single E-judge (grassroots) uses that judge's value.
"""
import pytest

from domain.points import pts
from domain.scoring import Averaging, Score, e_note, final_score

pytestmark = pytest.mark.phase(0)


def d(*values):
    return [pts(v) for v in values]


def test_women_four_judges_drop_highest_and_lowest():
    # Arbeitshilfe GTw example: 2.00, 2.50, 1.80, 2.20 → mean(2.00, 2.20) = 2.10
    assert e_note(d("2.00", "2.50", "1.80", "2.20"), Averaging.DTB_W) == pts("7.90")


@pytest.mark.parametrize("averaging", [Averaging.DTB_W, Averaging.DTB_M])
def test_two_judges_mean(averaging):
    assert e_note(d("1.2", "1.4"), averaging) == pts("8.7")


@pytest.mark.parametrize("averaging", [Averaging.DTB_W, Averaging.DTB_M])
def test_single_judge_value_is_used(averaging):
    assert e_note(d("1.3"), averaging) == pts("8.7")


def test_women_three_e_judges_is_not_a_valid_panel():
    with pytest.raises(ValueError):
        e_note(d("1.0", "1.2", "1.4"), Averaging.DTB_W)


def test_men_three_judges_two_closest():
    assert e_note(d("1.0", "1.2", "1.9"), Averaging.DTB_M) == pts("8.9")
    assert e_note(d("0.8", "1.5", "1.6"), Averaging.DTB_M) == pts("8.45")


@pytest.mark.pending("Men, 3 E-judges, equidistant (1.0/1.2/1.4): which pair is 'closest'? Ask the BTV judge lead.")
def test_men_three_judges_equidistant():
    raise AssertionError("rule not yet defined")


def test_men_four_judges_middle_two():
    assert e_note(d("1.0", "1.4", "1.2", "2.0"), Averaging.DTB_M) == pts("8.7")


@pytest.mark.parametrize("averaging", [Averaging.DTB_W, Averaging.DTB_M])
def test_panel_size_limits(averaging):
    with pytest.raises(ValueError):
        e_note([], averaging)
    with pytest.raises(ValueError):
        e_note(d("1", "1", "1", "1", "1"), averaging)


def test_e_note_is_never_negative():
    assert e_note(d("10.5", "11.0"), Averaging.DTB_W) == pts("0")


def test_negative_deductions_are_rejected():
    with pytest.raises(ValueError):
        e_note(d("-0.1", "0.5"), Averaging.DTB_W)


def test_float_deductions_are_rejected():
    with pytest.raises(TypeError):
        e_note([1.2, 1.4], Averaging.DTB_W)


def test_endnote_formula_arbeitshilfe_example():
    # D 5.40 + E 7.90 − neutral 0.10 = 13.20
    score = final_score(d=pts("5.40"), e=pts("7.90"), neutral=pts("0.10"))
    assert score == Score(d=pts("5.40"), e=pts("7.90"), neutral=pts("0.10"), final=pts("13.20"))


def test_endnote_is_never_negative():
    assert final_score(d=pts("0.5"), e=pts("0"), neutral=pts("1.0")).final == pts("0")
