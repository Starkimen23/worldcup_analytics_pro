"""P3H stabilized learned lambda goal model utilities."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping

import numpy as np
import pandas as pd

from src.models.p3f_scoreline_reconciler import (
    bucket_probabilities,
    expected_total_goals,
    normalize_matrix,
    over_probability,
    poisson_scoreline_matrix,
    score_probability,
    top_scoreline,
)
from src.models.p3g_lambda_residual import LAMBDA_MAX, LAMBDA_MIN


MODEL_NAME = "p3h_stabilized_lambda_model"
MODEL_VERSION = "p3h_2026_06_29"
EPSILON = 1e-15

GAMMA_GRID = [0.00, 0.10, 0.15, 0.20, 0.25, 0.30, 0.40, 0.50, 0.65, 0.80, 1.00]
CLIP_GRID = [0.15, 0.25, 0.35, 0.50, 0.75]
TOTAL_DELTA_GRID = [-0.08, -0.06, -0.04, -0.02, 0.00, 0.02, 0.04, 0.06, 0.08]
RHO_MIN = -0.20
RHO_MAX = 0.20
RHO_GRID = [-0.20, -0.15, -0.10, -0.05, -0.025, 0.00, 0.025, 0.05, 0.10, 0.15, 0.20]
RHO_STRATEGIES = ["none", "global_regularized", "expected_total_bin", "strength_diff_bin"]


@dataclass(frozen=True)
class P3HLambdaPrediction:
    """Container for stabilized home/away expected goals."""

    lambda_home: np.ndarray
    lambda_away: np.ndarray


def predict_stabilized_lambdas(
    frame: pd.DataFrame,
    *,
    gamma: float,
    clip_value: float,
    total_delta: float = 0.0,
    lambda_min: float = LAMBDA_MIN,
    lambda_max: float = LAMBDA_MAX,
) -> P3HLambdaPrediction:
    """Build P3H lambdas from a frame with v3.1 and P3G lambda columns.

    Extra columns, including P2F decision metadata, are intentionally ignored.
    """

    required = ["lambda_home_v31", "lambda_away_v31", "lambda_home_p3g", "lambda_away_p3g"]
    missing = [column for column in required if column not in frame.columns]
    if missing:
        raise ValueError(f"Missing P3H lambda columns: {missing}")
    return shrink_lambdas(
        frame["lambda_home_v31"].to_numpy(dtype=float),
        frame["lambda_away_v31"].to_numpy(dtype=float),
        frame["lambda_home_p3g"].to_numpy(dtype=float),
        frame["lambda_away_p3g"].to_numpy(dtype=float),
        gamma=gamma,
        clip_value=clip_value,
        total_delta=total_delta,
        lambda_min=lambda_min,
        lambda_max=lambda_max,
    )


def shrink_lambdas(
    lambda_home_v31: np.ndarray,
    lambda_away_v31: np.ndarray,
    lambda_home_p3g: np.ndarray,
    lambda_away_p3g: np.ndarray,
    *,
    gamma: float,
    clip_value: float,
    total_delta: float = 0.0,
    lambda_min: float = LAMBDA_MIN,
    lambda_max: float = LAMBDA_MAX,
) -> P3HLambdaPrediction:
    """Shrink P3G log-lambda residuals back toward Poisson v3.1."""

    if clip_value <= 0.0:
        raise ValueError("clip_value must be positive.")
    if lambda_min <= 0.0 or lambda_max <= lambda_min:
        raise ValueError("Invalid lambda caps.")
    parsed_gamma = float(gamma)
    if parsed_gamma < 0.0:
        raise ValueError("gamma must be non-negative.")

    home_v31 = clip_lambdas(lambda_home_v31, lambda_min=lambda_min, lambda_max=lambda_max)
    away_v31 = clip_lambdas(lambda_away_v31, lambda_min=lambda_min, lambda_max=lambda_max)
    home_p3g = clip_lambdas(lambda_home_p3g, lambda_min=lambda_min, lambda_max=lambda_max)
    away_p3g = clip_lambdas(lambda_away_p3g, lambda_min=lambda_min, lambda_max=lambda_max)

    home_residual = np.clip(safe_log(home_p3g) - safe_log(home_v31), -float(clip_value), float(clip_value))
    away_residual = np.clip(safe_log(away_p3g) - safe_log(away_v31), -float(clip_value), float(clip_value))
    volume_scale = float(np.exp(float(total_delta) / 2.0))

    home = np.exp(safe_log(home_v31) + parsed_gamma * home_residual) * volume_scale
    away = np.exp(safe_log(away_v31) + parsed_gamma * away_residual) * volume_scale
    return P3HLambdaPrediction(
        lambda_home=clip_lambdas(home, lambda_min=lambda_min, lambda_max=lambda_max),
        lambda_away=clip_lambdas(away, lambda_min=lambda_min, lambda_max=lambda_max),
    )


def dixon_coles_scoreline_matrix(
    lambda_home: float,
    lambda_away: float,
    *,
    rho: float = 0.0,
    max_goals: int = 10,
) -> np.ndarray:
    """Return a normalized scoreline matrix with optional low-score dependence."""

    matrix = poisson_scoreline_matrix(lambda_home, lambda_away, max_goals=max_goals)
    parsed_rho = float(np.clip(float(rho), RHO_MIN, RHO_MAX))
    if abs(parsed_rho) <= EPSILON:
        return matrix
    return normalize_matrix(
        apply_dixon_coles_low_score_correction(
            matrix,
            lambda_home=float(lambda_home),
            lambda_away=float(lambda_away),
            rho=parsed_rho,
        )
    )


def apply_dixon_coles_low_score_correction(
    scoreline_matrix: np.ndarray,
    *,
    lambda_home: float,
    lambda_away: float,
    rho: float,
) -> np.ndarray:
    """Apply the Dixon-Coles low-score correction with non-negative factors."""

    adjusted = np.asarray(scoreline_matrix, dtype=float).copy()
    parsed_rho = float(np.clip(float(rho), RHO_MIN, RHO_MAX))
    home = max(float(lambda_home), EPSILON)
    away = max(float(lambda_away), EPSILON)
    adjusted[0, 0] *= max(0.0, 1.0 - home * away * parsed_rho)
    adjusted[0, 1] *= max(0.0, 1.0 + home * parsed_rho)
    adjusted[1, 0] *= max(0.0, 1.0 + away * parsed_rho)
    adjusted[1, 1] *= max(0.0, 1.0 - parsed_rho)
    return adjusted


def clip_lambdas(
    values: np.ndarray,
    *,
    lambda_min: float = LAMBDA_MIN,
    lambda_max: float = LAMBDA_MAX,
) -> np.ndarray:
    parsed = np.asarray(values, dtype=float)
    parsed = np.where(np.isfinite(parsed), parsed, lambda_min)
    return np.clip(parsed, float(lambda_min), float(lambda_max))


def safe_log(values: np.ndarray) -> np.ndarray:
    return np.log(np.clip(np.asarray(values, dtype=float), EPSILON, None))


def promotion_decision(
    checks: Mapping[str, bool],
    *,
    selected_parameters: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Convert P3H guardrails into explicit shadow/production decisions."""

    shadow_keys = [
        "global_scoreline_log_loss_improves",
        "total_goals_bias_improves",
        "exact_top1_at_or_above_baseline",
        "one_x_two_log_loss_improves",
        "p2f_untouched",
    ]
    production_keys = [
        "rolling_mean_scoreline_log_loss_improves",
        "material_fold_worse_count_ok",
        "test_scoreline_log_loss_not_materially_worse",
        "global_scoreline_log_loss_improves",
        "total_goals_bias_under_0_10",
        "over_2_5_guardrail_ok",
        "exact_top1_at_or_above_baseline",
        "one_x_two_log_loss_improves",
        "tests_passed",
        "p2f_untouched",
    ]
    shadow = all(bool(checks.get(key)) for key in shadow_keys)
    production = shadow and all(bool(checks.get(key)) for key in production_keys)
    failed = [key for key, value in checks.items() if not bool(value)]
    reason = (
        "P3H passes shadow and production guardrails."
        if production
        else "P3H not production-ready; failed guardrails: " + ", ".join(failed)
    )
    parameters = dict(selected_parameters or {})
    return {
        "promote_to_shadow": bool(shadow),
        "promote_to_production": bool(production),
        "production_change_recommended": bool(production),
        "selected_gamma": parameters.get("gamma"),
        "selected_clip": parameters.get("clip_value"),
        "selected_total_delta": parameters.get("total_delta"),
        "selected_rho_strategy": parameters.get("rho_strategy"),
        "reason": reason,
    }


__all__ = [
    "CLIP_GRID",
    "EPSILON",
    "GAMMA_GRID",
    "LAMBDA_MAX",
    "LAMBDA_MIN",
    "MODEL_NAME",
    "MODEL_VERSION",
    "P3HLambdaPrediction",
    "RHO_GRID",
    "RHO_MAX",
    "RHO_MIN",
    "RHO_STRATEGIES",
    "TOTAL_DELTA_GRID",
    "apply_dixon_coles_low_score_correction",
    "bucket_probabilities",
    "clip_lambdas",
    "dixon_coles_scoreline_matrix",
    "expected_total_goals",
    "over_probability",
    "poisson_scoreline_matrix",
    "predict_stabilized_lambdas",
    "promotion_decision",
    "safe_log",
    "score_probability",
    "shrink_lambdas",
    "top_scoreline",
]
