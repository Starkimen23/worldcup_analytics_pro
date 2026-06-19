"""Internal-only P1A.2 1X2G shadow inference service."""

from __future__ import annotations

import json
import math
import os
from functools import lru_cache
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from backend.services.v4_prediction_service import V4_MODEL_VERSION, _load_v4_state, get_team_state_asof, predict_match_v4
from src.models.p1a2_goal import P1A2GoalModel
from src.prediction_modes import PredictionMode, parse_prediction_mode, resolve_as_of

PROJECT_ROOT = Path(__file__).resolve().parents[2]
GOAL_MODELS_PATH = PROJECT_ROOT / "models" / "p1a_2" / "goal_model_candidates.json"
CANDIDATE_PATH = PROJECT_ROOT / "models" / "p1a_2" / "draft_analytica_1x2g_v1_candidate.json"

CANDIDATE_MODEL_VERSION = "draft_analytica_1x2g_v1_candidate"
CANDIDATE_SCORELINE_VERSION = "goal_model_p1a_2"
PROMOTION_STATUS = "SHADOW_ONLY"


def experimental_enabled() -> bool:
    return _env_bool("ENABLE_EXPERIMENTAL_1X2G", False)


def shadow_enabled() -> bool:
    return _env_bool("ENABLE_GOAL_MODEL_SHADOW", False)


@lru_cache(maxsize=1)
def load_p1a2_artifacts() -> tuple[P1A2GoalModel, dict[str, Any]]:
    if not GOAL_MODELS_PATH.exists():
        raise FileNotFoundError(f"Missing P1A.2 goal artifact: {GOAL_MODELS_PATH}")
    if not CANDIDATE_PATH.exists():
        raise FileNotFoundError(f"Missing P1A.2 1X2G artifact: {CANDIDATE_PATH}")
    goal_artifact = json.loads(GOAL_MODELS_PATH.read_text(encoding="utf-8"))
    candidate = json.loads(CANDIDATE_PATH.read_text(encoding="utf-8"))
    if candidate.get("promotion_status") != PROMOTION_STATUS:
        raise ValueError("P1A.2 artifact promotion status does not match SHADOW_ONLY policy.")
    return P1A2GoalModel.from_artifact(goal_artifact), candidate


def predict_p1a2_shadow(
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
    goal_model, candidate = load_p1a2_artifacts()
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
    v41_probs = np.asarray([v41["prob_team_a_win"], v41["prob_draw"], v41["prob_team_b_win"]], dtype=float)
    goal_probs = np.asarray([goal["p_home_win"], goal["p_draw"], goal["p_away_win"]], dtype=float)
    weight = float(candidate["v4_1_blend_weight"])
    probs = weight * v41_probs + (1.0 - weight) * goal_probs
    probs /= probs.sum()
    return {
        "team_a": team_a,
        "team_b": team_b,
        "as_of": v41["as_of"],
        "prediction_mode": mode.value,
        "prob_home_win": float(probs[0]),
        "prob_draw": float(probs[1]),
        "prob_away_win": float(probs[2]),
        "v4_1_probs": {"home_win": float(v41_probs[0]), "draw": float(v41_probs[1]), "away_win": float(v41_probs[2])},
        "goal_model_probs": {"home_win": float(goal_probs[0]), "draw": float(goal_probs[1]), "away_win": float(goal_probs[2])},
        "goal": goal,
        "goal_raw_features": raw,
        "v4_payload": v41,
        "blend_weight": weight,
        "match_model_version": CANDIDATE_MODEL_VERSION,
        "scoreline_model_version": CANDIDATE_SCORELINE_VERSION,
        "goal_model_version": goal_model.model_version,
        "promotion_status": PROMOTION_STATUS,
        "is_experimental": True,
    }


def goal_raw_features(home: dict[str, Any], away: dict[str, Any], *, neutral: bool, match_importance: str) -> dict[str, float]:
    home_advantage = 0.0 if neutral else 50.0
    days_home = max(float(home.get("days_since_last_match", 30.0)), 0.0)
    days_away = max(float(away.get("days_since_last_match", 30.0)), 0.0)
    return {
        "elo_home_pre": (float(home["elo"]) - 1500.0) / 400.0,
        "elo_away_pre": (float(away["elo"]) - 1500.0) / 400.0,
        "elo_diff": ((float(home["elo"]) + home_advantage) - float(away["elo"])) / 400.0,
        "attack_form_home": float(home.get("attack_form_last_10", 0.0)) / 3.0,
        "attack_form_away": float(away.get("attack_form_last_10", 0.0)) / 3.0,
        "defense_form_home": float(home.get("defense_form_last_10", 0.0)) / 3.0,
        "defense_form_away": float(away.get("defense_form_last_10", 0.0)) / 3.0,
        "rest_diff": (math.log1p(days_home) - math.log1p(days_away)) / 4.0,
        "neutral": 1.0 if neutral else 0.0,
        "competition_weight": _competition_weight(match_importance),
        "is_friendly": 1.0 if match_importance == "friendly" else 0.0,
        "is_qualifier": 1.0 if match_importance == "qualifier" else 0.0,
        "is_major_tournament": 1.0 if match_importance == "major_tournament" else 0.0,
    }


def _competition_weight(importance: str) -> float:
    return {"friendly": 0.50, "qualifier": 1.00, "major_tournament": 1.25, "competitive": 1.05}.get(importance, 0.80)


def _env_bool(name: str, default: bool) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().casefold() in {"1", "true", "yes", "on"}
