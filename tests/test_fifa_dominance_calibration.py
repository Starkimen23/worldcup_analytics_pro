import numpy as np
import pandas as pd

from src.simulation.fifa_dominance_calibration import (
    adjust_lambdas_for_competitive_gap,
    calibrate_scoreline_distribution,
    compute_competitive_gap,
    suppress_unrealistic_draws,
)
from src.simulation.poisson_probability_cache import poisson_score_matrix


def _ratings() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "model_team_name": "France",
                "fifa_rank": 1,
                "fifa_points": 1900,
                "elo_rating": 1900,
                "model_score_v3": 94,
            },
            {
                "model_team_name": "DR Congo",
                "fifa_rank": 118,
                "fifa_points": 1150,
                "elo_rating": 1375,
                "model_score_v3": 48,
            },
            {
                "model_team_name": "Spain",
                "fifa_rank": 2,
                "fifa_points": 1880,
                "elo_rating": 1880,
                "model_score_v3": 91,
            },
        ]
    )


def test_compute_competitive_gap_returns_dominance_label() -> None:
    gap = compute_competitive_gap("France", "DR Congo", _ratings())

    assert gap["favorite"] == "France"
    assert gap["dominance_label"] in {"Favorito elite", "Mismatch extremo"}
    assert gap["model_score_gap"] > 30


def test_adjust_lambdas_for_fifa_strict_increases_favorite_lambda() -> None:
    gap = compute_competitive_gap("France", "DR Congo", _ratings())

    adjustment = adjust_lambdas_for_competitive_gap(1.6, 0.9, "France", "DR Congo", gap, "fifa_strict")

    assert adjustment["adjusted_lambda_a"] > adjustment["original_lambda_a"]
    assert adjustment["adjusted_lambda_b"] < adjustment["original_lambda_b"]


def test_balanced_calibration_keeps_lambdas_close() -> None:
    gap = compute_competitive_gap("France", "DR Congo", _ratings())

    adjustment = adjust_lambdas_for_competitive_gap(1.6, 0.9, "France", "DR Congo", gap, "balanced")

    assert adjustment["adjusted_lambda_a"] == 1.6
    assert adjustment["adjusted_lambda_b"] == 0.9


def test_suppress_unrealistic_draws_reduces_draw_probability() -> None:
    gap = compute_competitive_gap("France", "DR Congo", _ratings())
    probabilities = {
        "team_a_win_probability": 0.55,
        "draw_probability": 0.28,
        "team_b_win_probability": 0.17,
    }

    adjusted = suppress_unrealistic_draws(probabilities, gap)

    assert adjusted["draw_probability"] < probabilities["draw_probability"]
    assert abs(sum(adjusted.values()) - 1.0) < 1e-9
    assert adjusted["team_a_win_probability"] > probabilities["team_a_win_probability"]


def test_calibrate_scoreline_distribution_reduces_draw_mass() -> None:
    gap = compute_competitive_gap("France", "DR Congo", _ratings())
    matrix = poisson_score_matrix(1.7, 0.8, max_goals=8)
    goals = np.arange(matrix.shape[0])
    a_goals, b_goals = np.meshgrid(goals, goals, indexing="ij")
    draw_before = matrix[a_goals == b_goals].sum()

    calibrated = calibrate_scoreline_distribution(matrix, gap, "team_a", "fifa_strict")
    draw_after = calibrated[a_goals == b_goals].sum()

    assert np.isclose(calibrated.sum(), 1.0)
    assert draw_after < draw_before
