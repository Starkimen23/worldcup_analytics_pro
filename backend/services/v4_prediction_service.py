"""V4 softmax match prediction service.

This service powers the v4_trained_softmax_elo_form candidate model.
It does not generate score matrices. For scorelines/heatmaps, the app can
reuse the Poisson v3.1 payload as a fallback while v4 supplies 1X2 probabilities.
"""

from __future__ import annotations

import math
import json
from collections import defaultdict
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path
from typing import Any
import unicodedata

import numpy as np
import pandas as pd


V4_LEGACY_MODEL_VERSION = "v4_trained_softmax_elo_form"
V4_MODEL_VERSION = "v4_1_weighted_softmax_elo_form"
V4_MODEL_NAME = "WeightedSoftmaxEloFormModel"
V4_LEGACY_MODEL_NAME = "SoftmaxEloFormModel"
SUPPORTED_V4_MODEL_VERSIONS = {V4_MODEL_VERSION, V4_LEGACY_MODEL_VERSION}
LABELS = ["home_win", "draw", "away_win"]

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
) -> dict[str, Any]:
    """Return v4 1X2 probabilities for one match.

    For neutral matches, probabilities are symmetrized by averaging:
    A vs B and reversed B vs A mapped back to A/B perspective.
    This removes residual order/home-team bias.
    """

    resolved_model_version = _resolve_v4_model_version(model_version)
    state = _load_v4_state(resolved_model_version)
    forecast_ts = _resolve_forecast_ts(forecast_date, state)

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

    probs, live_overlay = _apply_wc2026_live_overlay(probs, team_a, team_b)
    if live_overlay["applied"]:
        probability_mode = f"{probability_mode}_wc2026_live_overlay"

    pred_idx = int(np.argmax(probs))
    draw_risk = _draw_risk(float(probs[1]))
    uncertainty = _uncertainty_label(float(probs.max()), abs(float(features_ab["elo_gap"])))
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
        "confidence": round(float(probs.max()), 4),
        "draw_risk": draw_risk,
        "uncertainty_label": uncertainty,
        "model_name": state["model_name"],
        "model_version": resolved_model_version,
        "model_family": "multinomial_softmax",
        "probability_mode": probability_mode,
        "temperature": state["temperature"],
        "is_neutral": bool(neutral),
        "match_importance": match_importance,
        "forecast_date": forecast_ts.date().isoformat(),
        "wc2026_live_overlay": live_overlay,
        "v4_features": {
            key: _round_safe(value)
            for key, value in features_ab.items()
        },
        "v4_feature_summary": feature_summary,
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
) -> tuple[np.ndarray, dict[str, float]]:
    a = _team_state(state, team_a, forecast_ts)
    b = _team_state(state, team_b, forecast_ts)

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
    }

    return probs, features


@lru_cache(maxsize=2)
def _load_v4_state(model_version: str = V4_MODEL_VERSION) -> dict[str, Any]:
    model_version = _resolve_v4_model_version(model_version)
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

        history[home_key].append(
            {
                "date": date,
                "points": _points_for(home_score, away_score),
                "goals_for": home_score,
                "goals_against": away_score,
                "opponent": away,
                "opponent_elo": away_pre,
                "importance": importance,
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
            }
        )

        latest_date[home_key] = date
        latest_date[away_key] = date
        latest_elo[home_key] = home_post
        latest_elo[away_key] = away_post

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
        "latest_date": latest_date,
        "latest_elo": latest_elo,
        "means": means,
        "stds": stds,
        "weights_matrix": weights_matrix,
        "temperature": float(metadata.get("best_temperature") or 1.0),
        "model_name": V4_MODEL_NAME if model_version == V4_MODEL_VERSION else V4_LEGACY_MODEL_NAME,
    }


def _team_state(state: dict[str, Any], team: str, forecast_ts: pd.Timestamp) -> dict[str, float]:
    team_key = _norm(team)
    history = state["history"].get(team_key, [])
    if not history:
        raise ValueError(f"No v4 history available for team: {team}")

    last_10 = history[-10:]
    latest_date = state["latest_date"][team_key]

    return {
        "elo": float(state["latest_elo"][team_key]),
        "last_10_points": sum(float(row["points"]) for row in last_10),
        "goal_diff_last_10": sum(
            float(row["goals_for"]) - float(row["goals_against"]) for row in last_10
        ),
        "average_opponent_elo_last_10": _average(
            [float(row["opponent_elo"]) for row in last_10],
            default=1500.0,
        ),
        "days_since_last_match": max(0, int((forecast_ts - latest_date).days)),
        "matches_available": len(history),
    }


def _resolve_forecast_ts(forecast_date: str | None, state: dict[str, Any]) -> pd.Timestamp:
    if forecast_date:
        return pd.Timestamp(forecast_date)
    current = pd.Timestamp(datetime.now(timezone.utc).date())
    latest_dates = [date for date in state["latest_date"].values() if pd.notna(date)]
    latest_data_date = max(latest_dates) if latest_dates else current
    return max(current, latest_data_date)


def _apply_wc2026_live_overlay(
    probs: np.ndarray,
    team_a: str,
    team_b: str,
) -> tuple[np.ndarray, dict[str, Any]]:
    overlay = _wc2026_live_overlay(team_a, team_b)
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


def _feature_summary(features: dict[str, float], team_a: str, team_b: str) -> list[str]:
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


def _methodology_note(model_version: str) -> str:
    if model_version == V4_MODEL_VERSION:
        return (
            "Modelo Draft Analytica v4.1 entrenado sobre partidos internacionales historicos "
            "con Elo dinamico, forma reciente, fuerza de rivales, descanso y tipo de partido. "
            "V4.1 usa perdida ponderada para reducir sesgo home/draw y temperatura de validacion "
            "para mantener calibracion. Para partidos neutrales usa simetrizacion para evitar "
            "sesgo por orden de equipos."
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
