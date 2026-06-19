"""Flag-gated P1A.4 scoreline reconciliation service for internal/canary use."""

from __future__ import annotations

import json
import os
from functools import lru_cache
from pathlib import Path
from typing import Any

import numpy as np

from backend.services.p1a_2_prediction_service import goal_raw_features
from backend.services.v4_prediction_service import (
    V4_MODEL_VERSION,
    _load_v4_state,
    get_team_state_asof,
    predict_match_v4,
)
from src.models.p1a2_goal import P1A2GoalModel, calibrated_scoreline_matrix
from src.models.p1a4_reconciliation import (
    reconcile_scoreline_matrix_to_1x2,
    scoreline_bucket_probabilities,
    scoreline_expected_goals,
    scoreline_matrix_to_rows,
)
from src.prediction_modes import PredictionMode, parse_prediction_mode, resolve_as_of

PROJECT_ROOT = Path(__file__).resolve().parents[2]
GOAL_MODELS_PATH = PROJECT_ROOT / "models" / "p1a_2" / "goal_model_candidates.json"
CANDIDATE_PATH = PROJECT_ROOT / "models" / "p1a_4" / "scoreline_reconciliation_candidate.json"

SCORELINE_MODEL_VERSION = "goal_model_p1a_2_reconciled_v1"
ALLOWED_PROMOTION_STATUSES = {"EXPERIMENTAL_ADMIN", "CANARY_USER_OPTION"}


def reconciled_goal_model_enabled() -> bool:
    return _env_bool("ENABLE_RECONCILED_GOAL_MODEL", False)


@lru_cache(maxsize=1)
def load_p1a4_artifacts() -> tuple[P1A2GoalModel, dict[str, Any]]:
    if not GOAL_MODELS_PATH.exists():
        raise FileNotFoundError(f"Missing P1A.2 goal artifact: {GOAL_MODELS_PATH}")
    if not CANDIDATE_PATH.exists():
        raise FileNotFoundError(f"Missing P1A.4 candidate artifact: {CANDIDATE_PATH}")
    goal_artifact = json.loads(GOAL_MODELS_PATH.read_text(encoding="utf-8"))
    candidate = json.loads(CANDIDATE_PATH.read_text(encoding="utf-8"))
    if candidate.get("scoreline_model_version") != SCORELINE_MODEL_VERSION:
        raise ValueError("P1A.4 artifact scoreline version mismatch.")
    if candidate.get("default") is not False:
        raise ValueError("P1A.4 artifact must remain non-default.")
    promotion = candidate.get("promotion", {})
    if promotion.get("decision") not in ALLOWED_PROMOTION_STATUSES:
        raise ValueError("P1A.4 artifact is not approved for internal/canary use.")
    return P1A2GoalModel.from_artifact(goal_artifact), candidate


def predict_p1a4_reconciled(
    team_a: str,
    team_b: str,
    *,
    prediction_mode: str = PredictionMode.PRE_MATCH.value,
    as_of: str | None = None,
    neutral: bool = True,
    match_importance: str = "major_tournament",
    live_overlay_enabled: bool | None = None,
) -> dict[str, Any]:
    mode = parse_prediction_mode(prediction_mode)
    forecast_ts = resolve_as_of(mode, as_of)
    goal_model, candidate = load_p1a4_artifacts()
    state = _load_v4_state(V4_MODEL_VERSION)
    home = get_team_state_asof(state, team_a, forecast_ts)
    away = get_team_state_asof(state, team_b, forecast_ts)
    raw = goal_raw_features(home, away, neutral=neutral, match_importance=match_importance)
    goal = goal_model.predict(raw)
    v41 = predict_match_v4(
        team_a,
        team_b,
        forecast_date=as_of,
        neutral=neutral,
        match_importance=match_importance,
        symmetrize_neutral=True,
        model_version=V4_MODEL_VERSION,
        prediction_mode=mode.value,
        live_overlay_enabled=live_overlay_enabled,
    )
    target_raw = np.asarray(
        [v41["prob_team_a_win"], v41["prob_draw"], v41["prob_team_b_win"]],
        dtype=float,
    )
    target = target_raw / target_raw.sum()
    max_goals = int(candidate["reconciliation"].get("max_goals", 10))
    calibration = goal_model.calibration
    source_matrix = calibrated_scoreline_matrix(
        float(goal["lambda_home"]),
        float(goal["lambda_away"]),
        draw_factor=float(calibration.get("draw_factor", 1.0)),
        low_score_factor=float(calibration.get("low_score_factor", 1.0)),
        rho=float(calibration.get("rho", 0.0)),
        max_goals=max_goals,
    )
    reconciled = reconcile_scoreline_matrix_to_1x2(source_matrix, *target)
    final_buckets = scoreline_bucket_probabilities(reconciled)
    expected_home, expected_away = scoreline_expected_goals(reconciled)
    rows = scoreline_matrix_to_rows(reconciled)
    top_scorelines = sorted(rows, key=lambda row: float(row["probability"]), reverse=True)[:5]
    return {
        "team_a": team_a,
        "team_b": team_b,
        "as_of": v41["as_of"],
        "prediction_mode": mode.value,
        "prob_home_win": float(target_raw[0]),
        "prob_draw": float(target_raw[1]),
        "prob_away_win": float(target_raw[2]),
        "v4_1_probs": {
            "home_win": float(target_raw[0]),
            "draw": float(target_raw[1]),
            "away_win": float(target_raw[2]),
        },
        "reconciliation_target": {
            "home_win": float(target[0]),
            "draw": float(target[1]),
            "away_win": float(target[2]),
        },
        "goal_model_probs": dict(
            zip(
                ("home_win", "draw", "away_win"),
                (float(value) for value in scoreline_bucket_probabilities(source_matrix)),
            )
        ),
        "lambda_home": float(goal["lambda_home"]),
        "lambda_away": float(goal["lambda_away"]),
        "expected_goals_home": expected_home,
        "expected_goals_away": expected_away,
        "scoreline_matrix": rows,
        "most_likely_score": str(top_scorelines[0]["scoreline"]),
        "top_scorelines": top_scorelines,
        "goal_raw_features": raw,
        "v4_payload": v41,
        "one_x_two_model_version": str(candidate["one_x_two_model_version"]),
        "scoreline_model_version": str(candidate["scoreline_model_version"]),
        "goal_model_version": goal_model.model_version,
        "promotion_status": str(candidate["promotion"]["decision"]),
        "is_experimental": True,
        "default": False,
        "matrix_sum": float(reconciled.sum()),
        "bucket_max_abs_error": float(np.max(np.abs(final_buckets - target))),
        "v4_1_probability_sum_before_reconciliation": float(target_raw.sum()),
    }


def _env_bool(name: str, default: bool) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().casefold() in {"1", "true", "yes", "on"}
