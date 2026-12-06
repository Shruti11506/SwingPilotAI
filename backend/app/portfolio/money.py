"""Decimal money helpers. Financial values are never floats in this engine."""

from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from typing import Union

Number = Union[int, float, str, Decimal]

#: Two-paisa precision for rupee amounts; share counts stay integers.
MONEY_QUANT = Decimal("0.01")
#: Four-place precision for intermediate work (e.g. average entry price).
PRICE_QUANT = Decimal("0.0001")


def D(value: Number) -> Decimal:
    """Coerce to Decimal without binary-float error (via str for floats)."""
    if isinstance(value, Decimal):
        return value
    if isinstance(value, float):
        return Decimal(str(value))
    try:
        return Decimal(value)
    except (InvalidOperation, TypeError) as exc:  # noqa: BLE001
        raise ValueError(f"not a numeric value: {value!r}") from exc


def money(value: Number) -> Decimal:
    """Quantize to 2 dp, half-up — the canonical form for a rupee amount."""
    return D(value).quantize(MONEY_QUANT, rounding=ROUND_HALF_UP)


def price(value: Number) -> Decimal:
    """Quantize to 4 dp — for average entry prices and per-share figures."""
    return D(value).quantize(PRICE_QUANT, rounding=ROUND_HALF_UP)


def as_float(value: Decimal) -> float:
    """For JSON/transport only — never used for further arithmetic."""
    return float(value)


ZERO = money(0)
