"""Spec: exact points arithmetic and display.

Source: plan §0 "Numbers: never use floats".
"""
from decimal import Decimal

import pytest

from domain.points import format_points, pts

pytestmark = pytest.mark.phase(0)


def test_points_are_exact_decimals():
    assert isinstance(pts("13.2"), Decimal)
    assert pts("0.1") + pts("0.2") == pts("0.3")


def test_points_are_normalised_to_three_decimals():
    assert str(pts("13.2")) == "13.200"
    assert str(pts(13)) == "13.000"
    assert str(pts(Decimal("7.9"))) == "7.900"


def test_floats_are_rejected():
    with pytest.raises(TypeError):
        pts(13.2)


def test_more_than_three_decimals_are_rejected():
    with pytest.raises(ValueError):
        pts("1.2345")


def test_garbage_is_rejected():
    with pytest.raises(ValueError):
        pts("abc")


def test_display_german_three_decimals_by_default():
    assert format_points(pts("13.2")) == "13,200"
    assert format_points(pts("9")) == "9,000"


def test_display_two_decimals_optional():
    assert format_points(pts("13.25"), decimals=2) == "13,25"
