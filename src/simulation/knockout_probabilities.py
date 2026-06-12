"""Knockout advancement probabilities from regular-time Poisson output."""

from __future__ import annotations

import math
from typing import Any


def compute_knockout_advance_probabilities(
    team_a: str,
    team_b: str,
    regular_time_probabilities: dict[str, float],
    rating_a: float,
    rating_b: float,
    competitive_gap: dict[str, Any] | None = None,
) -> dict[str, float | str]:
    """Estimate who advances from regular-time 1X2 probabilities.

    The regular-time draw mass is assigned through a conditional
    extra-time/penalty prior. That prior is intentionally conservative:
    knockout tiebreakers are close to coin flips even when one team is stronger.
    """
    team_a_win = float(regular_time_probabilities.get("team_a_win_probability", 0.0))
    draw = float(regular_time_probabilities.get("draw_probability", 0.0))
    team_b_win = float(regular_time_probabilities.get("team_b_win_probability", 0.0))
    split_a = extra_time_penalty_prior(rating_a, rating_b)
    split_b = 1.0 - split_a

    if competitive_gap:
        label = competitive_gap.get("dominance_label")
        favorite_side = competitive_gap.get("favorite_side")
        bonus = {
            "Favorito claro": 0.01,
            "Favorito fuerte": 0.02,
            "Favorito elite": 0.025,
            "Favorito élite": 0.025,
            "Mismatch extremo": 0.03,
        }.get(label, 0.0)
        if favorite_side == "team_a":
            split_a = min(split_a + bonus, 0.58)
            split_b = 1.0 - split_a
        elif favorite_side == "team_b":
            split_b = min(split_b + bonus, 0.58)
            split_a = 1.0 - split_b

    advance_a = team_a_win + draw * split_a
    advance_b = team_b_win + draw * split_b
    total = advance_a + advance_b
    if total <= 0:
        advance_a = advance_b = 0.5
    else:
        advance_a /= total
        advance_b /= total
    return {
        "team_a": team_a,
        "team_b": team_b,
        "team_a_regular_win_probability": round(team_a_win, 6),
        "draw_probability": round(draw, 6),
        "team_b_regular_win_probability": round(team_b_win, 6),
        "team_a_extra_time_penalty_probability": round(split_a, 6),
        "team_b_extra_time_penalty_probability": round(split_b, 6),
        "team_a_advance_probability": round(advance_a, 6),
        "team_b_advance_probability": round(advance_b, 6),
        "advancement_probability_type": "knockout_qualification",
        "conditional_tiebreak_model": "elo_prior_extra_time_penalties",
    }


def extra_time_penalty_prior(rating_a: float, rating_b: float) -> float:
    """Return P(team A advances after a 90-minute draw)."""
    try:
        diff = float(rating_a or 50.0) - float(rating_b or 50.0)
    except (TypeError, ValueError):
        diff = 0.0
    return min(max(0.5 + 0.05 * math.tanh(diff / 25.0), 0.45), 0.55)


def label_knockout_result_surprise(
    advancing_team: str,
    team_a: str,
    team_b: str,
    advance_probabilities: dict[str, float],
) -> str:
    """Label knockout advancement surprise from final advancement probability."""
    if advancing_team == team_a:
        probability = float(advance_probabilities.get("team_a_advance_probability", 0.0))
    elif advancing_team == team_b:
        probability = float(advance_probabilities.get("team_b_advance_probability", 0.0))
    else:
        return "Empate poco frecuente"
    if probability >= 0.55:
        return "Resultado esperado"
    if probability >= 0.30:
        return "Sorpresa moderada"
    return "Alta sorpresa"
