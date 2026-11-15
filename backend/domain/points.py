"""Exact point values: Decimal with exactly three decimals. Floats are rejected."""
from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

QUANTUM = Decimal("0.001")
ZERO = Decimal("0.000")


def pts(value: str | int | Decimal) -> Decimal:
    """Convert to a point value. Accepts str, int, Decimal; rejects float and >3 decimals."""
    if isinstance(value, (bool, float)):
        raise TypeError(f"points must not be {type(value).__name__}; use str, int or Decimal")
    if isinstance(value, Decimal):
        number = value
    elif isinstance(value, int):
        number = Decimal(value)
    elif isinstance(value, str):
        try:
            number = Decimal(value.strip())
        except InvalidOperation as exc:
            raise ValueError(f"not a number: {value!r}") from exc
    else:
        raise TypeError(f"unsupported points type: {type(value).__name__}")
    if not number.is_finite():
        raise ValueError(f"not a finite number: {value!r}")
    quantized = number.quantize(QUANTUM)
    if quantized != number:
        raise ValueError(f"points allow at most 3 decimals: {value!r}")
    return quantized


def round_points(value: Decimal) -> Decimal:
    """Round a computed value half-up to three decimals (plan §0)."""
    return value.quantize(QUANTUM, rounding=ROUND_HALF_UP)


def format_points(value: Decimal, decimals: int = 3) -> str:
    """German display format: 13.2 → '13,200' (or '13,20' with decimals=2)."""
    if decimals not in (2, 3):
        raise ValueError("decimals must be 2 or 3")
    shown = pts(value).quantize(Decimal(1).scaleb(-decimals), rounding=ROUND_HALF_UP)
    return f"{shown:.{decimals}f}".replace(".", ",")
