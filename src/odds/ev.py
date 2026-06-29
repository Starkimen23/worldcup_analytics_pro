"""Expected value and settlement helpers for offline betting simulations."""

from __future__ import annotations

from src.odds.normalization import outcome_to_result_label


def edge_probability(model_prob: float, market_prob: float) -> float:
    """Return model probability minus no-vig market probability."""
    return float(model_prob) - float(market_prob)


def expected_value(model_prob: float, decimal_odds: float) -> float:
    """Return EV per unit stake: p * odds - 1."""
    return float(model_prob) * float(decimal_odds) - 1.0


def should_bet(
    *,
    ev: float,
    edge_prob: float,
    odds: float,
    ev_threshold: float,
    edge_threshold: float,
    min_odds: float,
    max_odds: float,
) -> bool:
    """Return whether a simulated opportunity clears value filters."""
    return (
        float(ev) >= ev_threshold
        and float(edge_prob) >= edge_threshold
        and min_odds <= float(odds) <= max_odds
    )


def outcome_won(outcome: str, result_1x2: str) -> bool:
    """Return whether a home/draw/away outcome won."""
    return outcome_to_result_label(outcome) == result_1x2


def settle_profit(stake: float, decimal_odds: float, won: bool) -> float:
    """Settle one flat decimal-odds bet."""
    stake_value = float(stake)
    if stake_value < 0:
        raise ValueError("Stake cannot be negative.")
    if won:
        return stake_value * (float(decimal_odds) - 1.0)
    return -stake_value
