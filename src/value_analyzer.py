"""Manual decimal-odds value math for analytics-only comparisons."""

from __future__ import annotations


def implied_probability_from_decimal_odds(decimal_odds: float) -> float:
    """Convert decimal odds to implied probability."""
    odds = float(decimal_odds)
    if odds <= 1:
        raise ValueError("decimal_odds must be greater than 1.")
    return round(1 / odds, 4)


def compute_value_edge(model_probability: float, decimal_odds: float) -> dict:
    """Compare model probability to manual decimal-odds implied probability."""
    model_probability = float(model_probability)
    implied_probability = implied_probability_from_decimal_odds(decimal_odds)
    edge = round(model_probability - implied_probability, 4)
    return {
        "model_probability": round(model_probability, 4),
        "decimal_odds": float(decimal_odds),
        "implied_probability": implied_probability,
        "edge": edge,
        "edge_label": _edge_label(edge),
        "disclaimer": (
            "Analytical value is a mathematical comparison only. It is not financial "
            "advice and not a betting recommendation."
        ),
    }


def _edge_label(edge: float) -> str:
    if edge > 0.02:
        return "Positive value"
    if edge < -0.02:
        return "Negative value"
    return "Neutral"
