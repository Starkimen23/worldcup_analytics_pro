"""Bankroll and staking simulation helpers.

These helpers are for offline research only. They do not place bets.
"""

from __future__ import annotations


def flat_stake(amount: float = 1.0) -> float:
    """Return a fixed non-negative stake."""
    stake = float(amount)
    if stake < 0:
        raise ValueError("Flat stake cannot be negative.")
    return stake


def kelly_fractional_stake(
    *,
    model_prob: float,
    decimal_odds: float,
    bankroll: float,
    kelly_fraction: float = 0.25,
    max_stake_pct: float = 0.01,
) -> float:
    """Return capped fractional Kelly stake for decimal odds."""
    probability = float(model_prob)
    odds = float(decimal_odds)
    bankroll_value = max(float(bankroll), 0.0)
    if odds <= 1.0:
        raise ValueError("Kelly decimal odds must be greater than 1.0.")
    if bankroll_value <= 0:
        return 0.0

    b = odds - 1.0
    q = 1.0 - probability
    f_star = (probability * b - q) / b
    if f_star <= 0:
        return 0.0
    fraction = max(min(float(kelly_fraction), 1.0), 0.0)
    cap_pct = max(float(max_stake_pct), 0.0)
    stake = bankroll_value * f_star * fraction
    return min(stake, bankroll_value * cap_pct)
