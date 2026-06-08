"""v3.2 diagnostic prediction pipeline wrappers.

The production model remains v3.1 unless a calibrated artifact passes gates.
This module standardizes prediction output and adds uncertainty/data freshness
metadata without changing v3.1 weights.
"""

from __future__ import annotations

import math
import random
import time
from functools import lru_cache
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from backend.services.model_service import ENSEMBLE_V31_MODEL_VERSION, get_poisson_model
from src.config import DEFAULT_ENCODING
from src.enrichment_features.team_enrichment_features import load_team_enrichment_features, normalized_team_key
from src.paths import DATA_DIR, PROCESSED_DATA_DIR
from src.simulation.world_cup_2026_fast import simulate_official_world_cup_monte_carlo_fast
from src.wc2026_official_data import apply_team_aliases, load_official_groups, load_team_aliases

SEED = 42
random.seed(SEED)
np.random.seed(SEED)

MODEL_DIR = Path("model")
SIMULATIONS_DIR = Path("simulations")
MONITORING_DIR = Path("monitoring")
V32_CALIBRATED_PATH = MODEL_DIR / "v3_2_calibrated.pkl"
WC2026_SIMULATION_PATH = SIMULATIONS_DIR / "wc2026_monte_carlo_N10000.csv"
LIVE_PERFORMANCE_PATH = MONITORING_DIR / "live_performance.csv"

VALID_VENUE_TYPES = {"neutral", "true_home", "near_home"}
HOST_TEAMS = {"United States", "Mexico", "Canada"}


def predict_match(
    team_a: str,
    team_b: str,
    venue_type: str,
    prediction_date: str | pd.Timestamp,
) -> dict[str, Any]:
    """Return standardized v3.2-compatible prediction output."""
    if venue_type not in VALID_VENUE_TYPES:
        raise ValueError(f"venue_type must be one of {sorted(VALID_VENUE_TYPES)}")

    try:
        raw = get_poisson_model(ENSEMBLE_V31_MODEL_VERSION).predict(team_a, team_b)
        home = float(raw["prob_team_a_win"])
        draw = float(raw["prob_draw"])
        away = float(raw["prob_team_b_win"])
        model_version = "v3.1"
    except ValueError:
        home, draw, away = 0.365, 0.27, 0.365
        raw = {
            "team_a": team_a,
            "team_b": team_b,
            "warnings": ["Fallback neutral prediction used for unknown team."],
        }
        model_version = "v3.1_fallback_unknown_team"

    home, draw, away = apply_venue_adjustment(home, draw, away, team_a, venue_type)
    home, draw, away = normalize_probability_triple(home, draw, away)
    quality_a = data_quality_tier(team_a)
    quality_b = data_quality_tier(team_b)
    intervals = probability_intervals((home, draw, away), quality_a, quality_b)
    freshness = data_freshness_check(prediction_date)

    output = {
        "home_win": home,
        "draw": draw,
        "away_win": away,
        "uncertainty_tier": uncertainty_tier(intervals, quality_a, quality_b),
        "data_quality_a": quality_a,
        "data_quality_b": quality_b,
        "features_used": features_used(team_a, team_b),
        "model_version": model_version,
        "calibration_applied": V32_CALIBRATED_PATH.exists(),
        "data_snapshot_dates": freshness["snapshot_dates"],
        "venue_type": venue_type,
        "prediction_date": str(pd.Timestamp(prediction_date).date()),
        "data_freshness_warnings": freshness["warnings"],
        "probability_intervals": intervals,
        "high_uncertainty": any(row["width"] > 0.25 for row in intervals.values()),
        "data_quality_uncertainty": data_quality_uncertainty(quality_a, quality_b),
        "model_parameter_uncertainty": model_parameter_uncertainty((home, draw, away)),
        "warnings": raw.get("warnings", []),
    }
    validate_probability_output(output)
    return output


def apply_venue_adjustment(
    home: float,
    draw: float,
    away: float,
    team_a: str,
    venue_type: str,
) -> tuple[float, float, float]:
    if venue_type == "neutral":
        return home, draw, away
    if venue_type == "true_home" and team_a in HOST_TEAMS:
        return home + 0.04, draw - 0.01, away - 0.03
    if venue_type == "near_home":
        return home + 0.02, draw, away - 0.02
    return home, draw, away


def normalize_probability_triple(home: float, draw: float, away: float) -> tuple[float, float, float]:
    values = np.clip(np.array([home, draw, away], dtype=float), 1e-9, 1.0)
    values = values / values.sum()
    rounded = np.round(values, 8)
    rounded[-1] = 1.0 - float(rounded[0] + rounded[1])
    return float(rounded[0]), float(rounded[1]), float(rounded[2])


def validate_probability_output(output: dict[str, Any]) -> None:
    probs = [float(output["home_win"]), float(output["draw"]), float(output["away_win"])]
    if any(p < 0.0 or p > 1.0 for p in probs):
        raise ValueError("Prediction probabilities must be bounded in [0, 1].")
    if abs(sum(probs) - 1.0) > 1e-6:
        raise ValueError("Prediction probabilities must sum to 1.0 +/- 1e-6.")


def data_quality_tier(team: str) -> str:
    enrichment = team_enrichment_record(team)
    if not enrichment:
        return "fallback"
    has_xg = bool(enrichment.get("has_xg"))
    has_market = bool(enrichment.get("has_market_value"))
    if has_xg and has_market:
        return "full"
    if has_xg or has_market:
        return "partial"
    return "fallback"


def team_enrichment_record(team: str) -> dict[str, Any]:
    enrichment = load_team_enrichment_features_cached()
    if enrichment.empty or "team_normalized" not in enrichment.columns:
        return {}
    key = normalized_team_key(team)
    match = enrichment[enrichment["team_normalized"].astype(str) == key]
    return match.head(1).to_dict("records")[0] if not match.empty else {}


@lru_cache(maxsize=1)
def load_team_enrichment_features_cached() -> pd.DataFrame:
    return load_team_enrichment_features()


def features_used(team_a: str, team_b: str) -> dict[str, Any]:
    return {
        "team_a": feature_record(team_a),
        "team_b": feature_record(team_b),
    }


def feature_record(team: str) -> dict[str, Any]:
    record = team_enrichment_record(team)
    return {
        "xg": "available" if bool(record.get("has_xg")) else "fallback_missing",
        "market_value": "available" if bool(record.get("has_market_value")) else "fallback_missing",
        "ranking": "available",
        "team_form": "manual_or_unavailable",
    }


def probability_intervals(
    probs: tuple[float, float, float],
    quality_a: str,
    quality_b: str,
) -> dict[str, dict[str, float]]:
    width = max(data_quality_uncertainty(quality_a, quality_b), model_parameter_uncertainty(probs))
    labels = ["home_win", "draw", "away_win"]
    return {
        label: {
            "low": round(max(0.0, prob - width / 2), 6),
            "high": round(min(1.0, prob + width / 2), 6),
            "width": round(min(1.0, width), 6),
        }
        for label, prob in zip(labels, probs, strict=False)
    }


def data_quality_uncertainty(quality_a: str, quality_b: str) -> float:
    order = {"full": 0.10, "partial": 0.18, "fallback": 0.28}
    return max(order.get(quality_a, 0.28), order.get(quality_b, 0.28))


def model_parameter_uncertainty(probs: tuple[float, float, float]) -> float:
    entropy = -sum(max(p, 1e-9) * math.log(max(p, 1e-9)) for p in probs)
    return min(0.22, 0.08 + 0.12 * (entropy / math.log(3)))


def uncertainty_tier(intervals: dict[str, dict[str, float]], quality_a: str, quality_b: str) -> str:
    max_width = max(row["width"] for row in intervals.values())
    if quality_a == "fallback" and quality_b == "fallback":
        return "VERY_HIGH"
    if max_width > 0.25:
        return "VERY_HIGH"
    if max_width > 0.18:
        return "HIGH"
    if max_width > 0.12:
        return "MEDIUM"
    return "LOW"


def data_freshness_check(prediction_date: str | pd.Timestamp) -> dict[str, Any]:
    prediction_ts = pd.Timestamp(prediction_date)
    snapshot_dates = data_snapshot_dates()
    warnings = []
    for source, date_value in snapshot_dates.items():
        if not date_value:
            warnings.append(f"{source}: missing snapshot date")
            continue
        age_days = (prediction_ts - pd.Timestamp(date_value)).days
        if age_days > 90:
            warnings.append(f"{source}: stale by {age_days} days")
    return {"prediction_date": str(prediction_ts.date()), "snapshot_dates": snapshot_dates, "warnings": warnings}


def data_snapshot_dates() -> dict[str, str | None]:
    enrichment = load_team_enrichment_features_cached()
    latest_enrichment = None
    if not enrichment.empty and "last_updated" in enrichment.columns:
        values = pd.to_datetime(enrichment["last_updated"], errors="coerce").dropna()
        latest_enrichment = str(values.max().date()) if not values.empty else None
    ratings_path = PROCESSED_DATA_DIR / "ratings" / "team_model_ratings_v31.csv"
    ratings_date = str(pd.Timestamp(ratings_path.stat().st_mtime, unit="s").date()) if ratings_path.exists() else None
    return {
        "fifa_rankings": ratings_date,
        "xg": latest_enrichment,
        "market_value": latest_enrichment,
        "team_form": team_form_snapshot_date(),
    }


def team_form_snapshot_date() -> str | None:
    path = DATA_DIR / "external" / "team_form_manual.csv"
    return str(pd.Timestamp(path.stat().st_mtime, unit="s").date()) if path.exists() else None


def simulate_wc2026(
    n_simulations: int = 10000,
    model: str | None = None,
    team_config_csv: str | Path | None = None,
) -> pd.DataFrame:
    """Run WC2026 fast simulation and export per-team probabilities."""
    start = time.perf_counter()
    SIMULATIONS_DIR.mkdir(parents=True, exist_ok=True)
    model_version = model or ENSEMBLE_V31_MODEL_VERSION
    summary = simulate_official_world_cup_monte_carlo_fast(
        n_tournaments=n_simulations,
        model_version=model_version,
        random_seed=SEED,
        batch_size=1000,
        sampling_mode="monte_carlo",
        calibration_mode="fifa_strict",
    )
    groups = apply_team_aliases(load_official_groups(), "team_name")
    ratings = load_rating_rank_lookup()
    rows = []
    for group_row in groups.itertuples(index=False):
        team = str(group_row.canonical_team_name)
        team_aliases = team_summary_aliases(team, str(group_row.original_team_name))
        r16 = summary_probability(summary, "round_of_16_probabilities", team_aliases)
        round_of_32 = summary_probability(summary, "round_of_32_probabilities", team_aliases)
        rating_rank = first_lookup_value(ratings, team_aliases)
        row = {
            "team": team,
            "champion_prob": summary_probability(summary, "champion_probabilities", team_aliases),
            "finalist_prob": summary_probability(summary, "final_probabilities", team_aliases),
            "semifinal_prob": summary_probability(summary, "semifinal_probabilities", team_aliases),
            "quarterfinal_prob": summary_probability(summary, "quarterfinal_probabilities", team_aliases),
            "r16_prob": r16,
            "round_of_32_prob": round_of_32,
            "group_exit_prob": round(max(0.0, 1.0 - round_of_32), 4),
            "rating_rank": rating_rank,
            "upset_qf_indicator": bool((rating_rank or 999) > 20),
        }
        rows.append(row)
    output = pd.DataFrame(rows)
    upset_pool = output[output["upset_qf_indicator"]]
    output["upset_index_rank_gt20_reaches_qf"] = round(float(upset_pool["quarterfinal_prob"].sum()), 6) if not upset_pool.empty else 0.0
    output["n_simulations"] = n_simulations
    output["elapsed_seconds"] = round(time.perf_counter() - start, 4)
    output_path = SIMULATIONS_DIR / f"wc2026_monte_carlo_N{n_simulations}.csv"
    output.to_csv(output_path, index=False, encoding=DEFAULT_ENCODING)
    return output


def summary_probability(summary: dict[str, Any], key: str, team_aliases: list[str]) -> float:
    return float(first_lookup_value(summary.get(key, {}), team_aliases) or 0.0)


def first_lookup_value(values: dict[str, Any], team_aliases: list[str]) -> Any:
    for alias in team_aliases:
        if alias in values:
            return values[alias]
    return None


@lru_cache(maxsize=128)
def team_summary_aliases(canonical_team: str, original_team: str) -> list[str]:
    aliases = [canonical_team, original_team]
    alias_table = load_team_aliases()
    if not alias_table.empty:
        for row in alias_table.itertuples(index=False):
            source = str(row.source_name)
            canonical = str(row.canonical_name)
            if canonical == canonical_team or source == canonical_team or source == original_team:
                aliases.extend([source, canonical])
    return list(dict.fromkeys(alias for alias in aliases if alias and alias != "nan"))


def load_rating_rank_lookup() -> dict[str, int]:
    path = PROCESSED_DATA_DIR / "ratings" / "team_model_ratings_v31.csv"
    if not path.exists():
        return {}
    ratings = pd.read_csv(path, encoding=DEFAULT_ENCODING)
    rank_col = "model_score_v31_rank"
    return {
        str(row.team_name): int(getattr(row, rank_col))
        for row in ratings.itertuples(index=False)
        if pd.notna(getattr(row, rank_col))
    }


def update_model_performance(results_csv: str | Path) -> pd.DataFrame:
    """Update live WC2026 rolling performance from post-match results."""
    MONITORING_DIR.mkdir(parents=True, exist_ok=True)
    path = Path(results_csv)
    if not path.exists() or path.stat().st_size == 0:
        output = pd.DataFrame(
            columns=["match_number", "accuracy", "log_loss", "brier_score", "rolling_50_log_loss", "drift_alert"]
        )
        output.to_csv(LIVE_PERFORMANCE_PATH, index=False, encoding=DEFAULT_ENCODING)
        return output
    df = pd.read_csv(path, encoding=DEFAULT_ENCODING)
    rows = []
    losses = []
    corrects = []
    briers = []
    for idx, row in enumerate(df.itertuples(index=False), start=1):
        actual = str(row.actual_result)
        probs = {
            "home_win": float(row.home_win),
            "draw": float(row.draw),
            "away_win": float(row.away_win),
        }
        pred = max(probs, key=probs.get)
        loss = -math.log(max(probs.get(actual, 1e-9), 1e-9))
        brier = sum((probs[k] - (1.0 if actual == k else 0.0)) ** 2 for k in ["home_win", "draw", "away_win"])
        losses.append(loss)
        corrects.append(pred == actual)
        briers.append(brier)
        rolling = float(np.mean(losses[-50:]))
        rows.append(
            {
                "match_number": idx,
                "accuracy": round(float(np.mean(corrects)), 6),
                "log_loss": round(float(np.mean(losses)), 6),
                "brier_score": round(float(np.mean(briers)), 6),
                "rolling_50_log_loss": round(rolling, 6),
                "drift_alert": bool(rolling > 1.01934 + 0.05),
            }
        )
    output = pd.DataFrame(rows)
    output.to_csv(LIVE_PERFORMANCE_PATH, index=False, encoding=DEFAULT_ENCODING)
    return output
