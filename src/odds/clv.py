"""Closing line value helpers."""

from __future__ import annotations

import math


def clv_decimal(odds_taken: float, closing_odds: float) -> float:
    """Return decimal CLV: odds_taken / closing_odds - 1."""
    _validate(odds_taken, closing_odds)
    return float(odds_taken) / float(closing_odds) - 1.0


def clv_log(odds_taken: float, closing_odds: float) -> float:
    """Return log CLV."""
    _validate(odds_taken, closing_odds)
    return math.log(float(odds_taken) / float(closing_odds))


def _validate(odds_taken: float, closing_odds: float) -> None:
    if float(odds_taken) <= 1.0 or float(closing_odds) <= 1.0:
        raise ValueError("CLV odds must be decimal prices greater than 1.0.")
