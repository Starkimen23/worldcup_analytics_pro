"""P3H stabilized goal, scoreline and totals serving layer."""

from __future__ import annotations

import json
import pickle
from functools import lru_cache
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from backend.services.model_service import get_poisson_model_for_mode
from backend.services.runtime_artifact_loader import load_runtime_payload_if_available
from scripts.models.train_p3g_learned_lambda_residual import (
    build_current_xg_lookup,
    build_feature_row_from_fixture,
    build_history_lookup,
    team_key,
)
from src.config import DEFAULT_ENCODING
from src.runtime_artifacts import build_p3h_history_lookup_from_payload
from src.models.p3g_lambda_residual import (
    MODEL_VERSION as P3G_MODEL_VERSION,
    P3G_FEATURE_NAMES,
    predict_lambdas,
)
from src.models.p3h_stabilized_lambda_model import (
    MODEL_NAME as P3H_MODEL_NAME,
    MODEL_VERSION as P3H_MODEL_VERSION,
    RHO_MAX,
    RHO_MIN,
    bucket_probabilities,
    dixon_coles_scoreline_matrix,
    expected_total_goals,
    over_probability,
    predict_stabilized_lambdas,
)
from src.paths import PROCESSED_DATA_DIR
from src.prediction_modes import PredictionMode, parse_prediction_mode, resolve_as_of

PROJECT_ROOT = Path(__file__).resolve().parents[2]
MODEL_DIR = PROJECT_ROOT / "models" / "goal_model"
P3G_HOME_MODEL_PATH = MODEL_DIR / "p3g_home_goals_xgb.pkl"
P3G_AWAY_MODEL_PATH = MODEL_DIR / "p3g_away_goals_xgb.pkl"
P3H_METADATA_PATH = MODEL_DIR / "p3h_goal_model_metadata.json"
INTERNATIONAL_MATCHES_PATH = PROCESSED_DATA_DIR / "v4" / "international_matches_clean.csv"
TEAM_XG_PATH = PROCESSED_DATA_DIR / "enrichment" / "team_xg_features.csv"
POISSON_BASELINE_VERSION = "ensemble_v3_1"
GOAL_DERIVED_1X2_USAGE = "diagnostic_only_not_principal"


def predict_p3h_goal_distribution(
    team_a: str,
    team_b: str,
    *,
    prediction_mode: str = PredictionMode.PRE_MATCH.value,
    as_of: str | None = None,
    neutral: bool = True,
    match_importance: str = "major_tournament",
    max_goals: int = 10,
    allow_fallback: bool = True,
) -> dict[str, Any]:
    """Serve P3H scorelines while keeping 1X2 usage diagnostic only."""

    mode = parse_prediction_mode(prediction_mode)
    base_model = get_poisson_model_for_mode(POISSON_BASELINE_VERSION, prediction_mode=mode.value)
    base_expected = base_model.predict_expected_goals(team_a, team_b)
    try:
        return _predict_p3h_from_base(
            base_expected,
            base_model=base_model,
            prediction_mode=mode,
            as_of=as_of,
            neutral=neutral,
            match_importance=match_importance,
            max_goals=max_goals,
        )
    except Exception as error:
        if not allow_fallback:
            raise
        return _poisson_fallback_payload(
            base_expected,
            base_model=base_model,
            prediction_mode=mode,
            as_of=as_of,
            error=error,
        )


def _predict_p3h_from_base(
    base_expected: dict[str, Any],
    *,
    base_model: Any,
    prediction_mode: PredictionMode,
    as_of: str | None,
    neutral: bool,
    match_importance: str,
    max_goals: int,
) -> dict[str, Any]:
    metadata = _load_metadata()
    home_model, away_model = _load_p3g_boosters()
    feature_frame = _build_feature_frame(
        base_expected,
        base_model=base_model,
        prediction_mode=prediction_mode,
        as_of=as_of,
        neutral=neutral,
        match_importance=match_importance,
    )
    p3g = predict_lambdas(home_model, away_model, feature_frame)
    feature_frame["lambda_home_p3g"] = p3g.lambda_home
    feature_frame["lambda_away_p3g"] = p3g.lambda_away
    config = _selected_config(metadata)
    p3h = predict_stabilized_lambdas(
        feature_frame,
        gamma=float(config["gamma"]),
        clip_value=float(config["clip_value"]),
        total_delta=float(config["total_delta"]),
    )
    lambda_home = float(p3h.lambda_home[0])
    lambda_away = float(p3h.lambda_away[0])
    lambda_total = lambda_home + lambda_away
    feature_row = feature_frame.iloc[0]
    rho = _rho_for_feature_row(
        feature_row,
        lambda_total=lambda_total,
        strategy=str(config["rho_strategy"]),
        metadata=metadata,
    )
    matrix = dixon_coles_scoreline_matrix(lambda_home, lambda_away, rho=rho, max_goals=max_goals)
    buckets = _rounded_bucket_probabilities(matrix)
    over_under = _over_under_payload(matrix)
    top_scorelines = _top_scorelines(matrix, limit=5)
    warnings = []
    if not bool(metadata.get("promote_to_production", False)):
        warnings.append(
            {
                "code": "p3h_not_production_promoted",
                "severity": "medium",
                "message": "P3H metadata is not marked promote_to_production.",
            }
        )

    return {
        "team_a": str(base_expected["team_a"]),
        "team_b": str(base_expected["team_b"]),
        "expected_goals_team_a": round(lambda_home, 4),
        "expected_goals_team_b": round(lambda_away, 4),
        "total_expected_goals": round(lambda_total, 4),
        "lambda_home_v31": float(feature_row["lambda_home_v31"]),
        "lambda_away_v31": float(feature_row["lambda_away_v31"]),
        "lambda_home_p3g": float(p3g.lambda_home[0]),
        "lambda_away_p3g": float(p3g.lambda_away[0]),
        "lambda_home_p3h": lambda_home,
        "lambda_away_p3h": lambda_away,
        "rho_applied": rho,
        "goal_derived_1x2": buckets,
        "goal_derived_1x2_usage": GOAL_DERIVED_1X2_USAGE,
        "prob_team_a_win": buckets["home_win"],
        "prob_draw": buckets["draw"],
        "prob_team_b_win": buckets["away_win"],
        "prob_team_a_win_goal_derived": buckets["home_win"],
        "prob_draw_goal_derived": buckets["draw"],
        "prob_team_b_win_goal_derived": buckets["away_win"],
        "over_under": over_under,
        "over_under_model_version": P3H_MODEL_VERSION,
        "prob_over_1_5": over_under["over_1_5"],
        "prob_over_2_5": over_under["over_2_5"],
        "prob_over_3_5": over_under["over_3_5"],
        "prob_under_2_5": over_under["under_2_5"],
        "most_likely_score": top_scorelines[0]["scoreline"] if top_scorelines else None,
        "top_scorelines": top_scorelines,
        "score_matrix": _score_matrix_rows(matrix),
        "scoreline_matrix_source": "p3h_stabilized_lambda_model",
        "model_name": "P3HStabilizedLambdaGoalModel",
        "model_name_internal": P3H_MODEL_NAME,
        "model_version": P3H_MODEL_VERSION,
        "scoreline_model_version": P3H_MODEL_VERSION,
        "goal_model_version": P3H_MODEL_VERSION,
        "base_poisson_model_version": base_model.model_version,
        "p3g_source_model_version": str(metadata.get("p3g_source_model_version") or P3G_MODEL_VERSION),
        "rating_column_used": base_expected.get("rating_column_used"),
        "rating_column_used_team_a": base_expected.get("rating_column_used_team_a"),
        "rating_column_used_team_b": base_expected.get("rating_column_used_team_b"),
        "rating_value_team_a": base_expected.get("rating_value_team_a"),
        "rating_value_team_b": base_expected.get("rating_value_team_b"),
        "as_of": resolve_as_of(prediction_mode, as_of).isoformat(),
        "prediction_mode": prediction_mode.value,
        "p3h_parameters": {
            "selected_gamma": float(config["gamma"]),
            "selected_clip": float(config["clip_value"]),
            "selected_total_delta": float(config["total_delta"]),
            "selected_rho_strategy": str(config["rho_strategy"]),
            "rho_applied": rho,
        },
        "data_quality": {
            "fallback_used": False,
            "p2f_excluded": bool(metadata.get("p2f_excluded", True)),
            "decision_policy_features_used": bool(metadata.get("decision_policy_features_used", False)),
        },
        "warnings": warnings,
        "methodology_note": (
            "P3H stabilizes P3G learned goal intensity against Poisson v3.1, "
            "then applies regularized low-score dependence for scorelines and totals."
        ),
        "calibration_note": (
            "1X2 derived from P3H goals is diagnostic only; served 1X2 decisions remain v4.1/P2F."
        ),
        "disclaimer": "Probabilistic estimate; it does not guarantee sporting results.",
    }


def _poisson_fallback_payload(
    base_expected: dict[str, Any],
    *,
    base_model: Any,
    prediction_mode: PredictionMode,
    as_of: str | None,
    error: Exception,
) -> dict[str, Any]:
    payload = base_model.predict(base_expected["team_a"], base_expected["team_b"])
    buckets = {
        "home_win": float(payload.get("prob_team_a_win") or 0.0),
        "draw": float(payload.get("prob_draw") or 0.0),
        "away_win": float(payload.get("prob_team_b_win") or 0.0),
    }
    payload.update(
        {
            "scoreline_model_version": base_model.model_version,
            "goal_model_version": None,
            "requested_goal_model_version": P3H_MODEL_VERSION,
            "base_poisson_model_version": base_model.model_version,
            "scoreline_matrix_source": "poisson_v31_fallback_p3h_unavailable",
            "goal_derived_1x2": buckets,
            "goal_derived_1x2_usage": GOAL_DERIVED_1X2_USAGE,
            "over_under": _over_under_from_score_rows(payload.get("score_matrix", [])),
            "over_under_model_version": base_model.model_version,
            "as_of": resolve_as_of(prediction_mode, as_of).isoformat(),
            "prediction_mode": prediction_mode.value,
            "data_quality": {"fallback_used": True},
            "warnings": [
                {
                    "code": "p3h_goal_model_fallback",
                    "severity": "medium",
                    "message": f"P3H serving failed; Poisson v3.1 fallback used: {type(error).__name__}.",
                }
            ],
        }
    )
    payload["prob_over_2_5"] = payload["over_under"]["over_2_5"]
    payload["prob_under_2_5"] = payload["over_under"]["under_2_5"]
    return payload


def _build_feature_frame(
    base_expected: dict[str, Any],
    *,
    base_model: Any,
    prediction_mode: PredictionMode,
    as_of: str | None,
    neutral: bool,
    match_importance: str,
) -> pd.DataFrame:
    effective_as_of = resolve_as_of(prediction_mode, as_of)
    fixture = {
        "research_fixture_id": "p3h_serving_adhoc",
        "match_date": str(effective_as_of.date()),
        "home_team": str(base_expected["team_a"]),
        "away_team": str(base_expected["team_b"]),
        "expected_goals_home": float(base_expected["expected_goals_team_a"]),
        "expected_goals_away": float(base_expected["expected_goals_team_b"]),
    }
    context = _match_context(neutral=neutral, match_importance=match_importance)
    row = build_feature_row_from_fixture(
        fixture,
        context,
        _history_lookup(),
        _current_xg_lookup(),
        base_model,
    )
    frame = pd.DataFrame([row])
    for name in P3G_FEATURE_NAMES:
        if name not in frame.columns:
            frame[name] = 0.0
        frame[name] = pd.to_numeric(frame[name], errors="coerce").replace([np.inf, -np.inf], np.nan).fillna(0.0)
    return frame


def _match_context(*, neutral: bool, match_importance: str) -> dict[str, float]:
    importance = str(match_importance or "major_tournament").casefold()
    return {
        "is_neutral": 1.0 if neutral else 0.0,
        "is_major_tournament": 1.0 if importance in {"major_tournament", "world_cup"} else 0.0,
        "is_qualifier": 1.0 if importance == "qualifier" else 0.0,
        "is_friendly": 1.0 if importance == "friendly" else 0.0,
    }


@lru_cache(maxsize=1)
def _load_p3g_boosters() -> tuple[Any, Any]:
    with P3G_HOME_MODEL_PATH.open("rb") as handle:
        home_artifact = pickle.load(handle)
    with P3G_AWAY_MODEL_PATH.open("rb") as handle:
        away_artifact = pickle.load(handle)
    return home_artifact["booster"], away_artifact["booster"]


@lru_cache(maxsize=1)
def _load_metadata() -> dict[str, Any]:
    return json.loads(P3H_METADATA_PATH.read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def _history_lookup() -> dict[str, pd.DataFrame]:
    runtime_payload = load_runtime_payload_if_available()
    if runtime_payload:
        return build_p3h_history_lookup_from_payload(runtime_payload, team_key_func=team_key)
    matches = pd.read_csv(INTERNATIONAL_MATCHES_PATH, encoding=DEFAULT_ENCODING, low_memory=False)
    return build_history_lookup(matches)


@lru_cache(maxsize=1)
def _current_xg_lookup() -> dict[str, dict[str, float]]:
    if not TEAM_XG_PATH.exists():
        return {}
    return build_current_xg_lookup(pd.read_csv(TEAM_XG_PATH, encoding=DEFAULT_ENCODING, low_memory=False))


def _selected_config(metadata: dict[str, Any]) -> dict[str, Any]:
    selected = dict(metadata.get("selected_candidate") or {})
    return {
        "gamma": _float_or_default(selected.get("gamma", metadata.get("selected_gamma")), 0.0),
        "clip_value": _float_or_default(selected.get("clip_value", metadata.get("selected_clip")), 0.75),
        "total_delta": _float_or_default(selected.get("total_delta", metadata.get("selected_total_delta")), 0.0),
        "rho_strategy": str(selected.get("rho_strategy") or metadata.get("selected_rho_strategy") or "none"),
    }


def _rho_for_feature_row(
    row: pd.Series,
    *,
    lambda_total: float,
    strategy: str,
    metadata: dict[str, Any],
) -> float:
    params = (
        metadata.get("selected_rho_parameters_all_history_for_fixture_shadow")
        or metadata.get("selected_rho_parameters_train_split")
        or {}
    )
    resolved_strategy = str(params.get("strategy") or strategy or "none")
    if resolved_strategy == "none":
        return 0.0
    if resolved_strategy == "global_regularized":
        return _clipped_rho(params.get("rho", 0.0))
    if resolved_strategy == "expected_total_bin":
        return _clipped_rho((params.get("bins") or {}).get(_expected_total_goals_bin(lambda_total), 0.0))
    if resolved_strategy == "strength_diff_bin":
        return _clipped_rho((params.get("bins") or {}).get(_strength_diff_bin(row.get("elo_diff_abs", 0.0)), 0.0))
    return 0.0


def _score_matrix_rows(matrix: np.ndarray) -> list[dict[str, Any]]:
    rows = []
    for goals_a in range(matrix.shape[0]):
        for goals_b in range(matrix.shape[1]):
            probability = float(matrix[goals_a, goals_b])
            rows.append(
                {
                    "scoreline": f"{goals_a}-{goals_b}",
                    "team_a_goals": int(goals_a),
                    "team_b_goals": int(goals_b),
                    "probability": round(probability, 6),
                }
            )
    return rows


def _top_scorelines(matrix: np.ndarray, *, limit: int) -> list[dict[str, Any]]:
    rows = _score_matrix_rows(matrix)
    return sorted(rows, key=lambda row: float(row["probability"]), reverse=True)[:limit]


def _rounded_bucket_probabilities(matrix: np.ndarray) -> dict[str, float]:
    buckets = bucket_probabilities(matrix)
    return {
        "home_win": round(float(buckets["home_win"]), 6),
        "draw": round(float(buckets["draw"]), 6),
        "away_win": round(float(buckets["away_win"]), 6),
    }


def _over_under_payload(matrix: np.ndarray) -> dict[str, float]:
    return {
        "over_1_5": round(float(over_probability(matrix, 1)), 6),
        "under_1_5": round(float(1.0 - over_probability(matrix, 1)), 6),
        "over_2_5": round(float(over_probability(matrix, 2)), 6),
        "under_2_5": round(float(1.0 - over_probability(matrix, 2)), 6),
        "over_3_5": round(float(over_probability(matrix, 3)), 6),
        "under_3_5": round(float(1.0 - over_probability(matrix, 3)), 6),
        "expected_total_goals_from_matrix": round(float(expected_total_goals(matrix)), 6),
    }


def _over_under_from_score_rows(rows: list[dict[str, Any]]) -> dict[str, float]:
    over_1_5 = 0.0
    over_2_5 = 0.0
    over_3_5 = 0.0
    for row in rows:
        total = int(row.get("team_a_goals", 0)) + int(row.get("team_b_goals", 0))
        probability = float(row.get("probability", 0.0) or 0.0)
        if total > 1:
            over_1_5 += probability
        if total > 2:
            over_2_5 += probability
        if total > 3:
            over_3_5 += probability
    return {
        "over_1_5": round(over_1_5, 6),
        "under_1_5": round(max(0.0, 1.0 - over_1_5), 6),
        "over_2_5": round(over_2_5, 6),
        "under_2_5": round(max(0.0, 1.0 - over_2_5), 6),
        "over_3_5": round(over_3_5, 6),
        "under_3_5": round(max(0.0, 1.0 - over_3_5), 6),
    }


def _expected_total_goals_bin(lambda_total: float) -> str:
    parsed = float(lambda_total)
    if parsed < 2.25:
        return "low_total"
    if parsed < 3.00:
        return "mid_total"
    return "high_total"


def _strength_diff_bin(elo_diff_abs: Any) -> str:
    value = abs(float(elo_diff_abs or 0.0))
    if value < 75.0:
        return "close_match"
    if value < 175.0:
        return "medium_match"
    return "mismatch"


def _clipped_rho(value: Any) -> float:
    return round(float(np.clip(_float_or_default(value, 0.0), RHO_MIN, RHO_MAX)), 6)


def _float_or_default(value: Any, default: float) -> float:
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        return float(default)
    if not np.isfinite(parsed):
        return float(default)
    return parsed


__all__ = [
    "GOAL_DERIVED_1X2_USAGE",
    "P3H_MODEL_VERSION",
    "predict_p3h_goal_distribution",
]
