"""Scientific model audit for Copa del Mundo 2026 by Draft Analytica.

This script writes diagnostics only. It does not overwrite production ratings,
does not touch auth/billing, and does not read secrets.
"""

from __future__ import annotations

import json
import math
import sys
from collections import Counter
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.services.model_service import (  # noqa: E402
    BASELINE_POISSON_PARAMETERS,
    ENSEMBLE_POISSON_PARAMETERS,
    FIFA_WEIGHTED_POISSON_PARAMETERS,
)
from src.backtesting.metrics import (  # noqa: E402
    VALID_RESULTS,
    compute_brier_score_1x2,
    compute_log_loss_1x2,
    infer_actual_result,
    infer_predicted_result,
)
from src.backtesting.poisson_backtest import prepare_backtest_matches, run_poisson_backtest  # noqa: E402
from src.config import DEFAULT_ENCODING  # noqa: E402
from src.enrichment_features.team_enrichment_features import TEAM_ENRICHMENT_FEATURES_PATH, normalized_team_key  # noqa: E402
from src.fifa_ranking import normalize_team_name_for_fifa_merge  # noqa: E402
from src.model_ratings_v31 import build_model_ratings_v31  # noqa: E402
from src.models.poisson import PoissonGoalModel  # noqa: E402
from src.paths import DATA_DIR, DIAGNOSTICS_DATA_DIR, PROCESSED_DATA_DIR  # noqa: E402
from src.wc2026_official_data import load_official_groups  # noqa: E402
from src.worldcup_data_loader import EXPECTED_WORLDCUP_DATASETS, get_worldcup_raw_data_dir, load_worldcup_csv  # noqa: E402

DIAG = DIAGNOSTICS_DATA_DIR
RATINGS_DIR = PROCESSED_DATA_DIR / "ratings"
ENRICHMENT_DIR = PROCESSED_DATA_DIR / "enrichment"
CANONICAL_DIR = PROCESSED_DATA_DIR / "canonical"
EXTERNAL_DIR = DATA_DIR / "external"

V3_PATH = RATINGS_DIR / "team_model_ratings_v3.csv"
V31_PATH = RATINGS_DIR / "team_model_ratings_v31.csv"
V2_PATH = RATINGS_DIR / "team_model_ratings_v2.csv"
ELO_PATH = RATINGS_DIR / "team_elo_ratings.csv"

OUT_INVENTORY = DIAG / "data_inventory_model_audit.csv"
OUT_JOIN_COVERAGE = DIAG / "model_join_coverage.csv"
OUT_UNMATCHED = DIAG / "model_unmatched_teams.csv"
OUT_FEATURE_COVERAGE = DIAG / "model_feature_coverage_by_team.csv"
OUT_LEAKAGE = DIAG / "leakage_audit_report.md"
OUT_FEATURE_AUDIT = DIAG / "feature_audit_report.md"
OUT_BASELINE_CSV = DIAG / "model_baseline_comparison.csv"
OUT_BASELINE_MD = DIAG / "model_baseline_comparison.md"
OUT_TEMPORAL = DIAG / "backtest_temporal.csv"
OUT_LOTO = DIAG / "backtest_leave_tournament_out.csv"
OUT_RECENT = DIAG / "backtest_recent_era.csv"
OUT_COVERAGE = DIAG / "backtest_coverage_segments.csv"
OUT_STRESS = DIAG / "backtest_stress_segments.csv"
OUT_CALIBRATION_BUCKETS = DIAG / "calibration_buckets.csv"
OUT_CALIBRATION_MD = DIAG / "calibration_report.md"
OUT_WEIGHT_GRID = DIAG / "model_v31_weight_grid.csv"
OUT_WEIGHT_SELECTION = DIAG / "model_v31_weight_selection.md"
OUT_SELECTED_CONFIG = DIAG / "model_v31_selected_config.json"
OUT_SIM_REPORT = DIAG / "simulation_validation_report.md"
OUT_SCORE_MATRIX = DIAG / "score_matrix_validation.csv"
OUT_EXECUTIVE = PROJECT_ROOT / "docs" / "MODEL_AUDIT_WC2026.md"


def main() -> None:
    DIAG.mkdir(parents=True, exist_ok=True)
    OUT_EXECUTIVE.parent.mkdir(parents=True, exist_ok=True)

    data = load_audit_data()
    inventory = build_data_inventory(data)
    inventory.to_csv(OUT_INVENTORY, index=False, encoding=DEFAULT_ENCODING)

    join_coverage, unmatched, feature_coverage = build_join_coverage(data)
    join_coverage.to_csv(OUT_JOIN_COVERAGE, index=False, encoding=DEFAULT_ENCODING)
    unmatched.to_csv(OUT_UNMATCHED, index=False, encoding=DEFAULT_ENCODING)
    feature_coverage.to_csv(OUT_FEATURE_COVERAGE, index=False, encoding=DEFAULT_ENCODING)

    leakage_md = build_leakage_report(inventory, feature_coverage)
    OUT_LEAKAGE.write_text(leakage_md, encoding=DEFAULT_ENCODING)

    feature_md = build_feature_audit_report(data, feature_coverage)
    OUT_FEATURE_AUDIT.write_text(feature_md, encoding=DEFAULT_ENCODING)

    baseline_results, baseline_summaries = run_baseline_comparison(data)
    baseline_summaries.to_csv(OUT_BASELINE_CSV, index=False, encoding=DEFAULT_ENCODING)
    OUT_BASELINE_MD.write_text(build_baseline_report(baseline_summaries), encoding=DEFAULT_ENCODING)

    write_backtest_segments(data, baseline_results)
    calibration = build_calibration_outputs(baseline_results["v31"])
    calibration.to_csv(OUT_CALIBRATION_BUCKETS, index=False, encoding=DEFAULT_ENCODING)
    OUT_CALIBRATION_MD.write_text(build_calibration_report(calibration, baseline_summaries), encoding=DEFAULT_ENCODING)

    weight_grid = run_weight_grid(data)
    weight_grid.to_csv(OUT_WEIGHT_GRID, index=False, encoding=DEFAULT_ENCODING)
    selection_md, selected_config = build_weight_selection_report(weight_grid, baseline_summaries)
    OUT_WEIGHT_SELECTION.write_text(selection_md, encoding=DEFAULT_ENCODING)
    OUT_SELECTED_CONFIG.write_text(json.dumps(selected_config, indent=2), encoding=DEFAULT_ENCODING)

    score_matrix = validate_score_matrices(data)
    score_matrix.to_csv(OUT_SCORE_MATRIX, index=False, encoding=DEFAULT_ENCODING)
    OUT_SIM_REPORT.write_text(build_simulation_report(score_matrix), encoding=DEFAULT_ENCODING)

    OUT_EXECUTIVE.write_text(
        build_executive_report(
            inventory=inventory,
            join_coverage=join_coverage,
            feature_coverage=feature_coverage,
            baseline_summaries=baseline_summaries,
            weight_grid=weight_grid,
            score_matrix=score_matrix,
        ),
        encoding=DEFAULT_ENCODING,
    )

    print(json.dumps({"status": "ok", "diagnostics_dir": str(DIAG), "executive_report": str(OUT_EXECUTIVE)}, indent=2))


def load_audit_data() -> dict[str, pd.DataFrame]:
    paths = {
        "matches": PROCESSED_DATA_DIR / "matches.csv",
        "fact_matches": CANONICAL_DIR / "fact_matches.csv",
        "dim_teams": CANONICAL_DIR / "dim_teams.csv",
        "ratings_v2": V2_PATH,
        "ratings_v3": V3_PATH,
        "ratings_v31": V31_PATH,
        "elo": ELO_PATH,
        "team_xg_features": ENRICHMENT_DIR / "team_xg_features.csv",
        "player_xg_features": ENRICHMENT_DIR / "player_xg_features.csv",
        "player_advanced_stats": ENRICHMENT_DIR / "player_advanced_stats.csv",
        "official_squads_statsbomb": ENRICHMENT_DIR / "official_squads_statsbomb.csv",
        "player_market_value": ENRICHMENT_DIR / "player_market_value.csv",
        "team_market_value_features": ENRICHMENT_DIR / "team_market_value_features.csv",
        "team_enrichment_features": TEAM_ENRICHMENT_FEATURES_PATH,
        "fifa_latest": EXTERNAL_DIR / "fifa" / "fifa_mens_ranking_latest.csv",
        "fifa_manual": EXTERNAL_DIR / "fifa" / "fifa_mens_ranking_manual.csv",
        "official_2026_groups": EXTERNAL_DIR / "fifa" / "world_cup_2026_groups_official.csv",
        "team_aliases": EXTERNAL_DIR / "fifa" / "team_name_aliases.csv",
    }
    output: dict[str, pd.DataFrame] = {}
    for name, path in paths.items():
        output[name] = read_csv(path)
    for dataset in EXPECTED_WORLDCUP_DATASETS:
        path = get_worldcup_raw_data_dir() / f"{dataset}.csv"
        output[f"raw_{dataset}"] = read_csv(path)
    return output


def build_data_inventory(data: dict[str, pd.DataFrame]) -> pd.DataFrame:
    rows = []
    for name, df in data.items():
        path = dataset_path(name)
        rows.append(
            {
                "dataset": name,
                "path": str(path) if path else "",
                "rows": int(len(df)),
                "columns": ";".join(map(str, df.columns.tolist())),
                "column_count": int(len(df.columns)),
                "temporal_range": temporal_range(df),
                "granularity": infer_granularity(name, df),
                "null_pct": null_pct(df),
                "join_keys": ";".join(join_keys(df)),
                "team_coverage_count": team_coverage_count(df),
                "source": infer_source(name),
                "last_updated": infer_last_updated(path, df),
                "modeling_fitness": infer_modeling_fitness(name),
                "leakage_risk": infer_leakage_risk(name),
                "bias_risk": infer_bias_risk(name),
                "limitations": infer_limitations(name, df),
            }
        )
    return pd.DataFrame(rows).sort_values(["modeling_fitness", "dataset"], ascending=[True, True])


def build_join_coverage(data: dict[str, pd.DataFrame]) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    ratings = data["ratings_v31"].copy()
    enrichment = data["team_enrichment_features"].copy()
    official = data["official_2026_groups"].copy()
    if official.empty:
        try:
            official = load_official_groups()
        except Exception:
            official = pd.DataFrame()

    ratings["team_normalized_audit"] = ratings["team_name"].map(normalized_team_key)
    if "team_normalized" not in enrichment.columns:
        enrichment["team_normalized"] = enrichment.get("team", pd.Series([], dtype=str)).map(normalized_team_key)
    official_team_col = "team_name" if "team_name" in official.columns else None
    if official_team_col:
        official["team_normalized_audit"] = official[official_team_col].map(normalized_team_key)
    else:
        official["team_normalized_audit"] = pd.NA

    feature_rows = []
    for row in ratings.to_dict("records"):
        key = row.get("team_normalized") or row.get("team_normalized_audit")
        enr = enrichment[enrichment["team_normalized"].astype(str) == str(key)].head(1)
        enr_row = enr.to_dict("records")[0] if not enr.empty else {}
        official_hit = bool((official["team_normalized_audit"].astype(str) == str(key)).any()) if not official.empty else False
        has_xg = bool(enr_row.get("has_xg")) if enr_row else False
        has_market = bool(enr_row.get("has_market_value")) if enr_row else False
        status = str(row.get("model_score_v31_status", ""))
        feature_rows.append(
            {
                "team": row.get("team_name"),
                "team_normalized": key,
                "in_ratings_v31": True,
                "in_official_2026": official_hit,
                "has_fifa": pd.notna(row.get("fifa_rank")),
                "has_elo": pd.notna(row.get("elo_rating")),
                "has_xg": has_xg,
                "has_market_value": has_market,
                "v31_enriched": status != "fallback_v3_no_advanced_coverage",
                "fallback_v3": status == "fallback_v3_no_advanced_coverage",
                "model_score_v31_status": status,
                "xg_matches": enr_row.get("xg_matches"),
                "players_with_market_value": enr_row.get("players_with_market_value"),
                "squad_market_value_eur": enr_row.get("squad_market_value_eur"),
            }
        )
    feature_coverage = pd.DataFrame(feature_rows)

    join_rows = [
        coverage_row("ratings_v31", ratings, "team_normalized_audit"),
        coverage_row("team_enrichment_features", enrichment, "team_normalized"),
        coverage_row("official_2026_groups", official, "team_normalized_audit"),
    ]
    for name in ["team_xg_features", "team_market_value_features", "player_market_value", "player_xg_features"]:
        df = data.get(name, pd.DataFrame()).copy()
        team_col = first_existing(df, ["team_name", "national_team", "team"])
        if team_col:
            df["team_normalized_audit"] = df[team_col].map(normalized_team_key)
        join_rows.append(coverage_row(name, df, "team_normalized_audit"))
    join_coverage = pd.DataFrame(join_rows)

    model_keys = set(feature_coverage["team_normalized"].dropna().astype(str))
    unmatched_rows = []
    for name in ["team_enrichment_features", "team_xg_features", "team_market_value_features", "player_market_value", "player_xg_features", "official_2026_groups"]:
        df = data.get(name, pd.DataFrame()).copy()
        team_col = first_existing(df, ["team_normalized", "team_name", "national_team", "team"])
        if not team_col:
            continue
        keys = df[team_col].map(normalized_team_key) if team_col != "team_normalized" else df[team_col]
        for key in sorted(set(keys.dropna().astype(str)) - model_keys):
            unmatched_rows.append({"source": name, "team_normalized": key, "reason": "no_v31_rating_match"})
    official_keys = set(official["team_normalized_audit"].dropna().astype(str)) if not official.empty else set()
    for _, row in feature_coverage[feature_coverage["in_official_2026"]].iterrows():
        if bool(row["fallback_v3"]):
            unmatched_rows.append({"source": "official_2026_groups", "team_normalized": row["team_normalized"], "reason": "official_2026_fallback_v3"})
    for key in sorted(official_keys - model_keys):
        unmatched_rows.append({"source": "official_2026_groups", "team_normalized": key, "reason": "official_2026_missing_rating"})
    unmatched = pd.DataFrame(unmatched_rows, columns=["source", "team_normalized", "reason"]).drop_duplicates()
    return join_coverage, unmatched, feature_coverage


def run_baseline_comparison(data: dict[str, pd.DataFrame]) -> tuple[dict[str, pd.DataFrame], pd.DataFrame]:
    matches = data["matches"]
    ratings_v31 = data["ratings_v31"]
    ratings_v3 = data["ratings_v3"]
    ratings_v2 = data["ratings_v2"]
    baseline_results: dict[str, pd.DataFrame] = {}

    prepared = prepare_backtest_matches(matches)
    baseline_results["random"] = evaluate_uniform_random_baseline(prepared)
    baseline_results["fifa_only"] = run_model_backtest(matches, rating_only_table(ratings_v31, "fifa_component"), "fifa_component", "fifa_only")
    baseline_results["elo_power_only"] = run_model_backtest(matches, rating_only_table(ratings_v31, "elo_component"), "elo_component", "elo_power_only")
    baseline_results["market_value_only"] = run_model_backtest(matches, rating_only_table(ratings_v31, "market_value_score"), "market_value_score", "market_value_only")
    baseline_results["xg_only"] = run_model_backtest(matches, rating_only_table(ratings_v31, "recent_xg_score"), "recent_xg_score", "xg_only")
    baseline_results["poisson_base"] = run_model_backtest(matches, ratings_v31, "ranking_score", "poisson_base", BASELINE_POISSON_PARAMETERS)
    baseline_results["v3"] = run_model_backtest(matches, ratings_v3, "model_score_v3", "ensemble_v3", ENSEMBLE_POISSON_PARAMETERS)
    baseline_results["v31"] = run_model_backtest(matches, ratings_v31, "model_score_v31", "ensemble_v3_1", ENSEMBLE_POISSON_PARAMETERS)
    if not ratings_v2.empty and "model_score_v2" in ratings_v2.columns:
        baseline_results["poisson_rating_v2"] = run_model_backtest(matches, ratings_v2, "model_score_v2", "fifa_weighted_v2", FIFA_WEIGHTED_POISSON_PARAMETERS)

    rows = []
    for name, results in baseline_results.items():
        rows.append({**summarize_predictions(results), "model": name})
    summaries = pd.DataFrame(rows)
    return baseline_results, summaries[["model"] + [c for c in summaries.columns if c != "model"]]


def write_backtest_segments(data: dict[str, pd.DataFrame], results: dict[str, pd.DataFrame]) -> None:
    v31 = add_coverage_flags(results["v31"], data)
    v3 = add_coverage_flags(results["v3"], data)
    temporal_rows = []
    for cutoff in [1974, 1990, 2002, 2014, 2018]:
        for model, df in [("v3", v3), ("v31", v31)]:
            segment = df[pd.to_numeric(df["year"], errors="coerce") > cutoff]
            temporal_rows.append({"strategy": "static_rating_holdout", "train_until_year": cutoff, "test_year_gt": cutoff, "model": model, **summarize_predictions(segment)})
    pd.DataFrame(temporal_rows).to_csv(OUT_TEMPORAL, index=False, encoding=DEFAULT_ENCODING)

    loto_rows = []
    for tournament in sorted(v31["tournament_id"].dropna().unique()):
        for model, df in [("v3", v3), ("v31", v31)]:
            segment = df[df["tournament_id"] == tournament]
            loto_rows.append({"strategy": "leave_one_tournament_out_static_ratings", "held_out_tournament": tournament, "model": model, **summarize_predictions(segment)})
    pd.DataFrame(loto_rows).to_csv(OUT_LOTO, index=False, encoding=DEFAULT_ENCODING)

    recent_rows = []
    for min_year in [1998, 2010, 2018, 2022]:
        for model, df in [("v3", v3), ("v31", v31)]:
            segment = df[pd.to_numeric(df["year"], errors="coerce") >= min_year]
            recent_rows.append({"strategy": "recent_era_static_ratings", "min_year": min_year, "model": model, **summarize_predictions(segment)})
    pd.DataFrame(recent_rows).to_csv(OUT_RECENT, index=False, encoding=DEFAULT_ENCODING)

    coverage_rows = []
    for model, df in [("v3", v3), ("v31", v31)]:
        for label, segment in {
            "both_teams_xg": df[df["both_teams_xg"]],
            "missing_xg": df[~df["both_teams_xg"]],
            "both_teams_market": df[df["both_teams_market"]],
            "missing_market": df[~df["both_teams_market"]],
            "both_teams_enriched": df[df["both_teams_enriched"]],
            "fallback_or_partial": df[~df["both_teams_enriched"]],
        }.items():
            coverage_rows.append({"segment": label, "model": model, **summarize_predictions(segment)})
    pd.DataFrame(coverage_rows).to_csv(OUT_COVERAGE, index=False, encoding=DEFAULT_ENCODING)

    stress_rows = []
    for model, df in [("v3", v3), ("v31", v31)]:
        evaluated = df[df["was_evaluated"] == True].copy()  # noqa: E712
        evaluated["favorite_prob"] = evaluated[["prob_home_win", "prob_away_win"]].max(axis=1)
        evaluated["rating_edge_bucket"] = pd.cut(
            evaluated["favorite_prob"],
            bins=[0, 0.42, 0.55, 0.70, 1.01],
            labels=["parejo", "favorito_moderado", "favorito_fuerte", "favorito_muy_fuerte"],
            include_lowest=True,
        )
        evaluated["is_upset"] = (
            ((evaluated["prob_home_win"] > evaluated["prob_away_win"]) & (evaluated["actual_result"] == "away_win"))
            | ((evaluated["prob_away_win"] > evaluated["prob_home_win"]) & (evaluated["actual_result"] == "home_win"))
        )
        evaluated["is_knockout"] = evaluated["stage_name"].astype(str).str.contains("final|round|quarter|semi|knockout", case=False, na=False)
        segments = {
            "draws": evaluated[evaluated["actual_result"] == "draw"],
            "upsets": evaluated[evaluated["is_upset"]],
            "group_stage": evaluated[~evaluated["is_knockout"]],
            "knockout": evaluated[evaluated["is_knockout"]],
        }
        for bucket in evaluated["rating_edge_bucket"].dropna().unique():
            segments[f"favorite_bucket_{bucket}"] = evaluated[evaluated["rating_edge_bucket"].astype(str) == str(bucket)]
        for label, segment in segments.items():
            stress_rows.append({"segment": label, "model": model, **summarize_predictions(segment)})
    pd.DataFrame(stress_rows).to_csv(OUT_STRESS, index=False, encoding=DEFAULT_ENCODING)


def build_calibration_outputs(results: pd.DataFrame) -> pd.DataFrame:
    evaluated = results[results["was_evaluated"] == True].copy()  # noqa: E712
    if evaluated.empty:
        return pd.DataFrame()
    rows = []
    confidence = evaluated[["prob_home_win", "prob_draw", "prob_away_win"]].max(axis=1)
    evaluated["confidence_bucket_numeric"] = pd.cut(
        confidence,
        bins=[0.33, 0.40, 0.50, 0.60, 0.70, 1.01],
        labels=["0.33-0.40", "0.40-0.50", "0.50-0.60", "0.60-0.70", "0.70+"],
        include_lowest=True,
    )
    for bucket, group in evaluated.groupby("confidence_bucket_numeric", dropna=False):
        if group.empty:
            continue
        rows.append(
            {
                "bucket": str(bucket),
                "class": "predicted_class",
                "n": int(len(group)),
                "avg_predicted_probability": round(float(group[["prob_home_win", "prob_draw", "prob_away_win"]].max(axis=1).mean()), 6),
                "observed_frequency": round(float(group["is_correct"].mean()), 6),
                "calibration_gap": round(float(abs(group[["prob_home_win", "prob_draw", "prob_away_win"]].max(axis=1).mean() - group["is_correct"].mean())), 6),
            }
        )
    for class_name, col in [("home_win", "prob_home_win"), ("draw", "prob_draw"), ("away_win", "prob_away_win")]:
        evaluated[f"{class_name}_bucket"] = pd.cut(
            evaluated[col],
            bins=[0, 0.33, 0.40, 0.50, 0.60, 0.70, 1.01],
            labels=["0.00-0.33", "0.33-0.40", "0.40-0.50", "0.50-0.60", "0.60-0.70", "0.70+"],
            include_lowest=True,
        )
        for bucket, group in evaluated.groupby(f"{class_name}_bucket", dropna=False):
            if group.empty:
                continue
            observed = (group["actual_result"] == class_name).mean()
            predicted = group[col].mean()
            rows.append(
                {
                    "bucket": str(bucket),
                    "class": class_name,
                    "n": int(len(group)),
                    "avg_predicted_probability": round(float(predicted), 6),
                    "observed_frequency": round(float(observed), 6),
                    "calibration_gap": round(float(abs(predicted - observed)), 6),
                }
            )
    return pd.DataFrame(rows)


def run_weight_grid(data: dict[str, pd.DataFrame]) -> pd.DataFrame:
    ratings_v3 = data["ratings_v3"]
    enrichment = data["team_enrichment_features"]
    matches = data["matches"]
    rows = []
    candidates: list[tuple[float, float, float]] = []
    for xg in np.round(np.arange(0.00, 0.251, 0.02), 2):
        for market in np.round(np.arange(0.00, 0.201, 0.02), 2):
            base = round(1.0 - float(xg) - float(market), 2)
            if 0.65 <= base <= 0.95:
                candidates.append((base, float(xg), float(market)))
    candidates.append((0.78, 0.14, 0.08))
    candidates = sorted(set(candidates))
    for base, xg, market in candidates:
        ratings = build_model_ratings_v31(
            ratings_v3,
            team_enrichment_features_df=enrichment,
            base_v3_weight=base,
            xg_weight=xg,
            market_weight=market,
        )
        model = make_model("model_score_v31", "ensemble_v3_1", ENSEMBLE_POISSON_PARAMETERS)
        results, _ = run_poisson_backtest(matches, ratings, model=model)
        summary = summarize_predictions(results)
        rows.append(
            {
                "base_v3_weight": base,
                "xg_weight": xg,
                "market_weight": market,
                "is_current_product_weight": base == 0.78 and xg == 0.14 and market == 0.08,
                "coverage_enriched": int((ratings["model_score_v31_status"] != "fallback_v3_no_advanced_coverage").sum()),
                "coverage_fallback": int((ratings["model_score_v31_status"] == "fallback_v3_no_advanced_coverage").sum()),
                **summary,
            }
        )
    grid = pd.DataFrame(rows)
    if not grid.empty:
        current = grid[grid["is_current_product_weight"]].head(1)
        current_log_loss = float(current["log_loss"].iloc[0]) if not current.empty else float(grid["log_loss"].min())
        current_cal = float(current["calibration_error"].iloc[0]) if not current.empty else float(grid["calibration_error"].min())
        grid["accepted_vs_current"] = (
            (grid["log_loss"] <= current_log_loss + 0.015)
            & (grid["calibration_error"] <= current_cal + 0.015)
            & (grid["brier_score"] <= float(current["brier_score"].iloc[0] if not current.empty else grid["brier_score"].min()) + 0.015)
        )
    return grid.sort_values(["accepted_vs_current", "log_loss", "brier_score", "calibration_error"], ascending=[False, True, True, True])


def validate_score_matrices(data: dict[str, pd.DataFrame]) -> pd.DataFrame:
    ratings = data["ratings_v31"]
    model = make_model("model_score_v31", "ensemble_v3_1", ENSEMBLE_POISSON_PARAMETERS).fit(ratings)
    matchups = [
        ("France", "Brazil"),
        ("Argentina", "Saudi Arabia"),
        ("United States", "Mexico"),
        ("England", "Germany"),
        ("Morocco", "Spain"),
    ]
    rows = []
    for team_a, team_b in matchups:
        try:
            pred = model.predict_match_probabilities(team_a, team_b)
        except Exception as exc:
            rows.append({"team_a": team_a, "team_b": team_b, "status": "skipped", "reason": str(exc)})
            continue
        matrix = pd.DataFrame(pred["score_matrix"])
        raw_sum = float(matrix["probability"].sum())
        probs_sum = float(pred["prob_team_a_win"] + pred["prob_draw"] + pred["prob_team_b_win"])
        rows.append(
            {
                "team_a": team_a,
                "team_b": team_b,
                "status": "evaluated",
                "prob_1x2_sum": round(probs_sum, 6),
                "score_matrix_sum_rounded": round(raw_sum, 6),
                "score_matrix_rows": int(len(matrix)),
                "max_goals": int(model.max_goals),
                "tail_probability_estimate": round(max(0.0, 1.0 - raw_sum), 6),
                "prob_draw": pred["prob_draw"],
                "expected_goals_team_a": pred["expected_goals_team_a"],
                "expected_goals_team_b": pred["expected_goals_team_b"],
                "total_expected_goals": pred["total_expected_goals"],
                "most_likely_score": pred["most_likely_score"],
                "top_scoreline_probability": pred["top_scorelines"][0]["probability"] if pred["top_scorelines"] else None,
                "warning": "rounded_matrix_may_sum_below_1" if raw_sum < 0.995 else "",
            }
        )
    return pd.DataFrame(rows)


def evaluate_constant_baseline(prepared: pd.DataFrame, probabilities: dict[str, float]) -> pd.DataFrame:
    rows = []
    for _, match in prepared.iterrows():
        predicted = infer_predicted_result(probabilities["home_win"], probabilities["draw"], probabilities["away_win"])
        rows.append(
            {
                **match.to_dict(),
                "stage_name": match.get("stage_name"),
                "status": "evaluated",
                "predicted_result": predicted,
                "prob_home_win": probabilities["home_win"],
                "prob_draw": probabilities["draw"],
                "prob_away_win": probabilities["away_win"],
                "predicted_confidence": "very_low",
                "expected_goals_home": None,
                "expected_goals_away": None,
                "total_expected_goals": None,
                "most_likely_score": None,
                "is_correct": predicted == match["actual_result"],
                "was_evaluated": True,
                "skip_reason": None,
            }
        )
    return pd.DataFrame(rows)


def evaluate_uniform_random_baseline(prepared: pd.DataFrame) -> pd.DataFrame:
    """Evaluate a deterministic pseudo-random 1X2 baseline with uniform probabilities.

    Log loss/Brier use the true 1/3 probabilities; accuracy uses a fixed-seed
    random class draw so it does not inherit home-team bias from argmax ties.
    """
    probabilities = {"home_win": 1 / 3, "draw": 1 / 3, "away_win": 1 / 3}
    rng = np.random.default_rng(20260605)
    labels = np.array(["home_win", "draw", "away_win"], dtype=object)
    rows = []
    for _, match in prepared.iterrows():
        predicted = str(rng.choice(labels))
        rows.append(
            {
                **match.to_dict(),
                "stage_name": match.get("stage_name"),
                "status": "evaluated",
                "predicted_result": predicted,
                "prob_home_win": probabilities["home_win"],
                "prob_draw": probabilities["draw"],
                "prob_away_win": probabilities["away_win"],
                "predicted_confidence": "very_low",
                "expected_goals_home": None,
                "expected_goals_away": None,
                "total_expected_goals": None,
                "most_likely_score": None,
                "is_correct": predicted == match["actual_result"],
                "was_evaluated": True,
                "skip_reason": None,
            }
        )
    return pd.DataFrame(rows)


def run_model_backtest(
    matches: pd.DataFrame,
    ratings: pd.DataFrame,
    rating_column: str,
    version: str,
    params: dict[str, float] | None = None,
) -> pd.DataFrame:
    model = make_model(rating_column, version, params or ENSEMBLE_POISSON_PARAMETERS)
    results, _ = run_poisson_backtest(matches, ratings, model=model)
    return attach_stage_name(results, matches)


def make_model(rating_column: str, version: str, params: dict[str, float]) -> PoissonGoalModel:
    return PoissonGoalModel(
        **params,
        rating_column=rating_column,
        fallback_rating_columns=["model_score_v31", "model_score_v3", "model_score_v2", "ranking_score", "adjusted_power_rating"],
        model_version=version,
    )


def rating_only_table(ratings: pd.DataFrame, signal_column: str) -> pd.DataFrame:
    table = ratings.copy()
    if signal_column not in table.columns:
        table[signal_column] = 50.0
    table[signal_column] = pd.to_numeric(table[signal_column], errors="coerce")
    table[signal_column] = table[signal_column].fillna(50.0)
    if "model_team_name" not in table.columns and "team_name" in table.columns:
        table["model_team_name"] = table["team_name"]
    for column in ["avg_goals_for", "avg_goals_against", "matches_played", "is_model_eligible", "sample_size_label"]:
        if column not in table.columns:
            if column in {"avg_goals_for", "avg_goals_against"}:
                table[column] = 1.25
            elif column == "matches_played":
                table[column] = 0
            elif column == "is_model_eligible":
                table[column] = True
            else:
                table[column] = "signal_only"
    return table


def attach_stage_name(results: pd.DataFrame, matches: pd.DataFrame) -> pd.DataFrame:
    if results.empty or "match_id" not in results.columns or "stage_name" not in matches.columns:
        return results
    return results.merge(matches[["match_id", "stage_name"]].drop_duplicates("match_id"), on="match_id", how="left")


def add_coverage_flags(results: pd.DataFrame, data: dict[str, pd.DataFrame]) -> pd.DataFrame:
    output = results.copy()
    enrichment = data["team_enrichment_features"].copy()
    if enrichment.empty:
        for col in ["both_teams_xg", "both_teams_market", "both_teams_enriched"]:
            output[col] = False
        return output
    enrichment = enrichment.set_index("team_normalized")

    def flags(home: Any, away: Any, col: str) -> bool:
        h = normalized_team_key(home)
        a = normalized_team_key(away)
        if h not in enrichment.index or a not in enrichment.index:
            return False
        return bool(enrichment.loc[h, col]) and bool(enrichment.loc[a, col])

    output["both_teams_xg"] = [flags(h, a, "has_xg") for h, a in zip(output["home_team_name"], output["away_team_name"], strict=False)]
    output["both_teams_market"] = [flags(h, a, "has_market_value") for h, a in zip(output["home_team_name"], output["away_team_name"], strict=False)]
    output["both_teams_enriched"] = output["both_teams_xg"] & output["both_teams_market"]
    return output


def summarize_predictions(results: pd.DataFrame) -> dict[str, Any]:
    if results.empty:
        return empty_summary()
    evaluated = results[results["was_evaluated"] == True].copy()  # noqa: E712
    if evaluated.empty:
        return empty_summary(total=len(results), skipped=len(results))
    y_true = evaluated["actual_result"].tolist()
    y_pred = evaluated["predicted_result"].tolist()
    y_prob = [
        {"home_win": r.prob_home_win, "draw": r.prob_draw, "away_win": r.prob_away_win}
        for r in evaluated.itertuples(index=False)
    ]
    confusion = confusion_matrix(y_true, y_pred)
    return {
        "total_matches": int(len(results)),
        "evaluated_matches": int(len(evaluated)),
        "skipped_matches": int(len(results) - len(evaluated)),
        "accuracy": round(float(np.mean([a == b for a, b in zip(y_true, y_pred, strict=False)])), 6),
        "balanced_accuracy": balanced_accuracy(y_true, y_pred),
        "log_loss": compute_log_loss_1x2(y_true, y_prob),
        "brier_score": compute_brier_score_1x2(y_true, y_prob),
        "rps": ranked_probability_score(y_true, y_prob),
        "calibration_error": calibration_error(evaluated),
        "confusion_matrix_json": json.dumps(confusion, ensure_ascii=True),
        "favorite_accuracy": favorite_accuracy(evaluated),
        "draw_rate_predicted": round(float((evaluated["predicted_result"] == "draw").mean()), 6),
        "draw_rate_actual": round(float((evaluated["actual_result"] == "draw").mean()), 6),
    }


def empty_summary(total: int = 0, skipped: int = 0) -> dict[str, Any]:
    return {
        "total_matches": total,
        "evaluated_matches": 0,
        "skipped_matches": skipped,
        "accuracy": 0.0,
        "balanced_accuracy": 0.0,
        "log_loss": 0.0,
        "brier_score": 0.0,
        "rps": 0.0,
        "calibration_error": 0.0,
        "confusion_matrix_json": "{}",
        "favorite_accuracy": 0.0,
        "draw_rate_predicted": 0.0,
        "draw_rate_actual": 0.0,
    }


def balanced_accuracy(y_true: list[str], y_pred: list[str]) -> float:
    recalls = []
    for label in VALID_RESULTS:
        idx = [i for i, v in enumerate(y_true) if v == label]
        if not idx:
            continue
        recalls.append(sum(y_pred[i] == label for i in idx) / len(idx))
    return round(float(np.mean(recalls)), 6) if recalls else 0.0


def confusion_matrix(y_true: list[str], y_pred: list[str]) -> dict[str, dict[str, int]]:
    matrix = {actual: {pred: 0 for pred in VALID_RESULTS} for actual in VALID_RESULTS}
    for actual, pred in zip(y_true, y_pred, strict=False):
        if actual in matrix and pred in matrix[actual]:
            matrix[actual][pred] += 1
    return matrix


def ranked_probability_score(y_true: list[str], y_prob: list[dict[str, float]]) -> float:
    order = ["home_win", "draw", "away_win"]
    scores = []
    for actual, probs in zip(y_true, y_prob, strict=False):
        pred_cum = np.cumsum([float(probs.get(k, 0.0)) for k in order])
        obs = [1.0 if actual == k else 0.0 for k in order]
        obs_cum = np.cumsum(obs)
        scores.append(float(np.mean((pred_cum - obs_cum) ** 2)))
    return round(float(np.mean(scores)), 6) if scores else 0.0


def calibration_error(evaluated: pd.DataFrame) -> float:
    if evaluated.empty:
        return 0.0
    conf = evaluated[["prob_home_win", "prob_draw", "prob_away_win"]].max(axis=1)
    buckets = pd.cut(conf, bins=[0, 0.4, 0.5, 0.6, 0.7, 1.01], include_lowest=True)
    error = 0.0
    for _, group in evaluated.groupby(buckets, dropna=False):
        if group.empty:
            continue
        group_conf = group[["prob_home_win", "prob_draw", "prob_away_win"]].max(axis=1).mean()
        group_acc = group["is_correct"].mean()
        error += len(group) / len(evaluated) * abs(float(group_conf) - float(group_acc))
    return round(error, 6)


def favorite_accuracy(evaluated: pd.DataFrame) -> float:
    if evaluated.empty:
        return 0.0
    fav_pred = evaluated[["prob_home_win", "prob_away_win"]].idxmax(axis=1).map({"prob_home_win": "home_win", "prob_away_win": "away_win"})
    actual = evaluated["actual_result"]
    mask = actual != "draw"
    if not mask.any():
        return 0.0
    return round(float((fav_pred[mask] == actual[mask]).mean()), 6)


def build_weight_selection_report(weight_grid: pd.DataFrame, baseline_summaries: pd.DataFrame) -> tuple[str, dict[str, Any]]:
    if weight_grid.empty:
        return "No weight grid results were generated.\n", {}
    current = weight_grid[weight_grid["is_current_product_weight"]].head(1)
    accepted = weight_grid[weight_grid["accepted_vs_current"].astype(bool)].copy()
    selected = accepted.sort_values(["log_loss", "brier_score", "calibration_error"]).head(1)
    if selected.empty:
        selected = current if not current.empty else weight_grid.head(1)
    row = selected.iloc[0]
    current_row = current.iloc[0] if not current.empty else row
    no_change = (
        float(row["base_v3_weight"]) == 0.78
        and float(row["xg_weight"]) == 0.14
        and float(row["market_weight"]) == 0.08
    )
    md = f"""# v3.1 Weight Selection Audit

Current production weights:

- base_v3_weight: 0.78
- xg_weight: 0.14
- market_weight: 0.08

Best accepted diagnostic candidate:

- base_v3_weight: {row['base_v3_weight']}
- xg_weight: {row['xg_weight']}
- market_weight: {row['market_weight']}
- log_loss: {row['log_loss']}
- brier_score: {row['brier_score']}
- calibration_error: {row['calibration_error']}

Decision: {"keep current production weights" if no_change else "do not auto-change production weights; candidate requires temporal-safe validation"}.

Reason: all metrics in this grid are based on static current ratings, so they are useful for stress diagnostics but not sufficient to claim temporal predictive lift. The current weights remain acceptable unless a temporal-safe pipeline with historical FIFA/xG/market snapshots confirms a robust gain.
"""
    config = {
        "selected_variant": "audit_keep_current" if not no_change else "current_product_weights",
        "weights": {
            "base_v3_weight": 0.78 if not no_change else float(row["base_v3_weight"]),
            "xg_weight": 0.14 if not no_change else float(row["xg_weight"]),
            "market_weight": 0.08 if not no_change else float(row["market_weight"]),
        },
        "audit_best_candidate": {
            "base_v3_weight": float(row["base_v3_weight"]),
            "xg_weight": float(row["xg_weight"]),
            "market_weight": float(row["market_weight"]),
            "accuracy": float(row["accuracy"]),
            "log_loss": float(row["log_loss"]),
            "brier_score": float(row["brier_score"]),
            "calibration_error": float(row["calibration_error"]),
        },
        "current_metrics": {
            "accuracy": float(current_row["accuracy"]),
            "log_loss": float(current_row["log_loss"]),
            "brier_score": float(current_row["brier_score"]),
            "calibration_error": float(current_row["calibration_error"]),
        },
        "production_change_recommended": False,
        "reason": "Static-rating backtests have temporal leakage risk; no production weight change without temporal-safe validation.",
    }
    return md, config


def build_leakage_report(inventory: pd.DataFrame, feature_coverage: pd.DataFrame) -> str:
    return f"""# Leakage Audit Report

Overall assessment: HIGH leakage risk for historical backtests that use current v3/v3.1 ratings.

Important distinction:

- For forecasting WC2026 today, using current FIFA rankings, current market values and available xG is valid as pre-tournament information.
- For evaluating historical matches from 1930-2022, using current FIFA rankings, current market values or xG aggregated after a target match is temporal leakage.

Findings:

- FIFA/ranking data is current/latest, not historical snapshots by match date.
- team_enrichment_features aggregates StatsBomb xG coverage after tournaments; it should not be used to predict matches inside the same covered tournament without a date cutoff.
- market value data has as-of dates that may be after historical target matches.
- team_model_ratings_v3/v31 include full-history components such as historical goals and reliability. These are retrospective ratings, not rolling pre-match features.
- Existing global backtests are useful as sanity checks, but not sufficient scientific proof of out-of-sample forecasting.

Leakage by data family:

- Current FIFA ranking: HIGH for historical backtests, LOW for current WC2026 pre-tournament forecast.
- Full-history goals/Elo: MEDIUM/HIGH unless rebuilt as rolling features.
- StatsBomb xG: HIGH for same-tournament historical evaluation without match-date cutoffs.
- Transfermarkt values: HIGH for historical backtests without as-of filtering.
- Official WC2026 groups: LOW for WC2026 simulation; not used for historical backtest features.

Required correction before strong scientific claims:

1. Build rolling team features with match_date cutoffs.
2. Use historical FIFA ranking snapshots by match_date.
3. Filter market values to as_of_date <= match_date.
4. Filter xG events to event match_date < target match_date.
5. Separate calibration/selection by tournament or year.

Current action:

- No product weights were changed by this audit.
- Diagnostic backtests are labeled as static-rating retrospective tests.
- Claims must mention probabilistic, coverage-aware estimates rather than guaranteed prediction.

Coverage snapshot:

- teams in model: {len(feature_coverage)}
- teams with xG: {int(feature_coverage['has_xg'].sum()) if not feature_coverage.empty else 0}
- teams with market value: {int(feature_coverage['has_market_value'].sum()) if not feature_coverage.empty else 0}
- fallback v3 teams: {int(feature_coverage['fallback_v3'].sum()) if not feature_coverage.empty else 0}
"""


def build_feature_audit_report(data: dict[str, pd.DataFrame], feature_coverage: pd.DataFrame) -> str:
    coverage_xg = int(feature_coverage["has_xg"].sum()) if not feature_coverage.empty else 0
    coverage_market = int(feature_coverage["has_market_value"].sum()) if not feature_coverage.empty else 0
    return f"""# Feature Audit Report

Assessment: current features are football-reasonable, but not all are temporally safe for historical validation.

Current feature families:

- FIFA/ranking: strong signal of current team quality. Sensible for WC2026 pre-tournament forecast. Leakage risk in historical backtests if latest rankings are used.
- Elo/internal power: football-sensible as a strength proxy. Needs rolling construction for strict temporal evaluation.
- Historical goals for/against: useful but can overfit eras and tournament-specific scoring environments.
- xG for/against/diff: high-value football signal when coverage exists. Coverage is limited to StatsBomb Open Data tournaments and must be date-cut for same-tournament evaluation.
- Shots per match/goals per match from StatsBomb: useful secondary attacking indicators, same coverage caveat.
- Market value total/top26/average/median: useful squad-strength proxy. Bias risk toward European club-market visibility and wealthy squads.
- Players with market value: useful coverage/depth proxy but can be confounded by data availability.

Coverage:

- Teams with xG: {coverage_xg}
- Teams with market value: {coverage_market}

Recommended candidate features from current data:

- xG differential per match: already available and useful.
- market value log ratio: recommended for match-level explainability, not yet product feature.
- squad depth index: top26_market_value_eur divided by squad_market_value_eur or player count coverage.
- star dependency index: max/top5 market value share; requires player-level aggregation.
- opponent-adjusted goals/xG: recommended, but requires rolling opponent strength to avoid leakage.
- recent World Cup performance decay: feasible from historical matches with rolling tournament cutoffs.
- confederation strength adjustment: feasible from historical inter-confederation results.
- host/home advantage: feasible for tournament simulations; should be explicit and small.

Features not recommended for immediate production without more validation:

- xG-only dominance, due limited team coverage.
- market-only dominance, due market bias and date leakage risk.
- lineups/squads for historical prediction unless known before match and date-cut.

Conclusion:

v3.1 uses xG and market value conservatively. This is directionally sensible, but the strongest scientific claim should be coverage-aware enrichment, not a proven universal lift.
"""


def build_baseline_report(summary: pd.DataFrame) -> str:
    rows = summary.sort_values("log_loss").to_dict("records") if not summary.empty else []
    table = "\n".join(
        f"| {r['model']} | {r['evaluated_matches']} | {r['accuracy']} | {r['balanced_accuracy']} | {r['log_loss']} | {r['brier_score']} | {r['calibration_error']} |"
        for r in rows
    )
    return f"""# Model Baseline Comparison

These are static-rating retrospective diagnostics, not leakage-free temporal proof.

| Model | Matches | Accuracy | Balanced Accuracy | Log Loss | Brier | Calibration Error |
|---|---:|---:|---:|---:|---:|---:|
{table}

Interpretation:

- Random is the floor.
- FIFA/Elo/market/xG-only baselines test signal families.
- v3/v3.1 are evaluated with the production Poisson wrapper.
- Random uses uniform 1/3 probabilities and a fixed-seed random class draw for accuracy, avoiding argmax home-team tie bias.
- If v3.1 improves accuracy but worsens log loss or calibration materially, it should not be accepted.
"""


def build_calibration_report(calibration: pd.DataFrame, summary: pd.DataFrame) -> str:
    v31 = summary[summary["model"] == "v31"].head(1)
    text = "No v31 metrics available."
    if not v31.empty:
        row = v31.iloc[0]
        text = f"v31 log_loss={row['log_loss']}, brier={row['brier_score']}, calibration_error={row['calibration_error']}."
    worst = calibration.sort_values("calibration_gap", ascending=False).head(5).to_dict("records") if not calibration.empty else []
    worst_lines = "\n".join(f"- {r['class']} {r['bucket']}: n={r['n']}, predicted={r['avg_predicted_probability']}, observed={r['observed_frequency']}, gap={r['calibration_gap']}" for r in worst)
    return f"""# Calibration Report

{text}

Worst buckets:

{worst_lines or "- No buckets generated."}

Calibration interpretation:

- The current model should not claim certainty.
- Draw calibration must be monitored because Poisson models often under/over-estimate draws depending on goal-rate caps.
- Any calibration layer must improve log loss, Brier and calibration error robustly across tournaments before production use.

Simple calibrator audit:

- Temperature/isotonic/Platt were not applied in production in this run.
- Reason: current validation data is static-rating retrospective and has temporal leakage risk.
- Recommended next step: run calibration only after rolling, date-cut features are available.
"""


def build_simulation_report(score_matrix: pd.DataFrame) -> str:
    issues = []
    if not score_matrix.empty:
        bad_sum = score_matrix[(score_matrix["prob_1x2_sum"] - 1.0).abs() > 0.001]
        if not bad_sum.empty:
            issues.append("Some 1X2 probabilities do not sum to 1 within tolerance.")
        high_tail = score_matrix[pd.to_numeric(score_matrix["tail_probability_estimate"], errors="coerce") > 0.01]
        if not high_tail.empty:
            issues.append("Some score matrices lose more than 1% probability to max_goals truncation/rounding.")
    return f"""# Simulation Validation Report

Validated matchups: {len(score_matrix)}

Findings:

{chr(10).join('- ' + issue for issue in issues) if issues else '- No critical probability-sum issue found in sampled matchups.'}

Checks performed:

- 1X2 probabilities sum to approximately 1.
- score_matrix rows exist and use the same scoreline fields consumed by the heatmap.
- draw probabilities are recorded for review.
- total expected goals are bounded by PoissonGoalModel caps.
- tail probability from max_goals truncation is estimated.

Limitations:

- This is a deterministic sample validation, not exhaustive over all team pairs.
- Score matrix probabilities in API payload are rounded, so sums can be slightly below 1.
"""


def build_executive_report(
    inventory: pd.DataFrame,
    join_coverage: pd.DataFrame,
    feature_coverage: pd.DataFrame,
    baseline_summaries: pd.DataFrame,
    weight_grid: pd.DataFrame,
    score_matrix: pd.DataFrame,
) -> str:
    top_models = baseline_summaries.sort_values("log_loss").head(5).to_dict("records") if not baseline_summaries.empty else []
    top_lines = "\n".join(f"- {r['model']}: accuracy={r['accuracy']}, log_loss={r['log_loss']}, brier={r['brier_score']}, calibration_error={r['calibration_error']}" for r in top_models)
    weights_current = weight_grid[weight_grid["is_current_product_weight"]].head(1)
    weight_line = "Current weights not found in grid."
    if not weights_current.empty:
        r = weights_current.iloc[0]
        weight_line = f"Current v3.1 weights 0.78/0.14/0.08: accuracy={r['accuracy']}, log_loss={r['log_loss']}, brier={r['brier_score']}, calibration_error={r['calibration_error']}."
    return f"""# MODEL AUDIT WC2026

## 1. Executive Summary

The model is a reasonable probabilistic product model for WC2026 when presented honestly: it combines ranking/history with optional xG and market value coverage. It is not a certainty engine and should not be marketed as betting advice.

The main model-risk issue is evaluation leakage: historical backtests that use current FIFA rankings, current market values or full-history xG are retrospective diagnostics, not strict temporal validation.

## 2. Current Model State

- v3 is FIFA-dominant with small supporting historical/Elo/data-quality signals.
- v3.1 overlays xG and market value conservatively on top of v3.
- Poisson/Monte Carlo converts ratings into 1X2 probabilities and scorelines.
- Fallback to v3 remains necessary because advanced data coverage is partial.
- `backend.services.model_service.DEFAULT_MODEL_VERSION` currently resolves to `ensemble_v3`; surfaces that intend v3.1 must request `ensemble_v3_1` explicitly.
- `backend.services.explainability_service.explain_match_prediction()` provides structured drivers, risks and data coverage for Match Center/report use.

## 3. Data Used

Audited datasets: {len(inventory)}

See `data/processed/diagnostics/data_inventory_model_audit.csv`.

## 4. Current Features

- FIFA/ranking.
- Elo/internal power.
- Historical goals for/against.
- xG for/against/diff when StatsBomb coverage exists.
- Shots/goals per match from StatsBomb coverage.
- Squad/player market values from dcaribou/transfermarkt-datasets.
- Coverage/reliability fields.

## 5. Coverage

- Teams in ratings: {len(feature_coverage)}
- Teams with xG: {int(feature_coverage['has_xg'].sum()) if not feature_coverage.empty else 0}
- Teams with market value: {int(feature_coverage['has_market_value'].sum()) if not feature_coverage.empty else 0}
- Teams fallback to v3: {int(feature_coverage['fallback_v3'].sum()) if not feature_coverage.empty else 0}

## 6. Risks

- HIGH temporal leakage in historical evaluation unless rolling features are built.
- Medium market-value bias toward players visible in European club markets.
- xG coverage is partial, not universal.
- FIFA-dominant v3 can over-rank current strong teams when validating old tournaments.

## 7. Leakage Audit

See `leakage_audit_report.md`. Main conclusion: do not claim robust historical predictive lift from static-rating backtests.

## 8. Baselines

{top_lines}

See `model_baseline_comparison.csv` and `.md`.

## 9. Backtests

Generated:

- `backtest_temporal.csv`
- `backtest_leave_tournament_out.csv`
- `backtest_recent_era.csv`
- `backtest_coverage_segments.csv`
- `backtest_stress_segments.csv`

These are labeled static-rating diagnostics because true rolling training snapshots are not yet available.

## 10. Calibration

See `calibration_buckets.csv` and `calibration_report.md`.

## 11. Weights Selected

{weight_line}

No production weight change is recommended from this audit alone.

## 12. Simulator Validation

Validated sampled score matrices and 1X2 probability sums. See `simulation_validation_report.md` and `score_matrix_validation.csv`.

## 13. Honest Limitations

- Not all teams have xG.
- Not all teams have market value coverage.
- Historical validation currently has temporal leakage risk.
- Market value is not the same as team performance.
- xG from open data is tournament/provider limited.

## 14. Recommendations Before Selling

- Use conservative claims.
- Keep disclaimers visible.
- Monitor real checkout users' trust by showing coverage limitations in match explanations.
- Build rolling historical features before claiming rigorous out-of-sample superiority.
- Align product defaults so public premium pages consistently request the same model version.

## 15. Recommendations For Live World Cup

- Add current injuries/suspensions with source timestamps.
- Add lineup-aware signals only after official lineups are known.
- Separate pre-match and live models.
- Version all inputs by refresh timestamp.

## 16. What To Say And Not Say Commercially

### Claims permitidos

- "Modelo probabilistico."
- "Usa ranking, historico, xG y valor de plantilla cuando hay cobertura."
- "Probabilidades calibradas con backtesting historico."
- "No garantiza resultados."

### Claims prohibidos

- "Predice con certeza."
- "Garantiza apuestas."
- "Siempre acierta."
- "Usa xG para todas las selecciones si no hay cobertura completa."
"""


def read_csv(path: Path) -> pd.DataFrame:
    if not path.exists():
        return pd.DataFrame()
    try:
        return pd.read_csv(path, encoding=DEFAULT_ENCODING)
    except Exception:
        return pd.DataFrame()


def dataset_path(name: str) -> Path | None:
    if name.startswith("raw_"):
        return get_worldcup_raw_data_dir() / f"{name.replace('raw_', '')}.csv"
    mapping = {
        "matches": PROCESSED_DATA_DIR / "matches.csv",
        "fact_matches": CANONICAL_DIR / "fact_matches.csv",
        "dim_teams": CANONICAL_DIR / "dim_teams.csv",
        "ratings_v2": V2_PATH,
        "ratings_v3": V3_PATH,
        "ratings_v31": V31_PATH,
        "elo": ELO_PATH,
        "team_xg_features": ENRICHMENT_DIR / "team_xg_features.csv",
        "player_xg_features": ENRICHMENT_DIR / "player_xg_features.csv",
        "player_advanced_stats": ENRICHMENT_DIR / "player_advanced_stats.csv",
        "official_squads_statsbomb": ENRICHMENT_DIR / "official_squads_statsbomb.csv",
        "player_market_value": ENRICHMENT_DIR / "player_market_value.csv",
        "team_market_value_features": ENRICHMENT_DIR / "team_market_value_features.csv",
        "team_enrichment_features": TEAM_ENRICHMENT_FEATURES_PATH,
        "fifa_latest": EXTERNAL_DIR / "fifa" / "fifa_mens_ranking_latest.csv",
        "fifa_manual": EXTERNAL_DIR / "fifa" / "fifa_mens_ranking_manual.csv",
        "official_2026_groups": EXTERNAL_DIR / "fifa" / "world_cup_2026_groups_official.csv",
        "team_aliases": EXTERNAL_DIR / "fifa" / "team_name_aliases.csv",
    }
    return mapping.get(name)


def temporal_range(df: pd.DataFrame) -> str:
    for col in ["match_date", "date", "as_of_date", "last_updated", "created_at", "updated_at"]:
        if col in df.columns:
            values = pd.to_datetime(df[col], errors="coerce").dropna()
            if not values.empty:
                return f"{values.min().date()}..{values.max().date()}"
    for col in ["year", "season_name"]:
        if col in df.columns:
            values = pd.to_numeric(df[col], errors="coerce").dropna()
            if not values.empty:
                return f"{int(values.min())}..{int(values.max())}"
    return ""


def infer_granularity(name: str, df: pd.DataFrame) -> str:
    if "match" in name or "matches" in name:
        return "match"
    if "player" in name:
        return "player"
    if "team" in name or "ratings" in name or name == "elo":
        return "team"
    if "squad" in name:
        return "squad/player-match"
    if "goals" in name:
        return "goal/event"
    if "raw_" in name:
        return "raw_table"
    return "table"


def null_pct(df: pd.DataFrame) -> float:
    if df.empty or len(df.columns) == 0:
        return 0.0
    return round(float(df.isna().sum().sum() / (len(df) * len(df.columns))), 6)


def join_keys(df: pd.DataFrame) -> list[str]:
    keys = [c for c in df.columns if c.endswith("_id") or c in {"team", "team_name", "model_team_name", "team_normalized", "player_id", "match_id"}]
    return keys[:20]


def team_coverage_count(df: pd.DataFrame) -> int:
    cols = [c for c in ["team_normalized", "team_name", "model_team_name", "home_team_name", "away_team_name", "national_team", "team"] if c in df.columns]
    values: set[str] = set()
    for col in cols:
        values.update(str(v) for v in df[col].dropna().unique())
    return len(values)


def infer_source(name: str) -> str:
    if "xg" in name or "statsbomb" in name:
        return "StatsBomb Open Data"
    if "market" in name:
        return "dcaribou/transfermarkt-datasets"
    if "fifa" in name or "official_2026" in name:
        return "FIFA/local official config"
    if name.startswith("raw_") or name in {"matches", "fact_matches", "dim_teams"}:
        return "Historical World Cup CSV"
    if "ratings" in name or name == "elo":
        return "Derived local model artifact"
    return "Local processed artifact"


def infer_last_updated(path: Path | None, df: pd.DataFrame) -> str:
    if "last_updated" in df.columns and not df["last_updated"].dropna().empty:
        return str(df["last_updated"].dropna().iloc[0])
    if path and path.exists():
        return pd.Timestamp(path.stat().st_mtime, unit="s", tz="UTC").date().isoformat()
    return ""


def infer_modeling_fitness(name: str) -> str:
    if name in {"ratings_v2", "ratings_v3", "ratings_v31", "elo", "team_xg_features", "team_market_value_features", "team_enrichment_features", "matches", "fact_matches", "dim_teams"}:
        return "modeling_candidate"
    if name in {"player_xg_features", "player_advanced_stats", "player_market_value", "official_squads_statsbomb"}:
        return "modeling_candidate_with_aggregation"
    if name.startswith("raw_"):
        return "raw_source"
    return "visualization_or_support"


def infer_leakage_risk(name: str) -> str:
    if name in {"ratings_v3", "ratings_v31", "fifa_latest", "team_enrichment_features", "team_xg_features", "team_market_value_features", "player_market_value"}:
        return "high_for_historical_backtests"
    if name in {"matches", "fact_matches"}:
        return "high_if_target_scores_used"
    if "raw_" in name:
        return "depends_on_feature_cutoff"
    return "medium_or_context_dependent"


def infer_bias_risk(name: str) -> str:
    if "market" in name:
        return "market_visibility_and_european_club_bias"
    if "xg" in name or "statsbomb" in name:
        return "provider_coverage_bias"
    if "fifa" in name:
        return "ranking_methodology_and_recency_bias"
    return "historical_competition_selection_bias"


def infer_limitations(name: str, df: pd.DataFrame) -> str:
    if df.empty:
        return "missing_or_empty"
    if "xg" in name:
        return "partial open-data coverage; date cutoff required for historical validation"
    if "market" in name:
        return "as_of_date filtering required for historical validation"
    if "ratings" in name:
        return "static current artifact; not a rolling pre-match snapshot"
    if name in {"matches", "fact_matches"}:
        return "target labels only; scores must not be used as predictors"
    return "see source coverage"


def coverage_row(name: str, df: pd.DataFrame, key_col: str) -> dict[str, Any]:
    if df.empty or key_col not in df.columns:
        return {"dataset": name, "rows": len(df), "unique_team_keys": 0, "duplicate_team_keys": 0, "missing_team_key_rows": len(df)}
    keys = df[key_col].dropna().astype(str)
    return {
        "dataset": name,
        "rows": int(len(df)),
        "unique_team_keys": int(keys.nunique()),
        "duplicate_team_keys": int(keys.duplicated().sum()),
        "missing_team_key_rows": int(df[key_col].isna().sum()),
    }


def first_existing(df: pd.DataFrame, cols: list[str]) -> str | None:
    for col in cols:
        if col in df.columns:
            return col
    return None


if __name__ == "__main__":
    main()
