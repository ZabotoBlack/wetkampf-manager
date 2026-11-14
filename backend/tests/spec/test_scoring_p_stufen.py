"""Spec: P-Stufen scoring (male and female).

Sources:
- DTB Aufgabenbuch 2015: D-Note fixed per P-level (e.g. TTV Boden P4: "D-Note = 4,0 Punkte"),
  max = 10 + P (e.g. P7 → 17)
- DTB Aufgabenbuch GTw 2015 Klarstellungen 2019 p.6: replaced element → W.d.E. + 0.5 P.
"""
import pytest

from domain.points import pts
from domain.scoring import Averaging, p_stufen_score, p_stufen_wde

pytestmark = pytest.mark.phase(0)


def test_d_note_equals_level():
    s = p_stufen_score(level=5, e_deductions=[pts("1.2"), pts("1.2")], averaging=Averaging.DTB_W)
    assert (s.d, s.e, s.final) == (pts("5.0"), pts("8.8"), pts("13.8"))


@pytest.mark.parametrize("level", range(1, 10))
def test_maximum_is_ten_plus_level(level):
    s = p_stufen_score(level=level, e_deductions=[pts("0"), pts("0")], averaging=Averaging.DTB_W)
    assert s.final == pts(10 + level)


def test_missing_element_value_reduces_d():
    s = p_stufen_score(level=5, e_deductions=[pts("0"), pts("0")], averaging=Averaging.DTB_W, wde=pts("1.0"))
    assert s.d == pts("4.0")


def test_replaced_element_costs_value_plus_half_point():
    assert p_stufen_wde(pts("0.5"), replaced=False) == pts("0.5")
    assert p_stufen_wde(pts("0.5"), replaced=True) == pts("1.0")


def test_d_note_never_negative():
    s = p_stufen_score(level=1, e_deductions=[pts("0"), pts("0")], averaging=Averaging.DTB_W, wde=pts("1.5"))
    assert s.d == pts("0")


def test_neutral_deductions_reduce_final():
    s = p_stufen_score(level=6, e_deductions=[pts("1.0"), pts("1.0")], averaging=Averaging.DTB_W, neutral=pts("0.3"))
    assert s.final == pts("14.7")


@pytest.mark.parametrize("level", [0, 10])
def test_level_out_of_range(level):
    with pytest.raises(ValueError):
        p_stufen_score(level=level, e_deductions=[pts("0")], averaging=Averaging.DTB_W)


def test_men_use_men_averaging():
    s = p_stufen_score(level=6, e_deductions=[pts("1.0"), pts("1.2"), pts("1.9")], averaging=Averaging.DTB_M)
    assert (s.e, s.final) == (pts("8.9"), pts("14.9"))
