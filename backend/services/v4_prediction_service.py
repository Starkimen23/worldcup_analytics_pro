"""V4 softmax match prediction service.

This service powers the v4_trained_softmax_elo_form candidate model.
It does not generate score matrices. P3H attaches scorelines, heatmaps and
totals downstream while v4.1/P2F supplies served 1X2 probabilities.
"""

from __future__ import annotations

import math
import json
from bisect import bisect_left
from collections import defaultdict
from functools import lru_cache
from pathlib import Path
from typing import Any
import unicodedata

import numpy as np
import pandas as pd

from backend.services.runtime_artifact_loader import (
    load_runtime_manifest_if_available,
    load_runtime_payload_if_available,
)
from src.lite_model import load_lite_model_payload
from src.prediction_modes import PredictionMode, parse_prediction_mode, resolve_as_of


V4_LEGACY_MODEL_VERSION = "v4_trained_softmax_elo_form"
V4_MODEL_VERSION = "v4_1_weighted_softmax_elo_form"
V4_MODEL_NAME = "WeightedSoftmaxEloFormModel"
V4_LEGACY_MODEL_NAME = "SoftmaxEloFormModel"
SUPPORTED_V4_MODEL_VERSIONS = {V4_MODEL_VERSION, V4_LEGACY_MODEL_VERSION}
LABELS = ["home_win", "draw", "away_win"]
P2F_DECISION_POLICY = "p2f_elo_conditional_draw_threshold"
P2F_DECISION_POLICY_VERSION = "p2f_2026_06_29"
P2F_CLOSE_ELO_CUTOFF = 50.0
P2F_MEDIUM_ELO_CUTOFF = 150.0
P2F_CLOSE_DRAW_THRESHOLD = 0.325
P2F_MEDIUM_DRAW_THRESHOLD = 0.375

FEATURE_ORDER = [
    "elo_diff",
    "form_points_diff",
    "form_goal_diff",
    "opponent_elo_diff",
    "rest_diff",
    "is_neutral",
    "is_friendly",
    "is_qualifier",
    "is_major_tournament",
]


PROJECT_ROOT = Path(__file__).resolve().parents[2]
V4_DATA_DIR = PROJECT_ROOT / "data" / "processed" / "v4"
MATCHES_PATH = V4_DATA_DIR / "international_matches_clean.csv"
ELO_PATH = V4_DATA_DIR / "team_dynamic_elo_asof.csv"
LIVE_RATINGS_PATH = PROJECT_ROOT / "data" / "processed" / "ratings" / "team_model_ratings_v31.csv"
LIVE_CALIBRATION_STATE_PATH = PROJECT_ROOT / "data" / "processed" / "live" / "wc2026_calibration_state.json"
WEIGHTS_PATH = V4_DATA_DIR / "diagnostics" / "v4_trained_softmax_weights.csv"
WEIGHTS_PATH_BY_VERSION = {
    V4_LEGACY_MODEL_VERSION: WEIGHTS_PATH,
    V4_MODEL_VERSION: V4_DATA_DIR / "diagnostics" / "v4_1_weighted_softmax_weights.csv",
}
METADATA_PATH_BY_VERSION = {
    V4_LEGACY_MODEL_VERSION: V4_DATA_DIR / "diagnostics" / "v4_trained_softmax_metrics.csv.metadata.json",
    V4_MODEL_VERSION: V4_DATA_DIR / "diagnostics" / "v4_1_weighted_softmax_metrics.csv.metadata.json",
}


def predict_match_v4(
    team_a: str,
    team_b: str,
    *,
    forecast_date: str | None = None,
    neutral: bool = True,
    match_importance: str = "major_tournament",
    symmetrize_neutral: bool = True,
    model_version: str = V4_MODEL_VERSION,
    prediction_mode: str = PredictionMode.PRE_MATCH.value,
    live_overlay_enabled: bool | None = None,
) -> dict[str, Any]:
    """Return v4 1X2 probabilities for one match.

    For neutral matches, probabilities are symmetrized by averaging:
    A vs B and reversed B vs A mapped back to A/B perspective.
    This removes residual order/home-team bias.
    """

    resolved_model_version = _resolve_v4_model_version(model_version)
    mode = parse_prediction_mode(prediction_mode)
    forecast_ts = resolve_as_of(mode, forecast_date)
    lite_state = (
        _load_v4_lite_state()
        if resolved_model_version == V4_MODEL_VERSION
        and mode == PredictionMode.PRE_MATCH
        and forecast_date is None
        else None
    )
    if (
        lite_state is not None
        and lite_state.get("feature_store_cutoff")
        and forecast_ts > pd.Timestamp(lite_state["feature_store_cutoff"])
    ):
        state = lite_state
    else:
        state = _load_v4_state(resolved_model_version)

    probs_ab, features_ab = _predict_ordered(
        state,
        team_a,
        team_b,
        forecast_ts=forecast_ts,
        neutral=neutral,
        match_importance=match_importance,
    )

    if neutral and symmetrize_neutral:
        probs_ba, _ = _predict_ordered(
            state,
            team_b,
            team_a,
            forecast_ts=forecast_ts,
            neutral=neutral,
            match_importance=match_importance,
        )
        probs_ba_mapped = np.array([probs_ba[2], probs_ba[1], probs_ba[0]], dtype=float)
        probs = (probs_ab + probs_ba_mapped) / 2.0
        probs = probs / probs.sum()
        probability_mode = "neutral_symmetrized"
    else:
        probs = probs_ab
        probability_mode = "ordered"

    pre_overlay_probs = probs.copy()
    overlay_policy = _live_overlay_policy(
        state,
        mode,
        requested=live_overlay_enabled,
    )
    probs, live_overlay = _apply_wc2026_live_overlay(
        probs,
        team_a,
        team_b,
        enabled=overlay_policy["enabled"],
        policy=overlay_policy,
    )
    if live_overlay["applied"]:
        probability_mode = f"{probability_mode}_wc2026_live_overlay"

    decision = _decision_from_probs(probs, features_ab["elo_gap"], resolved_model_version)
    pred_idx = int(decision["pred_idx"])
    argmax_idx = int(decision["argmax_idx"])
    selected_confidence = float(probs[pred_idx])
    argmax_confidence = float(probs[argmax_idx])
    draw_risk = _draw_risk(float(probs[1]))
    uncertainty = _uncertainty_label(selected_confidence, abs(float(features_ab["elo_gap"])))
    feature_summary = _feature_summary(features_ab, team_a, team_b)
    if live_overlay["applied"]:
        feature_summary.insert(0, _live_overlay_summary(live_overlay, team_a, team_b))

    return {
        "team_a": team_a,
        "team_b": team_b,
        "prob_team_a_win": round(float(probs[0]), 4),
        "prob_draw": round(float(probs[1]), 4),
        "prob_team_b_win": round(float(probs[2]), 4),
        "predicted_result": LABELS[pred_idx],
        "prediction_label": _prediction_label(LABELS[pred_idx], team_a, team_b),
        "confidence": round(selected_confidence, 4),
        "argmax_result": LABELS[argmax_idx],
        "argmax_label": _prediction_label(LABELS[argmax_idx], team_a, team_b),
        "argmax_confidence": round(argmax_confidence, 4),
        "decision_policy": decision["decision_policy"],
        "decision_policy_version": decision["decision_policy_version"],
        "decision_rule": decision["decision_rule"],
        "decision_elo_segment": decision["decision_elo_segment"],
        "decision_draw_threshold": decision["decision_draw_threshold"],
        "p2f_promoted_to_production": bool(decision["p2f_promoted_to_production"]),
        "draw_risk": draw_risk,
        "uncertainty_label": uncertainty,
        "model_name": state["model_name"],
        "model_version": resolved_model_version,
        "model_family": "multinomial_softmax",
        "prediction_mode": mode.value,
        "probability_mode": probability_mode,
        "temperature": state["temperature"],
        "is_neutral": bool(neutral),
        "match_importance": match_importance,
        "forecast_date": forecast_ts.date().isoformat(),
        "as_of": forecast_ts.isoformat(),
        "data_cutoff": _max_iso(features_ab.get("data_cutoff_team_a"), features_ab.get("data_cutoff_team_b")),
        "feature_store_cutoff": state.get("feature_store_cutoff"),
        "live_overlay_source_cutoff": overlay_policy.get("live_overlay_source_cutoff"),
        "live_overlay_enabled": bool(overlay_policy["enabled"]),
        "raw_model_probs": _probability_dict(probs_ab),
        "post_symmetry_probs": _probability_dict(pre_overlay_probs),
        "postprocessed_probs": _probability_dict(probs),
        "wc2026_live_overlay": live_overlay,
        "v4_features": {
            key: _round_safe(value)
            for key, value in features_ab.items()
            if not key.startswith("data_")
        },
        "v4_feature_summary": feature_summary,
        "warnings": overlay_policy.get("warnings", []),
        "data_quality": {
            "team_a": features_ab.get("data_quality_team_a", {}),
            "team_b": features_ab.get("data_quality_team_b", {}),
            "strictly_before_as_of": True,
            "fallback_used": bool(
                features_ab.get("data_quality_team_a", {}).get("fallback_used")
                or features_ab.get("data_quality_team_b", {}).get("fallback_used")
            ),
        },
        "v4_methodology_note": _methodology_note(resolved_model_version),
        "v4_disclaimer": (
            "Las probabilidades son estimaciones prepartido y no garantizan resultados. "
            "En partidos parejos, el modelo debe interpretarse con mayor incertidumbre."
        ),
    }


def _predict_ordered(
    state: dict[str, Any],
    team_a: str,
    team_b: str,
    *,
    forecast_ts: pd.Timestamp,
    neutral: bool,
    match_importance: str,
) -> tuple[np.ndarray, dict[str, Any]]:
    a = get_team_state_asof(state, team_a, forecast_ts)
    b = get_team_state_asof(state, team_b, forecast_ts)

    home_advantage = 0.0 if neutral else 50.0

    raw = np.array(
        [
            ((a["elo"] + home_advantage) - b["elo"]) / 400.0,
            (a["last_10_points"] - b["last_10_points"]) / 30.0,
            (a["goal_diff_last_10"] - b["goal_diff_last_10"]) / 30.0,
            (a["average_opponent_elo_last_10"] - b["average_opponent_elo_last_10"]) / 400.0,
            (
                math.log1p(max(a["days_since_last_match"], 0))
                - math.log1p(max(b["days_since_last_match"], 0))
            )
            / 4.0,
            1.0 if neutral else 0.0,
            1.0 if match_importance == "friendly" else 0.0,
            1.0 if match_importance == "qualifier" else 0.0,
            1.0 if match_importance == "major_tournament" else 0.0,
        ],
        dtype=float,
    )

    x = (raw - state["means"]) / state["stds"]
    x = np.concatenate([[1.0], x])
    probs = _softmax((x @ state["weights_matrix"]) / max(float(state["temperature"]), 1e-6))

    features = {
        "elo_team_a": a["elo"],
        "elo_team_b": b["elo"],
        "elo_gap": a["elo"] - b["elo"],
        "last_10_points_team_a": a["last_10_points"],
        "last_10_points_team_b": b["last_10_points"],
        "goal_diff_last_10_team_a": a["goal_diff_last_10"],
        "goal_diff_last_10_team_b": b["goal_diff_last_10"],
        "average_opponent_elo_last_10_team_a": a["average_opponent_elo_last_10"],
        "average_opponent_elo_last_10_team_b": b["average_opponent_elo_last_10"],
        "days_since_last_match_team_a": a["days_since_last_match"],
        "days_since_last_match_team_b": b["days_since_last_match"],
        "matches_available_team_a": a["matches_available"],
        "matches_available_team_b": b["matches_available"],
        "data_cutoff_team_a": a.get("data_cutoff"),
        "data_cutoff_team_b": b.get("data_cutoff"),
        "data_quality_team_a": a.get("data_quality", {}),
        "data_quality_team_b": b.get("data_quality", {}),
    }

    return probs, features


@lru_cache(maxsize=1)
def _load_v4_lite_state() -> dict[str, Any] | None:
    lite = load_lite_model_payload()
    if not lite:
        return None
    manifest = load_runtime_manifest_if_available()
    manifest_version = manifest.get("content_version")
    lite_version = lite.get("runtime_artifact_content_version")
    if manifest_version and lite_version and manifest_version != lite_version:
        return None
    lite_teams: dict[str, dict[str, Any]] = {}
    for team_key, info in lite.get("teams", {}).items():
        last_date = pd.Timestamp(info["last_date"]) if info.get("last_date") else None
        lite_teams[team_key] = {
            "elo": float(info.get("elo", 1500.0)),
            "last_date": last_date,
            "last_10_points": float(info.get("pts10", 0.0)),
            "goal_diff_last_10": float(info.get("gd10", 0.0)),
            "average_opponent_elo_last_10": float(info.get("opp_elo10", 1500.0)),
            "matches_available": int(info.get("matches", 0)),
        }
    return {
        "lite_teams": lite_teams,
        "means": np.asarray(lite["means"], dtype=float),
        "stds": np.asarray(lite["stds"], dtype=float),
        "weights_matrix": np.asarray(lite["weights_matrix"], dtype=float),
        "temperature": float(lite.get("temperature") or 1.0),
        "model_name": str(lite.get("model_name") or V4_MODEL_NAME),
        "feature_store_cutoff": lite.get("feature_store_cutoff"),
        "live_feature_cutoff": lite.get("live_feature_cutoff"),
        "live_feature_count": int(lite.get("live_feature_count") or 0),
        "runtime_artifact_content_version": lite_version,
    }


@lru_cache(maxsize=2)
def _load_v4_state(model_version: str = V4_MODEL_VERSION) -> dict[str, Any]:
    model_version = _resolve_v4_model_version(model_version)
    runtime_payload = load_runtime_payload_if_available()
    if runtime_payload and model_version in runtime_payload.get("models", {}):
        return _load_v4_state_from_runtime(runtime_payload, model_version)
    return _load_v4_state_from_csv(model_version)


def _load_v4_state_from_csv(model_version: str) -> dict[str, Any]:
    weights_path = WEIGHTS_PATH_BY_VERSION[model_version]
    metadata_path = METADATA_PATH_BY_VERSION[model_version]

    _require_file(MATCHES_PATH)
    _require_file(ELO_PATH)
    _require_file(weights_path)

    matches = pd.read_csv(MATCHES_PATH, low_memory=False)
    elo = pd.read_csv(ELO_PATH, low_memory=False)
    weights = pd.read_csv(weights_path)
    metadata = _read_json(metadata_path)

    matches["match_date"] = pd.to_datetime(matches["match_date"], errors="coerce")
    elo["match_date"] = pd.to_datetime(elo["match_date"], errors="coerce")

    history: dict[str, list[dict[str, Any]]] = defaultdict(list)
    history_dates: dict[str, list[pd.Timestamp]] = defaultdict(list)
    latest_date: dict[str, pd.Timestamp] = {}
    latest_elo: dict[str, float] = defaultdict(lambda: 1500.0)

    elo_lookup: dict[tuple[str, str, str], dict[str, Any]] = {}
    for row in elo.to_dict("records"):
        key = (
            pd.to_datetime(row["match_date"]).strftime("%Y-%m-%d"),
            str(row["home_team"]),
            str(row["away_team"]),
        )
        elo_lookup[key] = row

    ordered = matches.dropna(subset=["match_date"]).sort_values(
        ["match_date", "home_team", "away_team"]
    )

    for row in ordered.to_dict("records"):
        date = pd.to_datetime(row["match_date"])
        date_key = date.strftime("%Y-%m-%d")
        home = str(row["home_team"])
        away = str(row["away_team"])
        home_key = _norm(home)
        away_key = _norm(away)

        elo_row = elo_lookup.get((date_key, home, away), {})
        home_pre = float(elo_row.get("elo_pre_home", latest_elo[home_key]))
        away_pre = float(elo_row.get("elo_pre_away", latest_elo[away_key]))
        home_post = float(elo_row.get("elo_post_home", home_pre))
        away_post = float(elo_row.get("elo_post_away", away_pre))

        home_score = int(row["home_score"])
        away_score = int(row["away_score"])
        importance = str(row.get("match_importance", "other"))
        source = str(row.get("source", ""))

        history[home_key].append(
            {
                "date": date,
                "points": _points_for(home_score, away_score),
                "goals_for": home_score,
                "goals_against": away_score,
                "opponent": away,
                "opponent_elo": away_pre,
                "importance": importance,
                "elo_post": home_post,
                "source": source,
            }
        )
        history[away_key].append(
            {
                "date": date,
                "points": _points_for(away_score, home_score),
                "goals_for": away_score,
                "goals_against": home_score,
                "opponent": home,
                "opponent_elo": home_pre,
                "importance": importance,
                "elo_post": away_post,
                "source": source,
            }
        )

        latest_date[home_key] = date
        latest_date[away_key] = date
        latest_elo[home_key] = home_post
        latest_elo[away_key] = away_post

    for key, events in history.items():
        history_dates[key] = [event["date"] for event in events]

    feature_store_cutoff = ordered["match_date"].max()
    live_rows = ordered[
        ordered.get("source", pd.Series("", index=ordered.index))
        .astype(str)
        .str.contains("wc2026_open_results", case=False, na=False)
    ]
    live_feature_cutoff = live_rows["match_date"].max() if not live_rows.empty else pd.NaT

    weight_table = weights.set_index("feature")
    means = np.array([float(weight_table.loc[f, "train_mean"]) for f in FEATURE_ORDER])
    stds = np.array(
        [
            float(weight_table.loc[f, "train_std"])
            if float(weight_table.loc[f, "train_std"]) != 0
            else 1.0
            for f in FEATURE_ORDER
        ]
    )

    weights_matrix = np.vstack(
        [
            [float(weight_table.loc["intercept", label]) for label in LABELS],
            *[
                [float(weight_table.loc[f, label]) for label in LABELS]
                for f in FEATURE_ORDER
            ],
        ]
    )

    return {
        "history": history,
        "history_dates": history_dates,
        "latest_date": latest_date,
        "latest_elo": latest_elo,
        "means": means,
        "stds": stds,
        "weights_matrix": weights_matrix,
        "temperature": float(metadata.get("best_temperature") or 1.0),
        "model_name": V4_MODEL_NAME if model_version == V4_MODEL_VERSION else V4_LEGACY_MODEL_NAME,
        "feature_store_cutoff": _timestamp_iso(feature_store_cutoff),
        "live_feature_cutoff": _timestamp_iso(live_feature_cutoff),
        "live_feature_count": int(len(live_rows)),
    }


def _load_v4_state_from_runtime(payload: dict[str, Any], model_version: str) -> dict[str, Any]:
    model_payload = payload["models"][model_version]
    weights = pd.DataFrame(model_payload["weights"])
    metadata = model_payload.get("metadata") or {}
    history: dict[str, list[dict[str, Any]]] = defaultdict(list)
    history_dates: dict[str, list[pd.Timestamp]] = defaultdict(list)
    latest_date: dict[str, pd.Timestamp] = {}
    latest_elo: dict[str, float] = defaultdict(lambda: 1500.0)

    for team_key, team_payload in payload.get("teams", {}).items():
        events = []
        for event in team_payload.get("events", []):
            parsed = dict(event)
            parsed["date"] = pd.Timestamp(parsed["date"])
            events.append(parsed)
        events.sort(key=lambda item: item["date"])
        history[team_key] = events
        history_dates[team_key] = [event["date"] for event in events]
        if events:
            latest_date[team_key] = events[-1]["date"]
            latest_elo[team_key] = float(events[-1].get("elo_post", 1500.0))

    weight_table = weights.set_index("feature")
    means = np.array([float(weight_table.loc[f, "train_mean"]) for f in FEATURE_ORDER])
    stds = np.array(
        [
            float(weight_table.loc[f, "train_std"])
            if float(weight_table.loc[f, "train_std"]) != 0
            else 1.0
            for f in FEATURE_ORDER
        ]
    )
    weights_matrix = np.vstack(
        [
            [float(weight_table.loc["intercept", label]) for label in LABELS],
            *[
                [float(weight_table.loc[f, label]) for label in LABELS]
                for f in FEATURE_ORDER
            ],
        ]
    )

    return {
        "history": history,
        "history_dates": history_dates,
        "latest_date": latest_date,
        "latest_elo": latest_elo,
        "means": means,
        "stds": stds,
        "weights_matrix": weights_matrix,
        "temperature": float(metadata.get("best_temperature") or 1.0),
        "model_name": str(model_payload.get("model_name") or (V4_MODEL_NAME if model_version == V4_MODEL_VERSION else V4_LEGACY_MODEL_NAME)),
        "feature_store_cutoff": payload.get("feature_store_cutoff"),
        "live_feature_cutoff": payload.get("live_feature_cutoff"),
        "live_feature_count": int(payload.get("live_feature_count") or 0),
        "runtime_artifact_content_version": payload.get("content_version"),
    }


def get_team_state_asof(
    state: dict[str, Any],
    team: str,
    as_of: str | pd.Timestamp,
) -> dict[str, Any]:
    """Return team state using only events strictly older than ``as_of``."""
    team_key = _norm(team)
    cutoff = pd.Timestamp(as_of)
    if cutoff.tzinfo is not None:
        cutoff = cutoff.tz_convert("UTC").tz_localize(None)

    if "lite_teams" in state:
        lite_entry = state["lite_teams"].get(team_key)
        latest_date = lite_entry.get("last_date") if lite_entry else None
        if lite_entry is not None and (latest_date is None or latest_date < cutoff):
            matches_avail = int(lite_entry["matches_available"])
            recent_window = min(10, matches_avail)
            fallback_used = matches_avail == 0
            return {
                "elo": float(lite_entry["elo"]),
                "last_10_points": float(lite_entry["last_10_points"]),
                "goals_for_last_10": 0.0,
                "goals_against_last_10": 0.0,
                "attack_form_last_10": 0.0,
                "defense_form_last_10": 0.0,
                "goal_diff_last_10": float(lite_entry["goal_diff_last_10"]),
                "average_opponent_elo_last_10": float(lite_entry["average_opponent_elo_last_10"]),
                "days_since_last_match": max(0, int((cutoff - latest_date).days)) if latest_date is not None else 30,
                "matches_available": matches_avail,
                "data_cutoff": _timestamp_iso(latest_date),
                "data_quality": {
                    "team": team,
                    "matches_available_before_as_of": matches_avail,
                    "recent_window_matches": recent_window,
                    "coverage": "full" if matches_avail >= 10 else "limited" if matches_avail else "fallback",
                    "fallback_used": fallback_used,
                    "fallback": "neutral_elo_1500_zero_form_rest_30" if fallback_used else None,
                },
            }
        return {
            "elo": 1500.0,
            "last_10_points": 0.0,
            "goals_for_last_10": 0.0,
            "goals_against_last_10": 0.0,
            "attack_form_last_10": 0.0,
            "defense_form_last_10": 0.0,
            "goal_diff_last_10": 0.0,
            "average_opponent_elo_last_10": 1500.0,
            "days_since_last_match": 30,
            "matches_available": 0,
            "data_cutoff": None,
            "data_quality": {
                "team": team,
                "matches_available_before_as_of": 0,
                "recent_window_matches": 0,
                "coverage": "fallback",
                "fallback_used": True,
                "fallback": "neutral_elo_1500_zero_form_rest_30",
            },
        }

    history = state["history"].get(team_key, [])
    dates = state.get("history_dates", {}).get(team_key, [])
    end = bisect_left(dates, cutoff)
    available = history[:end]
    last_10 = available[-10:]
    latest = available[-1] if available else None
    latest_date = latest["date"] if latest else None
    fallback_used = not available

    return {
        "elo": float(latest.get("elo_post", 1500.0)) if latest else 1500.0,
        "last_10_points": sum(float(row["points"]) for row in last_10),
        "goals_for_last_10": sum(float(row["goals_for"]) for row in last_10),
        "goals_against_last_10": sum(float(row["goals_against"]) for row in last_10),
        "attack_form_last_10": _average(
            [float(row["goals_for"]) for row in last_10],
            default=0.0,
        ),
        "defense_form_last_10": _average(
            [float(row["goals_against"]) for row in last_10],
            default=0.0,
        ),
        "goal_diff_last_10": sum(
            float(row["goals_for"]) - float(row["goals_against"]) for row in last_10
        ),
        "average_opponent_elo_last_10": _average(
            [float(row["opponent_elo"]) for row in last_10],
            default=1500.0,
        ),
        "days_since_last_match": max(0, int((cutoff - latest_date).days)) if latest_date is not None else 30,
        "matches_available": len(available),
        "data_cutoff": _timestamp_iso(latest_date),
        "data_quality": {
            "team": team,
            "matches_available_before_as_of": len(available),
            "recent_window_matches": len(last_10),
            "coverage": "full" if len(available) >= 10 else "limited" if available else "fallback",
            "fallback_used": fallback_used,
            "fallback": "neutral_elo_1500_zero_form_rest_30" if fallback_used else None,
        },
    }


def _apply_wc2026_live_overlay(
    probs: np.ndarray,
    team_a: str,
    team_b: str,
    *,
    enabled: bool,
    policy: dict[str, Any],
) -> tuple[np.ndarray, dict[str, Any]]:
    if not enabled:
        return probs, {
            "applied": False,
            "reason": policy.get("reason", "disabled_by_policy"),
            "guardrail": policy,
        }
    overlay = _wc2026_live_overlay(team_a, team_b)
    overlay["guardrail"] = policy
    if not overlay["applied"]:
        return probs, overlay
    logits = np.log(np.clip(probs, 1e-9, 1.0))
    signal = float(overlay["logit_signal"])
    logits[0] += signal
    logits[2] -= signal
    adjusted = _softmax(logits)
    overlay["pre_overlay_prob_team_a_win"] = round(float(probs[0]), 4)
    overlay["pre_overlay_prob_draw"] = round(float(probs[1]), 4)
    overlay["pre_overlay_prob_team_b_win"] = round(float(probs[2]), 4)
    return adjusted, overlay


def _live_overlay_policy(
    state: dict[str, Any],
    mode: PredictionMode,
    *,
    requested: bool | None,
) -> dict[str, Any]:
    calibration_state = _read_json(LIVE_CALIBRATION_STATE_PATH)
    source_cutoff = calibration_state.get("last_result_date")
    source_rows = int(calibration_state.get("result_rows") or 0)
    feature_cutoff = state.get("live_feature_cutoff")
    feature_rows = int(state.get("live_feature_count") or 0)
    warnings: list[dict[str, Any]] = []
    default_enabled = mode in {PredictionMode.PRE_MATCH, PredictionMode.REMAINING_CONDITIONAL}
    wants_overlay = default_enabled if requested is None else bool(requested)

    if mode in {PredictionMode.PRE_TOURNAMENT_FROZEN, PredictionMode.HISTORICAL_REPLAY_ASOF}:
        return {
            "enabled": False,
            "requested": wants_overlay,
            "reason": "disabled_for_frozen_or_historical_mode",
            "feature_store_cutoff": feature_cutoff,
            "live_overlay_source_cutoff": source_cutoff,
            "warnings": warnings,
        }
    if not wants_overlay:
        return {
            "enabled": False,
            "requested": False,
            "reason": "disabled_by_request",
            "feature_store_cutoff": feature_cutoff,
            "live_overlay_source_cutoff": source_cutoff,
            "warnings": warnings,
        }

    duplicate = source_rows > 0 and feature_rows >= source_rows
    if source_cutoff and feature_cutoff:
        duplicate = duplicate or pd.Timestamp(feature_cutoff) >= pd.Timestamp(source_cutoff)
    if duplicate:
        warnings.append(
            {
                "code": "live_overlay_duplicate_guard",
                "severity": "high",
                "message": "Live overlay disabled because its calibrated results are already present in Elo/form.",
            }
        )
        return {
            "enabled": False,
            "requested": True,
            "reason": "live_results_already_in_feature_store",
            "feature_store_cutoff": feature_cutoff,
            "feature_store_live_rows": feature_rows,
            "live_overlay_source_cutoff": source_cutoff,
            "live_overlay_source_rows": source_rows,
            "warnings": warnings,
        }
    if not source_cutoff or source_rows == 0:
        warnings.append(
            {
                "code": "live_overlay_missing_cutoff",
                "severity": "medium",
                "message": "Live overlay disabled because its source cutoff cannot be verified.",
            }
        )
        return {
            "enabled": False,
            "requested": True,
            "reason": "unverified_live_overlay_cutoff",
            "feature_store_cutoff": feature_cutoff,
            "live_overlay_source_cutoff": source_cutoff,
            "warnings": warnings,
        }
    return {
        "enabled": True,
        "requested": True,
        "reason": "verified_incremental_live_source",
        "feature_store_cutoff": feature_cutoff,
        "live_overlay_source_cutoff": source_cutoff,
        "warnings": warnings,
    }


def _wc2026_live_overlay(team_a: str, team_b: str) -> dict[str, Any]:
    ratings = _load_wc2026_live_rating_state()
    a = ratings.get(_norm_live(team_a), {})
    b = ratings.get(_norm_live(team_b), {})
    matches_a = int(float(a.get("wc2026_live_matches", 0) or 0))
    matches_b = int(float(b.get("wc2026_live_matches", 0) or 0))
    if matches_a == 0 and matches_b == 0:
        return {"applied": False, "reason": "no_wc2026_live_matches"}
    rating_a = _safe_float(a.get("model_score_v31"))
    rating_b = _safe_float(b.get("model_score_v31"))
    if rating_a is None or rating_b is None:
        return {"applied": False, "reason": "missing_live_rating"}
    points_a = _safe_float(a.get("wc2026_live_points"), 0.0) or 0.0
    points_b = _safe_float(b.get("wc2026_live_points"), 0.0) or 0.0
    gd_a = _safe_float(a.get("wc2026_live_goal_difference"), 0.0) or 0.0
    gd_b = _safe_float(b.get("wc2026_live_goal_difference"), 0.0) or 0.0
    rating_diff = rating_a - rating_b
    points_diff = points_a - points_b
    gd_diff = gd_a - gd_b
    signal = (rating_diff * 0.16) + (points_diff * 0.06) + (gd_diff * 0.04)
    signal = max(-0.75, min(0.75, signal))
    return {
        "applied": True,
        "rating_team_a": round(rating_a, 4),
        "rating_team_b": round(rating_b, 4),
        "rating_diff": round(rating_diff, 4),
        "points_team_a": points_a,
        "points_team_b": points_b,
        "points_diff": round(points_diff, 4),
        "goal_difference_team_a": gd_a,
        "goal_difference_team_b": gd_b,
        "goal_difference_diff": round(gd_diff, 4),
        "matches_team_a": matches_a,
        "matches_team_b": matches_b,
        "logit_signal": round(signal, 6),
    }


@lru_cache(maxsize=1)
def _load_wc2026_live_rating_state() -> dict[str, dict[str, Any]]:
    if not LIVE_RATINGS_PATH.exists():
        return {}
    ratings = pd.read_csv(LIVE_RATINGS_PATH, low_memory=False)
    lookup: dict[str, dict[str, Any]] = {}
    for row in ratings.to_dict("records"):
        for column in ("model_team_name", "team_name", "fifa_team_name"):
            key = _norm_live(row.get(column))
            if key and key not in lookup:
                lookup[key] = row
    return lookup


def _live_overlay_summary(overlay: dict[str, Any], team_a: str, team_b: str) -> str:
    return (
        "Ajuste WC2026 live: "
        f"{team_a} {int(overlay['points_team_a'])} pts / DG {int(overlay['goal_difference_team_a'])}; "
        f"{team_b} {int(overlay['points_team_b'])} pts / DG {int(overlay['goal_difference_team_b'])}."
    )


def _feature_summary(features: dict[str, Any], team_a: str, team_b: str) -> list[str]:
    bullets: list[str] = []

    elo_gap = float(features["elo_gap"])
    if abs(elo_gap) >= 75:
        leader = team_a if elo_gap > 0 else team_b
        bullets.append(f"{leader} tiene ventaja en Elo dinamico reciente.")

    gd_gap = float(features["goal_diff_last_10_team_a"]) - float(features["goal_diff_last_10_team_b"])
    if abs(gd_gap) >= 4:
        leader = team_a if gd_gap > 0 else team_b
        bullets.append(f"{leader} llega con mejor diferencia de goles en sus ultimos 10 partidos.")

    opp_gap = float(features["average_opponent_elo_last_10_team_a"]) - float(
        features["average_opponent_elo_last_10_team_b"]
    )
    if abs(opp_gap) >= 75:
        leader = team_a if opp_gap > 0 else team_b
        bullets.append(f"{leader} ha enfrentado rivales recientes de mayor fuerza promedio.")

    if abs(elo_gap) < 100:
        bullets.append("El cruce se clasifica como partido parejo; la incertidumbre es alta.")

    if not bullets:
        bullets.append("El modelo combina Elo dinamico, forma reciente y fuerza de rivales.")

    return bullets


def _prediction_label(predicted_result: str, team_a: str, team_b: str) -> str:
    if predicted_result == "home_win":
        return team_a
    if predicted_result == "away_win":
        return team_b
    return "Empate"


def _decision_from_probs(probs: np.ndarray, elo_gap: float, model_version: str) -> dict[str, Any]:
    """Apply the production decision layer without mutating probabilities."""
    values = np.asarray(probs, dtype=float)
    if values.shape != (3,):
        raise ValueError("v4 decision layer expects exactly three 1X2 probabilities.")

    argmax_idx = int(np.argmax(values))
    if model_version != V4_MODEL_VERSION:
        return {
            "pred_idx": argmax_idx,
            "argmax_idx": argmax_idx,
            "decision_policy": "argmax",
            "decision_policy_version": None,
            "decision_rule": "argmax",
            "decision_elo_segment": None,
            "decision_draw_threshold": None,
            "p2f_promoted_to_production": False,
        }

    abs_elo_gap = abs(float(elo_gap))
    if abs_elo_gap < P2F_CLOSE_ELO_CUTOFF:
        segment = "close"
        draw_threshold = P2F_CLOSE_DRAW_THRESHOLD
    elif abs_elo_gap < P2F_MEDIUM_ELO_CUTOFF:
        segment = "medium"
        draw_threshold = P2F_MEDIUM_DRAW_THRESHOLD
    else:
        segment = "lopsided"
        draw_threshold = None

    if draw_threshold is None:
        pred_idx = argmax_idx
        rule = "argmax_lopsided"
    elif float(values[1]) >= draw_threshold:
        pred_idx = 1
        rule = "draw_threshold_met"
    else:
        pred_idx = 0 if float(values[0]) >= float(values[2]) else 2
        rule = "home_away_argmax_after_draw_gate"

    return {
        "pred_idx": pred_idx,
        "argmax_idx": argmax_idx,
        "decision_policy": P2F_DECISION_POLICY,
        "decision_policy_version": P2F_DECISION_POLICY_VERSION,
        "decision_rule": rule,
        "decision_elo_segment": segment,
        "decision_draw_threshold": draw_threshold,
        "p2f_promoted_to_production": True,
    }


def _methodology_note(model_version: str) -> str:
    if model_version == V4_MODEL_VERSION:
        return (
            "Modelo Draft Analytica v4.1 entrenado sobre partidos internacionales historicos "
            "con Elo dinamico, forma reciente, fuerza de rivales, descanso y tipo de partido. "
            "V4.1 usa perdida ponderada para reducir sesgo home/draw y temperatura de validacion "
            "para mantener calibracion. Para partidos neutrales usa simetrizacion para evitar "
            "sesgo por orden de equipos. La clase servida usa la politica P2F de threshold de "
            "empate condicional por brecha Elo; las probabilidades no se modifican."
        )
    return (
        "Modelo Draft Analytica v4 entrenado sobre partidos internacionales historicos con Elo "
        "dinamico, forma reciente, fuerza de rivales, descanso y tipo de partido. Para partidos "
        "neutrales usa simetrizacion para evitar sesgo por orden de equipos."
    )


def _draw_risk(prob_draw: float) -> str:
    if prob_draw >= 0.30:
        return "muy_relevante"
    if prob_draw >= 0.25:
        return "relevante"
    if prob_draw >= 0.20:
        return "posible"
    return "bajo"


def _uncertainty_label(confidence: float, abs_elo_gap: float) -> str:
    if abs_elo_gap <= 100 or confidence < 0.50:
        return "alta"
    if confidence < 0.65:
        return "media"
    return "baja"


def _softmax(values: np.ndarray) -> np.ndarray:
    values = values - np.max(values)
    exp_values = np.exp(values)
    return exp_values / exp_values.sum()


def _points_for(goals_for: int, goals_against: int) -> int:
    if goals_for > goals_against:
        return 3
    if goals_for == goals_against:
        return 1
    return 0


def _average(values: list[float], default: float = 1500.0) -> float:
    clean = [float(v) for v in values if pd.notna(v)]
    return sum(clean) / len(clean) if clean else default


def _norm(value: str) -> str:
    return str(value).strip().lower()


def _norm_live(value: Any) -> str:
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return ""
    text = str(value).strip().casefold()
    text = unicodedata.normalize("NFKD", text)
    text = "".join(char for char in text if not unicodedata.combining(char))
    text = "".join(char if char.isalnum() else " " for char in text)
    return " ".join(text.split())


def _safe_float(value: Any, default: float | None = None) -> float | None:
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        return default
    if math.isnan(parsed):
        return default
    return parsed


def _round_safe(value: Any) -> float | int | None:
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        return None
    if parsed.is_integer():
        return int(parsed)
    return round(parsed, 4)


def _probability_dict(values: np.ndarray) -> dict[str, float]:
    return {
        "home_win": round(float(values[0]), 6),
        "draw": round(float(values[1]), 6),
        "away_win": round(float(values[2]), 6),
    }


def _timestamp_iso(value: Any) -> str | None:
    if value is None or pd.isna(value):
        return None
    return pd.Timestamp(value).isoformat()


def _max_iso(*values: Any) -> str | None:
    timestamps = [pd.Timestamp(value) for value in values if value is not None and not pd.isna(value)]
    return max(timestamps).isoformat() if timestamps else None


def _require_file(path: Path) -> None:
    if not path.exists():
        raise FileNotFoundError(f"Required v4 file not found: {path}")


def _read_json(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def _resolve_v4_model_version(model_version: str | None) -> str:
    version = model_version or V4_MODEL_VERSION
    if version not in SUPPORTED_V4_MODEL_VERSIONS:
        raise ValueError(
            f"Unsupported v4 model_version: {version}. "
            f"Supported v4 versions: {', '.join(sorted(SUPPORTED_V4_MODEL_VERSIONS))}."
        )
    return version
