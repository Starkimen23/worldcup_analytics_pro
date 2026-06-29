"""Decimal odds to raw implied probabilities."""

from __future__ import annotations

from collections.abc import Sequence


def validate_decimal_odds(odds: Sequence[float]) -> tuple[float, ...]:
    """Validate decimal odds and return them as floats."""
    parsed = tuple(float(value) for value in odds)
    if len(parsed) != 3:
        raise ValueError("1X2 odds must contain exactly three prices.")
    invalid = [value for value in parsed if value <= 1.0]
    if invalid:
        raise ValueError(f"Decimal odds must be greater than 1.0: {invalid}")
    return parsed


def implied_probabilities(odds: Sequence[float]) -> tuple[float, float, float]:
    """Return raw implied probabilities p=1/decimal_odds."""
    prices = validate_decimal_odds(odds)
    return tuple(1.0 / price for price in prices)  # type: ignore[return-value]


def overround(odds: Sequence[float]) -> float:
    """Return bookmaker overround from a 1X2 decimal odds set."""
    return float(sum(implied_probabilities(odds)))
