"""Build v4 match feature store and research diagnostics.

This script does not promote v4 to production. It compares simple leakage-aware
research candidates against the existing static v3.1 diagnostic baseline.
"""

from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path
from typing import Any

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[2]
SCRIPT_DIR = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from common import (  # noqa: E402
    DIAGNOSTICS_V4_DIR,
    PROCESSED_V4_DIR,
    FEATURES_V4_DIR,
    ensure_v4_dirs,
    normalize_team,
    probability_metrics,
    read_csv_if_exists,
    rel,
    result_label,
    safe_float,
    write_csv,
    write_metadata,
)

MATCHES_PATH = PROCESSED_V4_DIR / "international_matches_clean.csv"
ELO_PATH = PROCESSED_V4_DIR / "team_dynamic_elo_asof.csv"
FORM_PATH = PROCESSED_V4_DIR / "team_form_asof_features.csv"
FIFA_PATH = PROCESSED_V4_DIR / "fifa_rankings_asof.csv"
MARKET_PATH = PROCESSED_V4_DIR / "team_squad_market_asof_features.csv"
CONTEXT_PATH = PROCESSED_V4_DIR / "wc2026_context_features.csv"

FEATURE_STORE_PATH = PROCESSED_V4_DIR / "match_feature_store_asof.csv"
MODEL_COMPARISON_PATH = DIAGNOSTICS_V4_DIR / "v4_model_comparison.csv"
MODEL_COMPARISON_COMMON_PATH = DIAGNOSTICS_V4_DIR / "v4_model_comparison_common_v31.csv"
TEMPORAL_BACKTEST_PATH = DIAGNOSTICS_V4_DIR / "v4_temporal_backtest.csv"
CALIBRATION_BUCKETS_PATH = DIAGNOSTICS_V4_DIR / "v4_calibration_buckets.csv"
COVERAGE_SEGMENTS_PATH = DIAGNOSTICS_V4_DIR / "v4_coverage_segments.csv"


def main() -> None:
    parser = argparse.ArgumentParser(description="Build v4 feature store and diagnostics.")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--source", default="local_v4_asof_features", choices=["local_v4_asof_features"])
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()

    ensure_v4_dirs()
    if args.dry_run:
        print(
            {
                "dry_run": True,
                "inputs": [rel(path) for path in (MATCHES_PATH, ELO_PATH, FORM_PATH, FIFA_PATH, MARKET_PATH, CONTEXT_PATH)],
                "output": rel(FEATURE_STORE_PATH),
            }
        )
        return
    if FEATURE_STORE_PATH.exists() and not args.force:
        print(f"exists: {rel(FEATURE_STORE_PATH)} (use --force to overwrite)")
        return

    store = build_feature_store()
    write_csv(store, FEATURE_STORE_PATH)
    write_metadata(
        "match_feature_store_asof",
        FEATURE_STORE_PATH,
        args.source,
        "data/processed/v4",
        False,
        len(store),
        "Leakage-safe candidate features use pre-match dynamic Elo, prior rolling form, and historical FIFA as-of when available; current market snapshots are flagged forecast-only.",
    )
    diagnostics = evaluate_candidates(store)
    write_csv(diagnostics["comparison"], MODEL_COMPARISON_PATH)
    write_csv(diagnostics["comparison_common"], MODEL_COMPARISON_COMMON_PATH)
    write_csv(diagnostics["temporal"], TEMPORAL_BACKTEST_PATH)
    write_csv(diagnostics["calibration"], CALIBRATION_BUCKETS_PATH)
    write_csv(diagnostics["coverage"], COVERAGE_SEGMENTS_PATH)


def build_feature_store() -> pd.DataFrame:
    matches = read_csv_if_exists(MATCHES_PATH)
    elo = read_csv_if_exists(ELO_PATH)
    form = read_csv_if_exists(FORM_PATH)
    fifa = read_csv_if_exists(FIFA_PATH)
    market = read_csv_if_exists(MARKET_PATH)
    if matches.empty or elo.empty:
        raise FileNotFoundError("Run ingest_international_results.py and build_dynamic_elo_asof.py before feature store.")
    form_lookup = build_form_lookup(form)
    market_lookup = {normalize_team(row.get("team")): row for row in market.to_dict("records")} if not market.empty else {}
    fifa_history = build_fifa_history(fifa)
    rows: list[dict[str, Any]] = []
    for idx, elo_row in enumerate(elo.to_dict("records"), start=1):
        home = str(elo_row["home_team"])
        away = str(elo_row["away_team"])
        home_key = normalize_team(home)
        away_key = normalize_team(away)
        date = str(elo_row["match_date"])
        home_form = form_lookup.get((date, home_key, "home"), {})
        away_form = form_lookup.get((date, away_key, "away"), {})
        home_market = market_lookup.get(home_key, {})
        away_market = market_lookup.get(away_key, {})
        home_fifa = fifa_asof(fifa_history, home_key, date)
        away_fifa = fifa_asof(fifa_history, away_key, date)
        fifa_status = fifa_feature_status(home_fifa, away_fifa)
        has_current_snapshot = bool(home_market or away_market or fifa_status == "current_snapshot_forecast_only")
        row = {
            "match_id": idx,
            "match_date": date,
            "home_team": home,
            "away_team": away,
            "home_score": elo_row["home_score"],
            "away_score": elo_row["away_score"],
            "result": elo_row["actual_result"],
            "match_importance": elo_row.get("match_importance"),
            "neutral": elo_row.get("neutral"),
            "source": "v4_feature_store",
            "elo_pre_home": elo_row["elo_pre_home"],
            "elo_pre_away": elo_row["elo_pre_away"],
            "elo_diff_pre": elo_row["elo_diff_pre"],
            "last_10_points_home": home_form.get("last_10_points"),
            "last_10_points_away": away_form.get("last_10_points"),
            "goal_diff_last_10_home": home_form.get("goal_diff_last_10"),
            "goal_diff_last_10_away": away_form.get("goal_diff_last_10"),
            "average_opponent_elo_last_10_home": home_form.get("average_opponent_elo_last_10"),
            "average_opponent_elo_last_10_away": away_form.get("average_opponent_elo_last_10"),
            "days_since_last_match_home": home_form.get("days_since_last_match"),
            "days_since_last_match_away": away_form.get("days_since_last_match"),
            "fifa_current_rank_home": home_fifa.get("rank"),
            "fifa_current_rank_away": away_fifa.get("rank"),
            "fifa_rank_asof_home": home_fifa.get("rank"),
            "fifa_rank_asof_away": away_fifa.get("rank"),
            "fifa_points_asof_home": home_fifa.get("points"),
            "fifa_points_asof_away": away_fifa.get("points"),
            "fifa_ranking_date_home": home_fifa.get("ranking_date"),
            "fifa_ranking_date_away": away_fifa.get("ranking_date"),
            "fifa_feature_status": fifa_status,
            "squad_market_value_home": home_market.get("squad_market_value_asof"),
            "squad_market_value_away": away_market.get("squad_market_value_asof"),
            "top5_value_share_home": home_market.get("top5_value_share"),
            "top5_value_share_away": away_market.get("top5_value_share"),
            "market_feature_status": "current_snapshot_forecast_only" if home_market or away_market else "missing",
            "context_feature_status": "pending",
            "leakage_safe_core_features_available": True,
            "leakage_safe_feature": not has_current_snapshot,
            "current_snapshot_feature": has_current_snapshot,
            "forecast_only_feature": has_current_snapshot,
            "missing_feature": not bool(home_form and away_form),
        }
        rows.append(row)
    return pd.DataFrame(rows)


def build_form_lookup(form: pd.DataFrame) -> dict[tuple[str, str, str], dict[str, Any]]:
    lookup: dict[tuple[str, str, str], dict[str, Any]] = {}
    for row in form.to_dict("records"):
        lookup[(str(row.get("match_date")), normalize_team(row.get("team")), str(row.get("side")))] = row
    return lookup


def build_fifa_history(fifa: pd.DataFrame) -> dict[str, list[dict[str, Any]]]:
    if fifa.empty:
        return {}
    frame = fifa.copy()
    frame["ranking_date_parsed"] = pd.to_datetime(frame["ranking_date"], errors="coerce")
    frame = frame.dropna(subset=["ranking_date_parsed", "team_normalized"]).sort_values("ranking_date_parsed")
    return {str(key): group.to_dict("records") for key, group in frame.groupby("team_normalized")}


def fifa_asof(history: dict[str, list[dict[str, Any]]], team_key: str, match_date: str) -> dict[str, Any]:
    rows = history.get(team_key, [])
    date = pd.to_datetime(match_date, errors="coerce")
    if not rows or pd.isna(date):
        return {}
    latest: dict[str, Any] = {}
    for row in rows:
        if row.get("ranking_date_parsed") <= date:
            latest = row
        else:
            break
    return latest


def fifa_feature_status(home_fifa: dict[str, Any], away_fifa: dict[str, Any]) -> str:
    if not home_fifa and not away_fifa:
        return "missing"
    statuses = {
        str(row.get("asof_completeness", "historical_snapshots"))
        for row in (home_fifa, away_fifa)
        if row
    }
    if statuses == {"current_snapshot_only"}:
        return "current_snapshot_forecast_only"
    if "current_snapshot_only" in statuses:
        return "mixed_current_and_historical"
    return "historical_asof"


def evaluate_candidates(store: pd.DataFrame) -> dict[str, pd.DataFrame]:
    prediction_rows: list[dict[str, Any]] = []
    for row in store.to_dict("records"):
        actual = str(row["result"])
        for model_name, probs in (
            ("v4_dynamic_elo_form_logistic", dynamic_elo_form_probs(row)),
            ("v4_poisson_dynamic_lambdas", poisson_dynamic_probs(row)),
            ("v4_ensemble_research", ensemble_probs(row)),
        ):
            prediction_rows.append(
                {
                    "model": model_name,
                    "match_id": row["match_id"],
                    "match_date": row["match_date"],
                    "home_team": row["home_team"],
                    "away_team": row["away_team"],
                    "match_importance": row.get("match_importance"),
                    "coverage_segment": coverage_segment(row),
                    "actual_result": actual,
                    "prob_home_win": probs[0],
                    "prob_draw": probs[1],
                    "prob_away_win": probs[2],
                }
            )
        v31 = v31_static_probs(row)
        if v31:
            prediction_rows.append(
                {
                    "model": "v3_1_static_current_baseline",
                    "match_id": row["match_id"],
                    "match_date": row["match_date"],
                    "home_team": row["home_team"],
                    "away_team": row["away_team"],
                    "match_importance": row.get("match_importance"),
                    "coverage_segment": "static_current_snapshot",
                    "actual_result": actual,
                    "prob_home_win": v31[0],
                    "prob_draw": v31[1],
                    "prob_away_win": v31[2],
                }
            )
    predictions = pd.DataFrame(prediction_rows)
    comparison = build_comparison(predictions)
    comparison_common = build_common_comparison(predictions)
    temporal = build_temporal(predictions)
    calibration = build_calibration(predictions)
    coverage = build_coverage(predictions)
    return {"comparison": comparison, "comparison_common": comparison_common, "temporal": temporal, "calibration": calibration, "coverage": coverage}


def dynamic_elo_form_probs(row: dict[str, Any]) -> tuple[float, float, float]:
    elo_diff = safe_float(row.get("elo_diff_pre"))
    form_diff = safe_float(row.get("last_10_points_home")) - safe_float(row.get("last_10_points_away"))
    gd_diff = safe_float(row.get("goal_diff_last_10_home")) - safe_float(row.get("goal_diff_last_10_away"))
    combined = elo_diff + 12.0 * form_diff + 8.0 * gd_diff
    no_draw_home = 1.0 / (1.0 + 10.0 ** (-(combined) / 400.0))
    draw = max(0.16, min(0.30, 0.27 - min(abs(combined), 700.0) / 5000.0))
    home = (1.0 - draw) * no_draw_home
    away = 1.0 - draw - home
    return normalize_probs(home, draw, away)


def poisson_dynamic_probs(row: dict[str, Any]) -> tuple[float, float, float]:
    elo_diff = safe_float(row.get("elo_diff_pre"))
    form_diff = safe_float(row.get("last_10_points_home")) - safe_float(row.get("last_10_points_away"))
    combined = elo_diff + 10.0 * form_diff
    lambda_home = min(3.25, max(0.25, 1.28 * math.exp(combined / 900.0)))
    lambda_away = min(3.25, max(0.25, 1.28 * math.exp(-combined / 900.0)))
    home = draw = away = 0.0
    for hg in range(11):
        ph = poisson_pmf(hg, lambda_home)
        for ag in range(11):
            p = ph * poisson_pmf(ag, lambda_away)
            if hg > ag:
                home += p
            elif hg == ag:
                draw += p
            else:
                away += p
    return normalize_probs(home, draw, away)


def ensemble_probs(row: dict[str, Any]) -> tuple[float, float, float]:
    a = dynamic_elo_form_probs(row)
    b = poisson_dynamic_probs(row)
    return normalize_probs(0.55 * a[0] + 0.45 * b[0], 0.55 * a[1] + 0.45 * b[1], 0.55 * a[2] + 0.45 * b[2])


def v31_static_probs(row: dict[str, Any]) -> tuple[float, float, float] | None:
    try:
        from backend.services.model_service import ENSEMBLE_V31_MODEL_VERSION, get_poisson_model

        model = get_poisson_model(ENSEMBLE_V31_MODEL_VERSION)
        prediction = model.predict_match_probabilities(str(row["home_team"]), str(row["away_team"]))
        return normalize_probs(prediction["prob_team_a_win"], prediction["prob_draw"], prediction["prob_team_b_win"])
    except Exception:
        return None


def poisson_pmf(k: int, lam: float) -> float:
    return math.exp(-lam) * (lam**k) / math.factorial(k)


def normalize_probs(home: float, draw: float, away: float) -> tuple[float, float, float]:
    total = home + draw + away
    if total <= 0:
        return 0.333333, 0.333333, 0.333333
    return round(home / total, 6), round(draw / total, 6), round(away / total, 6)


def coverage_segment(row: dict[str, Any]) -> str:
    if row.get("missing_feature"):
        return "limited_history"
    return "elo_form_available"


def build_comparison(predictions: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for model, group in predictions.groupby("model"):
        metrics = probability_metrics(group.to_dict("records"))
        rows.append(
            {
                "model": model,
                **metrics,
                "leakage_safe_backtest": model != "v3_1_static_current_baseline",
                "production_candidate": False,
                "decision": "research_only_not_promoted",
                "notes": "International-results backtest; v3.1 static baseline is current-snapshot diagnostic and may skip teams outside its rating universe.",
            }
        )
    return pd.DataFrame(rows).sort_values("log_loss").reset_index(drop=True)


def build_common_comparison(predictions: pd.DataFrame) -> pd.DataFrame:
    if predictions.empty or "match_id" not in predictions.columns:
        return pd.DataFrame()
    baseline_ids = set(
        predictions.loc[predictions["model"] == "v3_1_static_current_baseline", "match_id"].astype(int).tolist()
    )
    common = predictions[predictions["match_id"].astype(int).isin(baseline_ids)]
    rows = []
    for model, group in common.groupby("model"):
        metrics = probability_metrics(group.to_dict("records"))
        rows.append(
            {
                "model": model,
                "scope": "common_matches_with_v31_prediction",
                **metrics,
                "leakage_safe_backtest": model != "v3_1_static_current_baseline",
                "production_candidate": False,
                "decision": "research_only_not_promoted",
                "notes": "Common subset where v3.1 could score the match; v3.1 remains current-snapshot/non-leakage-free.",
            }
        )
    return pd.DataFrame(rows).sort_values("log_loss").reset_index(drop=True)


def build_temporal(predictions: pd.DataFrame) -> pd.DataFrame:
    frame = predictions.copy()
    frame["year"] = pd.to_datetime(frame["match_date"], errors="coerce").dt.year
    rows = []
    for model, model_df in frame.groupby("model"):
        for segment_name, segment_df in (
            ("all", model_df),
            ("2010_plus", model_df[model_df["year"] >= 2010]),
            ("2018_plus", model_df[model_df["year"] >= 2018]),
        ):
            metrics = probability_metrics(segment_df.to_dict("records"))
            rows.append({"model": model, "segment": segment_name, **metrics})
    return pd.DataFrame(rows)


def build_calibration(predictions: pd.DataFrame) -> pd.DataFrame:
    labels = ["home_win", "draw", "away_win"]
    rows = []
    for model, model_df in predictions.groupby("model"):
        for row in model_df.to_dict("records"):
            probs = [safe_float(row[f"prob_{label}"]) for label in labels]
            pred_idx = max(range(3), key=lambda idx: probs[idx])
            confidence = probs[pred_idx]
            bucket = f"{int(confidence * 10) / 10:.1f}-{int(confidence * 10 + 1) / 10:.1f}"
            rows.append(
                {
                    "model": model,
                    "bucket": bucket,
                    "confidence": confidence,
                    "correct": int(labels[pred_idx] == row["actual_result"]),
                    "predicted_class": labels[pred_idx],
                    "actual_result": row["actual_result"],
                }
            )
    frame = pd.DataFrame(rows)
    if frame.empty:
        return frame
    return (
        frame.groupby(["model", "bucket", "predicted_class"])
        .agg(matches=("correct", "count"), avg_confidence=("confidence", "mean"), accuracy=("correct", "mean"))
        .reset_index()
        .assign(calibration_gap=lambda df: (df["avg_confidence"] - df["accuracy"]).abs())
    )


def build_coverage(predictions: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for (model, segment), group in predictions.groupby(["model", "coverage_segment"]):
        rows.append({"model": model, "coverage_segment": segment, **probability_metrics(group.to_dict("records"))})
    return pd.DataFrame(rows)


if __name__ == "__main__":
    main()
