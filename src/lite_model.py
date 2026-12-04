"""Ultra-compact WC2026 inference snapshot builder and fast serving engine.

Reduces the ~2.15 MB gzipped (~22 MB raw) historical match payload and multi-MB CSVs
into a single ~50 KB JSON artifact containing:
1. Exact trained v4_1_weighted_softmax_elo_form weights, means, stds, and temperature (T=0.8).
2. P2F Elo-conditional draw threshold policy parameters.
3. Ensemble v3.1 Poisson goal model parameters.
4. Latest per-team precomputed Elo, last-10 form, Poisson attack/defense strengths, and xG.

This keeps cold-start latency under a few milliseconds on FastAPI and enables
zero-latency (<1 ms) local inference in the Next.js/React portfolio frontend.
"""

from __future__ import annotations

import json
import math
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from src.config import DEFAULT_ENCODING
from src.entities import normalize_team_name
from src.models.poisson import PoissonGoalModel
from src.paths import PROCESSED_DATA_DIR, PROJECT_ROOT
from src.runtime_artifacts import RUNTIME_STATE_PATH, read_runtime_payload

LITE_MODEL_SCHEMA = "wc2026_lite_model_v1"
LITE_MODEL_PATH = PROJECT_ROOT / "data" / "runtime" / "v4" / "wc2026_lite_model.json"
FRONTEND_LITE_MODEL_PATH = PROJECT_ROOT / "frontend" / "react_app" / "src" / "data" / "wc2026_lite_model.json"
RATINGS_V31_PATH = PROCESSED_DATA_DIR / "ratings" / "team_model_ratings_v31.csv"
TEAM_XG_PATH = PROCESSED_DATA_DIR / "enrichment" / "team_xg_features.csv"
V4_WEIGHTS_PATH = PROCESSED_DATA_DIR / "v4" / "diagnostics" / "v4_1_weighted_softmax_weights.csv"
V4_METADATA_PATH = PROCESSED_DATA_DIR / "v4" / "diagnostics" / "v4_1_weighted_softmax_metrics.csv.metadata.json"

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
LABELS = ["home_win", "draw", "away_win"]

ENSEMBLE_V31_POISSON_PARAMS = {
    "model_version": "ensemble_v3_1",
    "baseline_goals": 1.28,
    "attack_weight": 0.35,
    "defense_weight": 0.25,
    "rating_weight": 1.05,
    "min_expected_goals": 0.25,
    "max_expected_goals": 3.25,
    "min_rating_adjustment": 0.62,
    "max_rating_adjustment": 1.38,
}


def _norm_key(value: Any) -> str:
    return str(value or "").strip().lower()


def _round_num(value: Any, digits: int = 6) -> float:
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        return 0.0
    if not math.isfinite(parsed):
        return 0.0
    return round(parsed, digits)


def build_wc2026_lite_payload(
    *,
    runtime_state_path: Path = RUNTIME_STATE_PATH,
    ratings_path: Path = RATINGS_V31_PATH,
    team_xg_path: Path = TEAM_XG_PATH,
    weights_path: Path = V4_WEIGHTS_PATH,
    metadata_path: Path = V4_METADATA_PATH,
) -> dict[str, Any]:
    """Compile the compact ~50 KB inference snapshot from runtime/model artifacts."""
    runtime_payload = read_runtime_payload(runtime_state_path)
    model_payload = runtime_payload.get("models", {}).get("v4_1_weighted_softmax_elo_form")
    if model_payload:
        weights_df = pd.DataFrame(model_payload["weights"])
        metadata = model_payload.get("metadata") or {}
    else:
        weights_df = pd.read_csv(weights_path, encoding=DEFAULT_ENCODING)
        metadata = json.loads(metadata_path.read_text(encoding="utf-8"))

    weight_table = weights_df.set_index("feature")
    means = [_round_num(weight_table.loc[f, "train_mean"], 8) for f in FEATURE_ORDER]
    stds = [
        _round_num(weight_table.loc[f, "train_std"], 8)
        if float(weight_table.loc[f, "train_std"]) != 0.0
        else 1.0
        for f in FEATURE_ORDER
    ]
    weights_matrix = [
        [_round_num(weight_table.loc["intercept", label], 8) for label in LABELS],
        *[[_round_num(weight_table.loc[f, label], 8) for label in LABELS] for f in FEATURE_ORDER],
    ]

    ratings_df = pd.read_csv(ratings_path, encoding=DEFAULT_ENCODING, low_memory=False)
    poisson_model = PoissonGoalModel(
        baseline_goals=ENSEMBLE_V31_POISSON_PARAMS["baseline_goals"],
        attack_weight=ENSEMBLE_V31_POISSON_PARAMS["attack_weight"],
        defense_weight=ENSEMBLE_V31_POISSON_PARAMS["defense_weight"],
        rating_weight=ENSEMBLE_V31_POISSON_PARAMS["rating_weight"],
        min_expected_goals=ENSEMBLE_V31_POISSON_PARAMS["min_expected_goals"],
        max_expected_goals=ENSEMBLE_V31_POISSON_PARAMS["max_expected_goals"],
        min_rating_adjustment=ENSEMBLE_V31_POISSON_PARAMS["min_rating_adjustment"],
        max_rating_adjustment=ENSEMBLE_V31_POISSON_PARAMS["max_rating_adjustment"],
        rating_column="model_score_v31",
        fallback_rating_columns=["model_score_v3", "model_score_v2", "ranking_score", "adjusted_power_rating"],
        model_version="ensemble_v3_1",
    ).fit(ratings_df)

    poisson_by_key: dict[str, dict[str, Any]] = {}
    for row in ratings_df.to_dict("records"):
        raw_name = row.get("model_team_name") or row.get("team_name")
        if not raw_name:
            continue
        canonical = normalize_team_name(str(raw_name))
        try:
            strength = poisson_model.get_team_strength(canonical)
        except Exception:
            continue
        poisson_by_key[_norm_key(canonical)] = {
            "avg_goals_for": _round_num(strength["avg_goals_for"], 4),
            "avg_goals_against": _round_num(strength["avg_goals_against"], 4),
            "rating_value": _round_num(strength["rating_value"], 4),
            "rating_used": str(strength["rating_used"]),
            "fifa_rank": int(row["fifa_rank"]) if pd.notna(row.get("fifa_rank")) else None,
            "confederation": str(row["fifa_confederation"]) if pd.notna(row.get("fifa_confederation")) else None,
        }

    xg_by_key: dict[str, dict[str, float]] = {}
    if team_xg_path.exists():
        xg_df = pd.read_csv(team_xg_path, encoding=DEFAULT_ENCODING, low_memory=False)
        for row in xg_df.to_dict("records"):
            name = row.get("team_name")
            if not name:
                continue
            xg_by_key[_norm_key(normalize_team_name(str(name)))] = {
                "xg_for": _round_num(row.get("xg_for_per_match", 0.0), 3),
                "xg_against": _round_num(row.get("xg_against_per_match", 0.0), 3),
            }

    teams: dict[str, dict[str, Any]] = {}
    for raw_key, team_payload in runtime_payload.get("teams", {}).items():
        events = sorted(team_payload.get("events", []), key=lambda item: item["date"])
        if not events:
            continue
        last_10 = events[-10:]
        latest = events[-1]
        team_name = str(team_payload.get("team_name") or raw_key)
        canonical_key = _norm_key(normalize_team_name(team_name))
        p_info = poisson_by_key.get(raw_key) or poisson_by_key.get(canonical_key) or {}
        xg_info = xg_by_key.get(raw_key) or xg_by_key.get(canonical_key) or {}

        opp_elos = [float(ev["opponent_elo"]) for ev in last_10 if ev.get("opponent_elo") is not None]
        avg_opp_elo = sum(opp_elos) / len(opp_elos) if opp_elos else 1500.0

        teams[raw_key] = {
            "name": team_name,
            "elo": _round_num(latest.get("elo_post", 1500.0), 4),
            "last_date": str(latest["date"]),
            "matches": int(len(events)),
            "pts10": _round_num(sum(float(ev["points"]) for ev in last_10), 2),
            "gd10": _round_num(sum(float(ev["goals_for"]) - float(ev["goals_against"]) for ev in last_10), 2),
            "opp_elo10": _round_num(avg_opp_elo, 4),
            "gf_avg": p_info.get("avg_goals_for", _round_num(sum(float(ev["goals_for"]) for ev in last_10) / len(last_10), 4)),
            "ga_avg": p_info.get("avg_goals_against", _round_num(sum(float(ev["goals_against"]) for ev in last_10) / len(last_10), 4)),
            "rating": p_info.get("rating_value", 50.0),
            "fifa_rank": p_info.get("fifa_rank"),
            "conf": p_info.get("confederation"),
            "xg_for": xg_info.get("xg_for"),
            "xg_against": xg_info.get("xg_against"),
        }

    return {
        "schema_version": LITE_MODEL_SCHEMA,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "feature_store_cutoff": runtime_payload.get("feature_store_cutoff"),
        "live_feature_cutoff": runtime_payload.get("live_feature_cutoff"),
        "live_feature_count": int(runtime_payload.get("live_feature_count") or 0),
        "runtime_artifact_content_version": runtime_payload.get("content_version"),
        "model_version": "v4_1_weighted_softmax_elo_form",
        "model_name": "WeightedSoftmaxEloFormModel",
        "temperature": float(metadata.get("best_temperature") or 0.8),
        "feature_order": FEATURE_ORDER,
        "labels": LABELS,
        "means": means,
        "stds": stds,
        "weights_matrix": weights_matrix,
        "p2f": {
            "policy": "p2f_elo_conditional_draw_threshold",
            "version": "p2f_2026_06_29",
            "close_elo_cutoff": 50.0,
            "medium_elo_cutoff": 150.0,
            "close_draw_threshold": 0.325,
            "medium_draw_threshold": 0.375,
        },
        "poisson": {
            **ENSEMBLE_V31_POISSON_PARAMS,
            "global_avg_goals_for": _round_num(poisson_model.global_avg_goals_for, 6),
        },
        "teams": teams,
    }


def write_wc2026_lite_artifacts(
    *,
    backend_output: Path = LITE_MODEL_PATH,
    frontend_output: Path | None = FRONTEND_LITE_MODEL_PATH,
) -> dict[str, Any]:
    payload = build_wc2026_lite_payload()
    serialized = json.dumps(payload, ensure_ascii=True, separators=(",", ":"), sort_keys=True)
    raw_bytes = serialized.encode("utf-8")

    backend_output.parent.mkdir(parents=True, exist_ok=True)
    backend_output.write_bytes(raw_bytes)

    if frontend_output is not None:
        frontend_output.parent.mkdir(parents=True, exist_ok=True)
        frontend_output.write_bytes(raw_bytes)

    return {
        "schema_version": LITE_MODEL_SCHEMA,
        "teams": len(payload["teams"]),
        "bytes": len(raw_bytes),
        "backend_path": backend_output.as_posix(),
        "frontend_path": frontend_output.as_posix() if frontend_output else None,
    }


@lru_cache(maxsize=1)
def load_lite_model_payload(path: Path = LITE_MODEL_PATH) -> dict[str, Any] | None:
    if not path.exists() or path.stat().st_size == 0:
        return None
    payload = json.loads(path.read_text(encoding="utf-8"))
    if payload.get("schema_version") != LITE_MODEL_SCHEMA:
        return None
    return payload


def predict_match_lite(
    team_a: str,
    team_b: str,
    *,
    neutral: bool = True,
    match_importance: str = "major_tournament",
    payload: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Run sub-millisecond 1X2 Softmax v4.1 + Poisson expected goals inference."""
    data = payload or load_lite_model_payload()
    if data is None:
        raise FileNotFoundError(f"Lite model artifact not found at {LITE_MODEL_PATH}")

    teams = data["teams"]
    key_a = _norm_key(team_a)
    key_b = _norm_key(team_b)
    if key_a not in teams:
        raise ValueError(f"Team not found in lite model: {team_a}")
    if key_b not in teams:
        raise ValueError(f"Team not found in lite model: {team_b}")

    state_a = teams[key_a]
    state_b = teams[key_b]
    now = datetime.now(timezone.utc).date()

    def _days_since(last_date: str) -> int:
        try:
            dt = datetime.strptime(last_date[:10], "%Y-%m-%d").date()
            return max(0, (now - dt).days)
        except Exception:
            return 30

    rest_a = _days_since(state_a["last_date"])
    rest_b = _days_since(state_b["last_date"])

    means = np.asarray(data["means"], dtype=float)
    stds = np.asarray(data["stds"], dtype=float)
    weights = np.asarray(data["weights_matrix"], dtype=float)
    temp = max(float(data.get("temperature") or 1.0), 1e-6)

    def _ordered(home: dict[str, Any], away: dict[str, Any], r_home: int, r_away: int) -> np.ndarray:
        home_adv = 0.0 if neutral else 50.0
        raw = np.array(
            [
                ((home["elo"] + home_adv) - away["elo"]) / 400.0,
                (home["pts10"] - away["pts10"]) / 30.0,
                (home["gd10"] - away["gd10"]) / 30.0,
                (home["opp_elo10"] - away["opp_elo10"]) / 400.0,
                (math.log1p(r_home) - math.log1p(r_away)) / 4.0,
                1.0 if neutral else 0.0,
                1.0 if match_importance == "friendly" else 0.0,
                1.0 if match_importance == "qualifier" else 0.0,
                1.0 if match_importance == "major_tournament" else 0.0,
            ],
            dtype=float,
        )
        x = (raw - means) / stds
        x_aug = np.concatenate([[1.0], x])
        logits = (x_aug @ weights) / temp
        logits = logits - np.max(logits)
        exp_v = np.exp(logits)
        return exp_v / exp_v.sum()

    probs_ab = _ordered(state_a, state_b, rest_a, rest_b)
    if neutral:
        probs_ba = _ordered(state_b, state_a, rest_b, rest_a)
        probs = (probs_ab + np.array([probs_ba[2], probs_ba[1], probs_ba[0]], dtype=float)) / 2.0
        probs = probs / probs.sum()
    else:
        probs = probs_ab

    # Poisson expected goals (ensemble_v3_1)
    p_cfg = data["poisson"]
    global_avg = float(p_cfg["global_avg_goals_for"]) or float(p_cfg["baseline_goals"])
    atk_a = max(float(state_a.get("gf_avg") or global_avg), 0.01) / global_avg
    atk_b = max(float(state_b.get("gf_avg") or global_avg), 0.01) / global_avg
    def_a = max(float(state_a.get("ga_avg") or global_avg), 0.01) / global_avg
    def_b = max(float(state_b.get("ga_avg") or global_avg), 0.01) / global_avg
    rating_diff = float(state_a.get("rating") or 50.0) - float(state_b.get("rating") or 50.0)

    def _rating_adj(diff: float) -> float:
        adj = 1.0 + ((diff / 100.0) * float(p_cfg["rating_weight"]))
        return max(float(p_cfg["min_rating_adjustment"]), min(float(p_cfg["max_rating_adjustment"]), adj))

    def _clamp_xg(val: float) -> float:
        return max(float(p_cfg["min_expected_goals"]), min(float(p_cfg["max_expected_goals"]), val))

    xg_a = _clamp_xg(
        float(p_cfg["baseline_goals"])
        * (atk_a ** float(p_cfg["attack_weight"]))
        * (def_b ** float(p_cfg["defense_weight"]))
        * _rating_adj(rating_diff)
    )
    xg_b = _clamp_xg(
        float(p_cfg["baseline_goals"])
        * (atk_b ** float(p_cfg["attack_weight"]))
        * (def_a ** float(p_cfg["defense_weight"]))
        * _rating_adj(-rating_diff)
    )

    # Top scorelines from Poisson grid (0..6)
    def _pmf(k: int, lam: float) -> float:
        return math.exp(-lam) * (lam**k) / math.factorial(k)

    scorelines = []
    for ga in range(7):
        pa = _pmf(ga, xg_a)
        for gb in range(7):
            scorelines.append(
                {
                    "scoreline": f"{ga}-{gb}",
                    "team_a_goals": ga,
                    "team_b_goals": gb,
                    "probability": round(pa * _pmf(gb, xg_b), 4),
                }
            )
    scorelines.sort(key=lambda row: row["probability"], reverse=True)

    return {
        "team_a": state_a["name"],
        "team_b": state_b["name"],
        "prob_team_a_win": round(float(probs[0]), 4),
        "prob_draw": round(float(probs[1]), 4),
        "prob_team_b_win": round(float(probs[2]), 4),
        "expected_goals_team_a": round(xg_a, 4),
        "expected_goals_team_b": round(xg_b, 4),
        "total_expected_goals": round(xg_a + xg_b, 4),
        "most_likely_score": scorelines[0]["scoreline"] if scorelines else "1-1",
        "top_scorelines": scorelines[:5],
        "elo_team_a": state_a["elo"],
        "elo_team_b": state_b["elo"],
        "model_version": data["model_version"],
        "model_name": data["model_name"],
        "engine": "wc2026_lite_v1",
    }
