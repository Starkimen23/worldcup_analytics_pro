"""P3G learned lambda residual utilities."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd
import xgboost as xgb

from src.models.p3f_scoreline_reconciler import (
    bucket_probabilities,
    expected_total_goals,
    over_probability,
    poisson_scoreline_matrix,
    score_probability,
    top_scoreline,
)


MODEL_NAME = "p3g_learned_lambda_residual"
MODEL_VERSION = "p3g_2026_06_29"
LAMBDA_MIN = 0.15
LAMBDA_MAX = 4.50
EPSILON = 1e-15

P3G_FEATURE_NAMES = [
    "lambda_home_v31",
    "lambda_away_v31",
    "log_lambda_home_v31",
    "log_lambda_away_v31",
    "expected_total_goals_v31",
    "lambda_diff_v31",
    "lambda_ratio_v31",
    "elo_home",
    "elo_away",
    "elo_diff",
    "elo_diff_abs",
    "rating_home",
    "rating_away",
    "rating_diff",
    "rating_diff_abs",
    "home_goals_for_last10",
    "home_goals_against_last10",
    "away_goals_for_last10",
    "away_goals_against_last10",
    "home_avg_total_goals_last10",
    "away_avg_total_goals_last10",
    "combined_avg_total_goals_last10",
    "home_draw_rate_last10",
    "away_draw_rate_last10",
    "avg_draw_rate_last10",
    "draw_rate_diff_abs",
    "form_pts_diff_abs",
    "is_neutral",
    "is_major_tournament",
    "is_qualifier",
    "is_friendly",
    "rest_diff",
    "home_xg_for_last10",
    "home_xg_against_last10",
    "away_xg_for_last10",
    "away_xg_against_last10",
    "xg_diff",
    "xg_total_expected",
    "xg_coverage_flag",
]


@dataclass(frozen=True)
class P3GLambdaPrediction:
    lambda_home: np.ndarray
    lambda_away: np.ndarray


def make_feature_matrix(features: pd.DataFrame, feature_names: list[str] | None = None) -> np.ndarray:
    """Return the numeric P3G matrix, ignoring non-feature columns."""
    names = feature_names or P3G_FEATURE_NAMES
    missing = [name for name in names if name not in features.columns]
    if missing:
        raise ValueError(f"Missing P3G feature columns: {missing}")
    return features[names].replace([np.inf, -np.inf], np.nan).fillna(0.0).to_numpy(dtype=float)


def predict_lambdas(
    home_model: Any,
    away_model: Any,
    features: pd.DataFrame,
    *,
    feature_names: list[str] | None = None,
    lambda_min: float = LAMBDA_MIN,
    lambda_max: float = LAMBDA_MAX,
) -> P3GLambdaPrediction:
    """Predict capped positive lambdas using XGBoost residual boosters."""
    names = feature_names or P3G_FEATURE_NAMES
    matrix = make_feature_matrix(features, names)
    base_home = safe_log(features["lambda_home_v31"].to_numpy(dtype=float))
    base_away = safe_log(features["lambda_away_v31"].to_numpy(dtype=float))
    dhome = xgb.DMatrix(matrix, feature_names=names, base_margin=base_home)
    daway = xgb.DMatrix(matrix, feature_names=names, base_margin=base_away)
    lambda_home = np.asarray(home_model.predict(dhome), dtype=float)
    lambda_away = np.asarray(away_model.predict(daway), dtype=float)
    return P3GLambdaPrediction(
        lambda_home=clip_lambdas(lambda_home, lambda_min=lambda_min, lambda_max=lambda_max),
        lambda_away=clip_lambdas(lambda_away, lambda_min=lambda_min, lambda_max=lambda_max),
    )


def clip_lambdas(values: np.ndarray, *, lambda_min: float = LAMBDA_MIN, lambda_max: float = LAMBDA_MAX) -> np.ndarray:
    if lambda_min <= 0.0 or lambda_max <= lambda_min:
        raise ValueError("Invalid lambda caps.")
    parsed = np.asarray(values, dtype=float)
    parsed = np.where(np.isfinite(parsed), parsed, lambda_min)
    return np.clip(parsed, float(lambda_min), float(lambda_max))


def safe_log(values: np.ndarray) -> np.ndarray:
    return np.log(np.clip(np.asarray(values, dtype=float), EPSILON, None))


def promotion_decision(checks: dict[str, bool]) -> dict[str, bool | str]:
    """Convert guardrail checks into explicit shadow/production decisions."""
    shadow_keys = [
        "validation_scoreline_log_loss_improves",
        "test_scoreline_log_loss_not_worse",
        "global_scoreline_log_loss_improves",
        "total_goals_bias_improves",
        "over_2_5_gap_not_worse",
        "exact_score_top1_not_materially_worse",
        "p2f_simulation_separation_ok",
    ]
    production_keys = [
        "test_scoreline_log_loss_improves",
        "global_scoreline_log_loss_improves",
        "total_goals_bias_under_0_10",
        "over_2_5_gap_under_0_012",
        "exact_score_top1_at_or_above_baseline",
        "p2f_simulation_separation_ok",
        "tests_passed",
    ]
    shadow = all(bool(checks.get(key)) for key in shadow_keys)
    production = shadow and all(bool(checks.get(key)) for key in production_keys)
    failed = [key for key, value in checks.items() if not bool(value)]
    reason = (
        "P3G passes all shadow and production guardrails."
        if production
        else "P3G not production-ready; failed guardrails: " + ", ".join(failed)
    )
    return {
        "promote_to_shadow": bool(shadow),
        "promote_to_production": bool(production),
        "production_change_recommended": bool(production),
        "reason": reason,
    }


__all__ = [
    "LAMBDA_MAX",
    "LAMBDA_MIN",
    "MODEL_NAME",
    "MODEL_VERSION",
    "P3G_FEATURE_NAMES",
    "P3GLambdaPrediction",
    "bucket_probabilities",
    "clip_lambdas",
    "expected_total_goals",
    "make_feature_matrix",
    "over_probability",
    "poisson_scoreline_matrix",
    "predict_lambdas",
    "promotion_decision",
    "score_probability",
    "top_scoreline",
]
