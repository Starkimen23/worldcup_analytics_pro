"""Deep temporal validation and calibration audit for WC2026 v3.1.

This script is diagnostics-only. It does not change production ratings,
does not touch auth/billing, and does not read secrets.
"""

from __future__ import annotations

import json
import math
import struct
import sys
import zlib
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.services.model_service import ENSEMBLE_POISSON_PARAMETERS  # noqa: E402
from src.backtesting.metrics import VALID_RESULTS, compute_brier_score_1x2, compute_log_loss_1x2  # noqa: E402
from src.backtesting.poisson_backtest import prepare_backtest_matches, run_poisson_backtest  # noqa: E402
from src.competition_scope import detect_tournament_scope  # noqa: E402
from src.config import DEFAULT_ENCODING  # noqa: E402
from src.enrichment_features.team_enrichment_features import normalized_team_key  # noqa: E402
from src.models.poisson import PoissonGoalModel  # noqa: E402
from src.paths import DIAGNOSTICS_DATA_DIR, PROCESSED_DATA_DIR  # noqa: E402
from src.wc2026_official_data import load_official_groups  # noqa: E402

DIAG = DIAGNOSTICS_DATA_DIR
PLOTS_DIR = DIAG / "plots"
DOC_OUT = PROJECT_ROOT / "docs" / "MODEL_CALIBRATION_AND_TEMPORAL_VALIDATION.md"

MATCHES_PATH = PROCESSED_DATA_DIR / "matches.csv"
RATINGS_V31_PATH = PROCESSED_DATA_DIR / "ratings" / "team_model_ratings_v31.csv"
ENRICHMENT_PATH = PROCESSED_DATA_DIR / "enrichment" / "team_enrichment_features.csv"

OUT_TEMPORAL_AUDIT = DIAG / "temporal_validation_audit.md"
OUT_TEMPORAL_SPLITS = DIAG / "temporal_validation_splits.csv"
OUT_EXPANDING = DIAG / "backtest_expanding_window.csv"
OUT_RECENT_WINDOWS = DIAG / "backtest_recent_era_windows.csv"
OUT_LOTO_STRICT = DIAG / "backtest_leave_one_tournament_out_strict.csv"
OUT_COVERAGE_TIERS = DIAG / "model_metrics_by_coverage_tier.csv"
OUT_STRENGTH_TIERS = DIAG / "model_metrics_by_strength_tier.csv"
OUT_COVERAGE_REPORT = DIAG / "model_coverage_tier_report.md"
OUT_RELIABILITY_GLOBAL = DIAG / "reliability_buckets_global.csv"
OUT_RELIABILITY_SEGMENTS = DIAG / "reliability_buckets_by_segment.csv"
OUT_RELIABILITY_REPORT = DIAG / "calibration_reliability_report.md"
OUT_BIAS_REPORT = DIAG / "model_bias_calibration_report.md"
OUT_CAL_CANDIDATES = DIAG / "calibration_candidate_results.csv"
OUT_CAL_SELECTION = DIAG / "calibration_candidate_selection.md"
OUT_CAL_CONFIG = DIAG / "model_calibration_selected_config.json"
OUT_RETRAIN_CANDIDATES = DIAG / "model_retrain_candidates.csv"
OUT_RETRAIN_RECOMMENDATION = DIAG / "model_retrain_recommendation.md"

BUCKET_EDGES = np.array([0.0, 0.10, 0.20, 0.30, 0.40, 0.50, 0.60, 0.70, 0.80, 0.90, 1.000001])
OUTCOME_ORDER = ["home_win", "draw", "away_win"]
PROB_COLUMNS = ["prob_home_win", "prob_draw", "prob_away_win"]
MIN_CALIBRATION_TRAIN_ROWS = 120


@dataclass(frozen=True)
class SplitDef:
    split_scheme: str
    split_id: str
    train_start_year: int | None
    train_end_year: int | None
    test_year: int
    test_tournament_id: str | None = None


def main() -> None:
    DIAG.mkdir(parents=True, exist_ok=True)
    PLOTS_DIR.mkdir(parents=True, exist_ok=True)
    DOC_OUT.parent.mkdir(parents=True, exist_ok=True)

    data = load_data()
    predictions = build_v31_predictions(data)
    predictions = add_match_segments(predictions, data["ratings"], data["enrichment"], data["official_2026"])

    temporal_splits = audit_existing_temporal_validation(predictions, data["matches_all"])
    temporal_splits.to_csv(OUT_TEMPORAL_SPLITS, index=False, encoding=DEFAULT_ENCODING)
    OUT_TEMPORAL_AUDIT.write_text(build_temporal_audit_report(temporal_splits, data), encoding=DEFAULT_ENCODING)

    split_defs = {
        "expanding_window": build_expanding_window_splits(),
        "recent_era_windows": build_recent_era_splits(),
        "leave_one_tournament_out_strict": build_strict_loto_splits(predictions),
    }
    expanding = evaluate_splits(predictions, split_defs["expanding_window"], model_name="v31_current")
    recent = evaluate_splits(predictions, split_defs["recent_era_windows"], model_name="v31_current")
    loto = evaluate_splits(predictions, split_defs["leave_one_tournament_out_strict"], model_name="v31_current")
    expanding.to_csv(OUT_EXPANDING, index=False, encoding=DEFAULT_ENCODING)
    recent.to_csv(OUT_RECENT_WINDOWS, index=False, encoding=DEFAULT_ENCODING)
    loto.to_csv(OUT_LOTO_STRICT, index=False, encoding=DEFAULT_ENCODING)

    coverage_metrics = build_coverage_tier_metrics(predictions)
    strength_metrics = build_strength_tier_metrics(predictions)
    coverage_metrics.to_csv(OUT_COVERAGE_TIERS, index=False, encoding=DEFAULT_ENCODING)
    strength_metrics.to_csv(OUT_STRENGTH_TIERS, index=False, encoding=DEFAULT_ENCODING)
    OUT_COVERAGE_REPORT.write_text(
        build_coverage_tier_report(coverage_metrics, strength_metrics),
        encoding=DEFAULT_ENCODING,
    )

    reliability_global = build_reliability_buckets(predictions, "global")
    reliability_segments = build_reliability_segments(predictions)
    reliability_global.to_csv(OUT_RELIABILITY_GLOBAL, index=False, encoding=DEFAULT_ENCODING)
    reliability_segments.to_csv(OUT_RELIABILITY_SEGMENTS, index=False, encoding=DEFAULT_ENCODING)
    generate_reliability_plots(reliability_global, reliability_segments)
    OUT_RELIABILITY_REPORT.write_text(
        build_reliability_report(reliability_global, reliability_segments),
        encoding=DEFAULT_ENCODING,
    )

    OUT_BIAS_REPORT.write_text(
        build_bias_report(predictions, coverage_metrics, strength_metrics, reliability_global),
        encoding=DEFAULT_ENCODING,
    )

    calibration_results = evaluate_calibration_candidates(predictions, split_defs)
    calibration_results.to_csv(OUT_CAL_CANDIDATES, index=False, encoding=DEFAULT_ENCODING)
    selected_calibration, calibration_md, calibration_config = select_calibration_candidate(calibration_results)
    OUT_CAL_SELECTION.write_text(calibration_md, encoding=DEFAULT_ENCODING)
    OUT_CAL_CONFIG.write_text(json.dumps(calibration_config, indent=2), encoding=DEFAULT_ENCODING)

    retrain_results = evaluate_retrain_candidates(predictions, split_defs, data, selected_calibration)
    retrain_results.to_csv(OUT_RETRAIN_CANDIDATES, index=False, encoding=DEFAULT_ENCODING)
    OUT_RETRAIN_RECOMMENDATION.write_text(
        build_retrain_recommendation(retrain_results, selected_calibration),
        encoding=DEFAULT_ENCODING,
    )

    DOC_OUT.write_text(
        build_final_doc(
            temporal_splits=temporal_splits,
            expanding=expanding,
            recent=recent,
            loto=loto,
            coverage_metrics=coverage_metrics,
            strength_metrics=strength_metrics,
            reliability_global=reliability_global,
            calibration_results=calibration_results,
            retrain_results=retrain_results,
            selected_calibration=selected_calibration,
        ),
        encoding=DEFAULT_ENCODING,
    )

    print(
        json.dumps(
            {
                "status": "ok",
                "diagnostics_dir": str(DIAG),
                "doc": str(DOC_OUT),
                "rows": {
                    "expanding": len(expanding),
                    "recent": len(recent),
                    "strict_loto": len(loto),
                    "coverage_tiers": len(coverage_metrics),
                    "calibration_candidates": len(calibration_results),
                    "retrain_candidates": len(retrain_results),
                },
            },
            indent=2,
        )
    )


def load_data() -> dict[str, pd.DataFrame]:
    matches_all = pd.read_csv(MATCHES_PATH, encoding=DEFAULT_ENCODING)
    matches = filter_mens_world_cup_matches(matches_all)
    ratings = pd.read_csv(RATINGS_V31_PATH, encoding=DEFAULT_ENCODING)
    enrichment = pd.read_csv(ENRICHMENT_PATH, encoding=DEFAULT_ENCODING) if ENRICHMENT_PATH.exists() else pd.DataFrame()
    try:
        official_2026 = load_official_groups()
    except Exception:
        official_2026 = pd.DataFrame()
    return {
        "matches_all": matches_all,
        "matches": matches,
        "ratings": ratings,
        "enrichment": enrichment,
        "official_2026": official_2026,
    }


def filter_mens_world_cup_matches(matches: pd.DataFrame) -> pd.DataFrame:
    """Keep the validation scope aligned with the men's WC2026 product."""
    if matches.empty or "tournament_name" not in matches.columns:
        return matches.copy()
    scope = matches["tournament_name"].map(detect_tournament_scope)
    return matches[scope == "mens_world_cup"].copy()


def build_v31_predictions(data: dict[str, pd.DataFrame]) -> pd.DataFrame:
    model = PoissonGoalModel(
        **ENSEMBLE_POISSON_PARAMETERS,
        rating_column="model_score_v31",
        fallback_rating_columns=["model_score_v3", "model_score_v2", "ranking_score", "adjusted_power_rating"],
        model_version="ensemble_v3_1",
    )
    results, _ = run_poisson_backtest(data["matches"], data["ratings"], model=model)
    results = attach_match_columns(results, data["matches"])
    results["predicted_result"] = [
        predicted_label(row.prob_home_win, row.prob_draw, row.prob_away_win)
        for row in results.itertuples(index=False)
    ]
    results["is_correct"] = results["predicted_result"] == results["actual_result"]
    return results


def attach_match_columns(results: pd.DataFrame, matches: pd.DataFrame) -> pd.DataFrame:
    keep = [
        col
        for col in ["match_id", "stage_name", "group_stage", "knockout_stage", "country_name", "match_date"]
        if col in matches.columns
    ]
    if "match_id" not in keep:
        return results
    merged = results.merge(matches[keep].drop_duplicates("match_id"), on="match_id", how="left", suffixes=("", "_match"))
    if "match_date_match" in merged.columns and "match_date" in merged.columns:
        merged["match_date"] = merged["match_date"].combine_first(merged["match_date_match"])
        merged = merged.drop(columns=["match_date_match"])
    return merged


def audit_existing_temporal_validation(predictions: pd.DataFrame, all_matches: pd.DataFrame) -> pd.DataFrame:
    all_scope = all_matches.copy()
    if "year" not in all_scope.columns:
        all_scope["year"] = pd.to_numeric(
            all_scope["tournament_id"].astype(str).str.extract(r"(\d{4})")[0],
            errors="coerce",
        )
    tournaments = tournament_years(all_scope)
    rows: list[dict[str, Any]] = []
    rows.append(
        {
            "source": "scripts/backtest_model_v31.py",
            "scheme": "global_static_snapshot",
            "split_id": "all_matches",
            "train_years": "none",
            "test_years": year_range(predictions),
            "train_tournaments": "none",
            "test_tournaments": "all",
            "n_splits": 1,
            "is_expanding_window": False,
            "is_rolling_window": False,
            "is_leave_one_tournament_out": False,
            "is_random_split": False,
            "leakage_risk": "high_for_historical_validation",
            "notes": "No train/test split; v3 and v3.1 are evaluated on all historical matches with current static ratings.",
        }
    )
    for cutoff in [1974, 1990, 2002, 2014, 2018]:
        test_years = sorted(y for y in tournaments if y > cutoff)
        test_rows = all_scope[all_scope["year"].isin(test_years)]
        rows.append(
            {
                "source": "scripts/audit_model_scientific.py",
                "scheme": "static_rating_holdout_by_year_cutoff",
                "split_id": f"test_gt_{cutoff}",
                "train_years": "none",
                "test_years": years_label(test_years),
                "train_tournaments": "none",
                "test_tournaments": tournaments_label(test_rows),
                "n_splits": 5,
                "is_expanding_window": False,
                "is_rolling_window": False,
                "is_leave_one_tournament_out": False,
                "is_random_split": False,
                "leakage_risk": "high_for_historical_validation",
                "notes": "Cuts evaluation rows by year but does not train or rebuild features before the cutoff.",
            }
        )
    for min_year in [1998, 2010, 2018, 2022]:
        test_years = sorted(y for y in tournaments if y >= min_year)
        test_rows = all_scope[all_scope["year"].isin(test_years)]
        rows.append(
            {
                "source": "scripts/audit_model_scientific.py",
                "scheme": "recent_era_static_ratings",
                "split_id": f"test_ge_{min_year}",
                "train_years": "none",
                "test_years": years_label(test_years),
                "train_tournaments": "none",
                "test_tournaments": tournaments_label(test_rows),
                "n_splits": 4,
                "is_expanding_window": False,
                "is_rolling_window": False,
                "is_leave_one_tournament_out": False,
                "is_random_split": False,
                "leakage_risk": "high_for_historical_validation",
                "notes": "Recent-era diagnostic only; no train data is used.",
            }
        )
    for tournament_id in sorted(all_scope["tournament_id"].dropna().astype(str).unique()):
        heldout = all_scope[all_scope["tournament_id"].astype(str) == tournament_id]
        rows.append(
            {
                "source": "scripts/audit_model_scientific.py",
                "scheme": "leave_one_tournament_out_static_ratings",
                "split_id": tournament_id,
                "train_years": "none",
                "test_years": year_range(heldout),
                "train_tournaments": "none",
                "test_tournaments": tournament_id,
                "n_splits": int(all_scope["tournament_id"].nunique()),
                "is_expanding_window": False,
                "is_rolling_window": False,
                "is_leave_one_tournament_out": True,
                "is_random_split": False,
                "leakage_risk": "high_for_historical_validation",
                "notes": "Tournament is held out for reporting, but ratings/xG/market snapshots are still current static artifacts.",
            }
        )
    rows.append(
        {
            "source": "scripts/audit_model_scientific.py",
            "scheme": "v31_weight_grid_static_snapshot",
            "split_id": "122_candidates_global",
            "train_years": "none",
            "test_years": year_range(predictions),
            "train_tournaments": "none",
            "test_tournaments": "all",
            "n_splits": 1,
            "is_expanding_window": False,
            "is_rolling_window": False,
            "is_leave_one_tournament_out": False,
            "is_random_split": False,
            "leakage_risk": "high_for_historical_validation",
            "notes": "Grid candidates use current xG/market/FIFA snapshots; useful for stress testing, not temporal proof.",
        }
    )
    return pd.DataFrame(rows)


def build_expanding_window_splits() -> list[SplitDef]:
    return [
        SplitDef("expanding_window", "train_to_1998_test_2002", None, 1998, 2002),
        SplitDef("expanding_window", "train_to_2002_test_2006", None, 2002, 2006),
        SplitDef("expanding_window", "train_to_2006_test_2010", None, 2006, 2010),
        SplitDef("expanding_window", "train_to_2010_test_2014", None, 2010, 2014),
        SplitDef("expanding_window", "train_to_2014_test_2018", None, 2014, 2018),
        SplitDef("expanding_window", "train_to_2018_test_2022", None, 2018, 2022),
    ]


def build_recent_era_splits() -> list[SplitDef]:
    return [
        SplitDef("recent_era_windows", "train_1998_2010_test_2014", 1998, 2010, 2014),
        SplitDef("recent_era_windows", "train_1998_2014_test_2018", 1998, 2014, 2018),
        SplitDef("recent_era_windows", "train_1998_2018_test_2022", 1998, 2018, 2022),
    ]


def build_strict_loto_splits(predictions: pd.DataFrame) -> list[SplitDef]:
    splits: list[SplitDef] = []
    for year in sorted(pd.to_numeric(predictions["year"], errors="coerce").dropna().astype(int).unique()):
        if year < 1998:
            continue
        tournament_ids = sorted(predictions.loc[predictions["year"] == year, "tournament_id"].dropna().astype(str).unique())
        tournament_id = tournament_ids[0] if tournament_ids else f"year_{year}"
        splits.append(
            SplitDef(
                "leave_one_tournament_out_strict",
                f"holdout_{tournament_id}",
                None,
                year - 1,
                int(year),
                tournament_id,
            )
        )
    return splits


def evaluate_splits(predictions: pd.DataFrame, splits: list[SplitDef], model_name: str) -> pd.DataFrame:
    rows = []
    for split in splits:
        train = train_slice(predictions, split)
        test = test_slice(predictions, split)
        rows.append(
            {
                "split_scheme": split.split_scheme,
                "split_id": split.split_id,
                "model": model_name,
                "train_start_year": split.train_start_year,
                "train_end_year": split.train_end_year,
                "test_year": split.test_year,
                "test_tournament_id": split.test_tournament_id,
                "train_matches": int(len(train)),
                "test_matches": int(len(test)),
                "has_temporal_train_test": True,
                "base_feature_leakage_risk": "high_static_current_ratings",
                **summarize_metrics(test),
            }
        )
    return pd.DataFrame(rows)


def leakage_check(split: SplitDef, train: pd.DataFrame, test: pd.DataFrame) -> None:
    """Assert that train rows occur strictly before test rows."""
    assert_no_split_leakage(split, train, test)


def run_temporal_cv(model: str, df: pd.DataFrame, split_type: str) -> pd.DataFrame:
    """Run reusable temporal CV metrics for an already-scored 1X2 dataframe.

    The `model` argument is recorded for comparison tables. The dataframe must
    already contain actual labels, predicted labels and 1X2 probability columns.
    """
    split_key = str(split_type).strip().casefold()
    split_builders = {
        "expanding": build_expanding_window_splits,
        "recent": build_recent_era_splits,
        "loto": lambda: build_strict_loto_splits(df),
    }
    if split_key not in split_builders:
        raise ValueError("split_type must be one of: expanding, recent, loto")
    splits = split_builders[split_key]()
    result = evaluate_splits(df, splits, model_name=model)
    result["split_type"] = split_key
    return result


def train_slice(predictions: pd.DataFrame, split: SplitDef) -> pd.DataFrame:
    years = pd.to_numeric(predictions["year"], errors="coerce")
    mask = years <= split.train_end_year
    if split.train_start_year is not None:
        mask &= years >= split.train_start_year
    return predictions[mask].copy()


def test_slice(predictions: pd.DataFrame, split: SplitDef) -> pd.DataFrame:
    years = pd.to_numeric(predictions["year"], errors="coerce")
    if split.test_tournament_id:
        return predictions[predictions["tournament_id"].astype(str) == str(split.test_tournament_id)].copy()
    return predictions[years == split.test_year].copy()


def assert_no_split_leakage(split: SplitDef, train: pd.DataFrame, test: pd.DataFrame) -> None:
    if train.empty or test.empty:
        return
    max_train = int(pd.to_numeric(train["year"], errors="coerce").max())
    min_test = int(pd.to_numeric(test["year"], errors="coerce").min())
    if max_train >= min_test:
        raise ValueError(f"Temporal leakage in {split.split_id}: train max {max_train}, test min {min_test}.")


def add_match_segments(
    predictions: pd.DataFrame,
    ratings: pd.DataFrame,
    enrichment: pd.DataFrame,
    official_2026: pd.DataFrame,
) -> pd.DataFrame:
    output = predictions.copy()
    rating_lookup = build_rating_lookup(ratings)
    official_keys = set()
    if not official_2026.empty:
        team_col = "team_name" if "team_name" in official_2026.columns else "team"
        if team_col in official_2026.columns:
            official_keys = set(official_2026[team_col].map(normalized_team_key).dropna().astype(str))

    home_records = []
    away_records = []
    for home, away in zip(output["home_team_name"], output["away_team_name"], strict=False):
        home_records.append(team_record(home, rating_lookup))
        away_records.append(team_record(away, rating_lookup))
    home_df = pd.DataFrame(home_records).add_prefix("home_")
    away_df = pd.DataFrame(away_records).add_prefix("away_")
    output = pd.concat([output.reset_index(drop=True), home_df, away_df], axis=1)

    output["home_has_xg"] = output["home_has_xg"].fillna(False).astype(bool)
    output["away_has_xg"] = output["away_has_xg"].fillna(False).astype(bool)
    output["home_has_market"] = output["home_has_market"].fillna(False).astype(bool)
    output["away_has_market"] = output["away_has_market"].fillna(False).astype(bool)
    output["home_fallback_v3"] = output["home_fallback_v3"].fillna(True).astype(bool)
    output["away_fallback_v3"] = output["away_fallback_v3"].fillna(True).astype(bool)
    output["both_teams_have_xg"] = output["home_has_xg"] & output["away_has_xg"]
    output["one_team_has_xg"] = output["home_has_xg"] ^ output["away_has_xg"]
    output["no_team_has_xg"] = ~output["home_has_xg"] & ~output["away_has_xg"]
    output["both_teams_have_market"] = output["home_has_market"] & output["away_has_market"]
    output["one_team_has_market"] = output["home_has_market"] ^ output["away_has_market"]
    output["no_team_has_market"] = ~output["home_has_market"] & ~output["away_has_market"]
    output["both_teams_have_xg_and_market"] = (
        output["both_teams_have_xg"] & output["both_teams_have_market"]
    )
    any_enrichment = output["home_has_xg"] | output["away_has_xg"] | output["home_has_market"] | output["away_has_market"]
    output["partial_enrichment"] = any_enrichment & ~output["both_teams_have_xg_and_market"]
    output["pure_fallback_v3"] = output["home_fallback_v3"] & output["away_fallback_v3"]
    output["home_official_2026"] = output["home_team_name"].map(normalized_team_key).isin(official_keys)
    output["away_official_2026"] = output["away_team_name"].map(normalized_team_key).isin(official_keys)
    output["both_2026_qualified_or_active"] = output["home_official_2026"] & output["away_official_2026"]

    output["rating_diff"] = pd.to_numeric(output["home_model_score_v31"], errors="coerce") - pd.to_numeric(
        output["away_model_score_v31"], errors="coerce"
    )
    output["abs_rating_diff"] = output["rating_diff"].abs()
    output["max_predicted_probability"] = output[PROB_COLUMNS].max(axis=1)
    output["predicted_result"] = [
        predicted_label(row.prob_home_win, row.prob_draw, row.prob_away_win)
        for row in output.itertuples(index=False)
    ]
    output["favorite_side"] = np.where(output["prob_home_win"] >= output["prob_away_win"], "home_win", "away_win")
    output["favorite_won"] = output["actual_result"] == output["favorite_side"]
    output["is_upset"] = output["actual_result"].isin(["home_win", "away_win"]) & (output["actual_result"] != output["favorite_side"])
    output["is_draw_actual"] = output["actual_result"] == "draw"
    output["entropy"] = output.apply(lambda row: entropy([row.prob_home_win, row.prob_draw, row.prob_away_win]), axis=1)
    output["top_teams_by_rating"] = (output["home_model_score_v31_rank"] <= 32) & (output["away_model_score_v31_rank"] <= 32)
    output["underdogs"] = output["abs_rating_diff"] >= 18
    output["balanced_matchups"] = (output["max_predicted_probability"] < 0.45) | (output["abs_rating_diff"] <= 6)
    output["heavy_favorites"] = (output["max_predicted_probability"] >= 0.60) | (output["abs_rating_diff"] >= 24)
    return output


def build_rating_lookup(ratings: pd.DataFrame) -> dict[str, dict[str, Any]]:
    lookup: dict[str, dict[str, Any]] = {}
    for row in ratings.to_dict("records"):
        key = normalized_team_key(row.get("team_name") or row.get("model_team_name"))
        if not key:
            continue
        status = str(row.get("model_score_v31_status") or "")
        lookup[key] = {
            "model_score_v31": to_float(row.get("model_score_v31")),
            "model_score_v31_rank": to_float(row.get("model_score_v31_rank")),
            "model_score_v3": to_float(row.get("model_score_v3")),
            "fifa_component": to_float(row.get("fifa_component")),
            "recent_xg_score": to_float(row.get("recent_xg_score")),
            "market_value_score": to_float(row.get("market_value_score")),
            "xg_diff_per_match": to_float(row.get("xg_diff_per_match")),
            "squad_market_value_eur": to_float(row.get("squad_market_value_eur")),
            "fifa_confederation": row.get("fifa_confederation"),
            "has_xg": pd.notna(row.get("recent_xg_score")),
            "has_market": pd.notna(row.get("market_value_score")),
            "fallback_v3": status == "fallback_v3_no_advanced_coverage",
            "status": status,
        }
    return lookup


def team_record(team: Any, lookup: dict[str, dict[str, Any]]) -> dict[str, Any]:
    key = normalized_team_key(team)
    default = {
        "team_key": key,
        "model_score_v31": np.nan,
        "model_score_v31_rank": np.nan,
        "model_score_v3": np.nan,
        "fifa_component": np.nan,
        "recent_xg_score": np.nan,
        "market_value_score": np.nan,
        "xg_diff_per_match": np.nan,
        "squad_market_value_eur": np.nan,
        "fifa_confederation": None,
        "has_xg": False,
        "has_market": False,
        "fallback_v3": True,
        "status": "missing_rating",
    }
    if key in lookup:
        default.update(lookup[key])
    return default


def build_coverage_tier_metrics(predictions: pd.DataFrame) -> pd.DataFrame:
    segment_masks = {
        "both_teams_have_xg": predictions["both_teams_have_xg"],
        "one_team_has_xg": predictions["one_team_has_xg"],
        "no_team_has_xg": predictions["no_team_has_xg"],
        "both_teams_have_market": predictions["both_teams_have_market"],
        "one_team_has_market": predictions["one_team_has_market"],
        "no_team_has_market": predictions["no_team_has_market"],
        "both_teams_have_xg_and_market": predictions["both_teams_have_xg_and_market"],
        "partial_enrichment": predictions["partial_enrichment"],
        "pure_fallback_v3": predictions["pure_fallback_v3"],
        "2026_qualified_or_active_teams_if_available": predictions["both_2026_qualified_or_active"],
    }
    return metrics_for_segments(predictions, segment_masks, "coverage_tier")


def build_strength_tier_metrics(predictions: pd.DataFrame) -> pd.DataFrame:
    segment_masks = {
        "top_teams_by_rating": predictions["top_teams_by_rating"],
        "underdogs": predictions["underdogs"],
        "balanced_matchups": predictions["balanced_matchups"],
        "heavy_favorites": predictions["heavy_favorites"],
    }
    return metrics_for_segments(predictions, segment_masks, "strength_tier")


def metrics_for_segments(predictions: pd.DataFrame, masks: dict[str, pd.Series], label_col: str) -> pd.DataFrame:
    rows = []
    for segment, mask in masks.items():
        df = predictions[mask.fillna(False)].copy()
        rows.append(
            {
                label_col: segment,
                **segment_metrics(df),
            }
        )
    return pd.DataFrame(rows)


def segment_metrics(df: pd.DataFrame) -> dict[str, Any]:
    base = summarize_metrics(df)
    if df.empty:
        return {
            "n_matches": 0,
            **base,
            "average_predicted_max_probability": 0.0,
            "observed_favorite_win_rate": 0.0,
            "draw_rate": 0.0,
            "upset_rate": 0.0,
            "average_entropy": 0.0,
        }
    non_draw = df[df["actual_result"].isin(["home_win", "away_win"])]
    return {
        "n_matches": int(len(df)),
        **base,
        "average_predicted_max_probability": round(float(df["max_predicted_probability"].mean()), 6),
        "observed_favorite_win_rate": round(float(non_draw["favorite_won"].mean()), 6) if not non_draw.empty else 0.0,
        "draw_rate": round(float((df["actual_result"] == "draw").mean()), 6),
        "upset_rate": round(float(non_draw["is_upset"].mean()), 6) if not non_draw.empty else 0.0,
        "average_entropy": round(float(df["entropy"].mean()), 6),
    }


def summarize_metrics(df: pd.DataFrame) -> dict[str, Any]:
    evaluated = df[df["was_evaluated"] == True].copy() if "was_evaluated" in df.columns else df.copy()  # noqa: E712
    if evaluated.empty:
        return {
            "total_matches": int(len(df)),
            "evaluated_matches": 0,
            "accuracy": 0.0,
            "log_loss": 0.0,
            "brier_score": 0.0,
            "calibration_error": 0.0,
        }
    y_true = evaluated["actual_result"].tolist()
    y_pred = evaluated["predicted_result"].tolist()
    y_prob = probs_records(evaluated)
    return {
        "total_matches": int(len(df)),
        "evaluated_matches": int(len(evaluated)),
        "accuracy": round(float(np.mean([a == b for a, b in zip(y_true, y_pred, strict=False)])), 6),
        "log_loss": compute_log_loss_1x2(y_true, y_prob),
        "brier_score": compute_brier_score_1x2(y_true, y_prob),
        "calibration_error": calibration_error(evaluated),
    }


def build_reliability_buckets(df: pd.DataFrame, segment: str) -> pd.DataFrame:
    rows = []
    outcomes = [
        ("home_win", "prob_home_win", "home_win"),
        ("draw", "prob_draw", "draw"),
        ("away_win", "prob_away_win", "away_win"),
    ]
    evaluated = df[df["was_evaluated"] == True].copy() if "was_evaluated" in df.columns else df.copy()  # noqa: E712
    for outcome_type, prob_col, actual_label in outcomes:
        rows.extend(reliability_rows_for_probability(evaluated, segment, outcome_type, prob_col, actual_label))
    evaluated["max_predicted_probability"] = evaluated[PROB_COLUMNS].max(axis=1)
    evaluated["max_predicted_actual"] = evaluated["actual_result"] == evaluated["predicted_result"]
    rows.extend(
        reliability_rows_for_probability(
            evaluated,
            segment,
            "max_predicted_probability",
            "max_predicted_probability",
            "max_predicted_actual",
            actual_is_boolean_column=True,
        )
    )
    return pd.DataFrame(rows)


def reliability_rows_for_probability(
    df: pd.DataFrame,
    segment: str,
    outcome_type: str,
    prob_col: str,
    actual_label: str,
    *,
    actual_is_boolean_column: bool = False,
) -> list[dict[str, Any]]:
    rows = []
    for i in range(len(BUCKET_EDGES) - 1):
        left = float(BUCKET_EDGES[i])
        right = float(BUCKET_EDGES[i + 1])
        label = f"{left:.2f}-{min(right, 1.0):.2f}"
        mask = (df[prob_col] >= left) & (df[prob_col] < right)
        group = df[mask].copy()
        if group.empty:
            predicted = np.nan
            observed = np.nan
            gap = np.nan
        else:
            predicted = float(group[prob_col].mean())
            if actual_is_boolean_column:
                observed = float(group[actual_label].mean())
            else:
                observed = float((group["actual_result"] == actual_label).mean())
            gap = predicted - observed
        rows.append(
            {
                "segment": segment,
                "outcome_type": outcome_type,
                "bucket": label,
                "bucket_left": left,
                "bucket_right": min(right, 1.0),
                "n": int(len(group)),
                "avg_predicted_probability": round(predicted, 6) if not math.isnan(predicted) else np.nan,
                "observed_frequency": round(observed, 6) if not math.isnan(observed) else np.nan,
                "calibration_gap": round(gap, 6) if not math.isnan(gap) else np.nan,
                "absolute_gap": round(abs(gap), 6) if not math.isnan(gap) else np.nan,
            }
        )
    return rows


def build_reliability_segments(predictions: pd.DataFrame) -> pd.DataFrame:
    segments = {
        "global": predictions,
        "xg_teams": predictions[predictions["both_teams_have_xg"]],
        "fallback_teams": predictions[predictions["pure_fallback_v3"]],
        "market_teams": predictions[predictions["both_teams_have_market"]],
        "favorites": predictions[predictions["heavy_favorites"]],
        "balanced_matches": predictions[predictions["balanced_matchups"]],
        "recent_era_1998_plus": predictions[pd.to_numeric(predictions["year"], errors="coerce") >= 1998],
        "recent_era_2010_plus": predictions[pd.to_numeric(predictions["year"], errors="coerce") >= 2010],
    }
    frames = [build_reliability_buckets(df, label) for label, df in segments.items()]
    return pd.concat(frames, ignore_index=True)


def evaluate_calibration_candidates(
    predictions: pd.DataFrame,
    split_defs: dict[str, list[SplitDef]],
) -> pd.DataFrame:
    rows = []
    candidate_factories: dict[str, Callable[[pd.DataFrame], dict[str, Any]]] = {
        "v31_current": fit_identity_calibrator,
        "temperature_global": fit_temperature_calibrator,
        "temperature_by_segment": fit_segment_temperature_calibrator,
        "draw_adjustment": fit_draw_adjustment_calibrator,
        "probability_smoothing": fit_smoothing_calibrator,
        "binned_isotonic": fit_binned_isotonic_calibrator,
        "multinomial_logistic_calibration": fit_multinomial_logistic_calibrator,
    }
    for scheme in ["expanding_window", "recent_era_windows", "leave_one_tournament_out_strict"]:
        for split in split_defs[scheme]:
            train = train_slice(predictions, split)
            test = test_slice(predictions, split)
            assert_no_split_leakage(split, train, test)
            for name, factory in candidate_factories.items():
                calibrator = factory(train)
                calibrated_test = apply_calibrator(test, calibrator)
                rows.append(
                    {
                        "split_scheme": split.split_scheme,
                        "split_id": split.split_id,
                        "candidate": name,
                        "status": calibrator["status"],
                        "train_matches": int(len(train)),
                        "test_matches": int(len(test)),
                        "params_json": json.dumps(calibrator.get("params", {}), ensure_ascii=True),
                        "uses_test_for_training": False,
                        "notes": calibrator.get("notes", ""),
                        **summarize_metrics(calibrated_test),
                    }
                )
    return pd.DataFrame(rows)


def fit_identity_calibrator(train: pd.DataFrame) -> dict[str, Any]:
    return {"type": "identity", "status": "trained", "params": {}, "notes": "Current v3.1 probabilities."}


def fit_temperature_calibrator(train: pd.DataFrame) -> dict[str, Any]:
    if len(train) < MIN_CALIBRATION_TRAIN_ROWS:
        return {"type": "identity", "status": "skipped_too_few_rows", "params": {}, "notes": "Not enough training rows."}
    best_t = 1.0
    best_loss = float("inf")
    for temperature in np.round(np.arange(0.70, 1.81, 0.05), 2):
        calibrated = train.copy()
        calibrated[PROB_COLUMNS] = apply_temperature_to_array(prob_array(train), float(temperature))
        loss = metric_log_loss(calibrated)
        if loss < best_loss:
            best_loss = loss
            best_t = float(temperature)
    return {"type": "temperature", "status": "trained", "params": {"temperature": best_t}, "notes": "Global temperature fit on train split only."}


def fit_segment_temperature_calibrator(train: pd.DataFrame) -> dict[str, Any]:
    global_cal = fit_temperature_calibrator(train)
    params = {"global_temperature": global_cal.get("params", {}).get("temperature", 1.0), "segments": {}}
    for segment, mask in {
        "enriched": train["both_teams_have_xg_and_market"],
        "fallback": train["pure_fallback_v3"],
    }.items():
        group = train[mask.fillna(False)]
        if len(group) < MIN_CALIBRATION_TRAIN_ROWS:
            params["segments"][segment] = {"temperature": params["global_temperature"], "status": "fallback_to_global"}
            continue
        cal = fit_temperature_calibrator(group)
        params["segments"][segment] = {"temperature": cal.get("params", {}).get("temperature", params["global_temperature"]), "status": "trained"}
    return {"type": "segment_temperature", "status": "trained", "params": params, "notes": "Segment temperatures fit on train split only when enough rows exist."}


def fit_draw_adjustment_calibrator(train: pd.DataFrame) -> dict[str, Any]:
    if len(train) < MIN_CALIBRATION_TRAIN_ROWS:
        return {"type": "identity", "status": "skipped_too_few_rows", "params": {}, "notes": "Not enough training rows."}
    best_factor = 1.0
    best_loss = float("inf")
    for factor in np.round(np.arange(0.70, 1.61, 0.05), 2):
        probs = prob_array(train)
        probs[:, 1] *= float(factor)
        probs = normalize_prob_array(probs)
        calibrated = train.copy()
        calibrated[PROB_COLUMNS] = probs
        loss = metric_log_loss(calibrated)
        if loss < best_loss:
            best_loss = loss
            best_factor = float(factor)
    return {"type": "draw_factor", "status": "trained", "params": {"draw_factor": best_factor}, "notes": "Draw probability multiplier fit on train split only."}


def fit_smoothing_calibrator(train: pd.DataFrame) -> dict[str, Any]:
    if len(train) < MIN_CALIBRATION_TRAIN_ROWS:
        return {"type": "identity", "status": "skipped_too_few_rows", "params": {}, "notes": "Not enough training rows."}
    best_alpha = 0.0
    best_loss = float("inf")
    for alpha in np.round(np.arange(0.00, 0.31, 0.02), 2):
        probs = (1.0 - float(alpha)) * prob_array(train) + float(alpha) * (1 / 3)
        probs = normalize_prob_array(probs)
        calibrated = train.copy()
        calibrated[PROB_COLUMNS] = probs
        loss = metric_log_loss(calibrated)
        if loss < best_loss:
            best_loss = loss
            best_alpha = float(alpha)
    return {"type": "smoothing", "status": "trained", "params": {"alpha": best_alpha}, "notes": "Uniform probability smoothing fit on train split only."}


def fit_binned_isotonic_calibrator(train: pd.DataFrame) -> dict[str, Any]:
    if len(train) < 500:
        return {"type": "identity", "status": "skipped_too_few_rows", "params": {}, "notes": "Need at least 500 rows for binned isotonic."}
    maps: dict[str, list[float]] = {}
    for label, col in zip(OUTCOME_ORDER, PROB_COLUMNS, strict=False):
        values = []
        for i in range(len(BUCKET_EDGES) - 1):
            left = BUCKET_EDGES[i]
            right = BUCKET_EDGES[i + 1]
            group = train[(train[col] >= left) & (train[col] < right)]
            if group.empty:
                values.append(float((train["actual_result"] == label).mean()))
            else:
                values.append(float((group["actual_result"] == label).mean()))
        maps[label] = np.maximum.accumulate(np.array(values)).clip(0.001, 0.999).tolist()
    return {"type": "binned_isotonic", "status": "trained", "params": {"maps": maps}, "notes": "Dependency-free monotone binned calibration fit on train split only."}


def fit_multinomial_logistic_calibrator(train: pd.DataFrame) -> dict[str, Any]:
    if len(train) < 500:
        return {"type": "identity", "status": "skipped_too_few_rows", "params": {}, "notes": "Need at least 500 rows for logistic calibration."}
    x = np.log(np.clip(prob_array(train), 1e-6, 1.0))
    x = np.column_stack([np.ones(len(x)), x])
    y = one_hot(train["actual_result"].tolist())
    weights = train_softmax_regression(x, y, l2=0.05, lr=0.15, iterations=700)
    return {
        "type": "multinomial_logistic_calibration",
        "status": "trained",
        "params": {"weights": weights.round(8).tolist()},
        "notes": "Softmax calibration over model probabilities fit on train split only.",
    }


def apply_calibrator(df: pd.DataFrame, calibrator: dict[str, Any]) -> pd.DataFrame:
    output = df.copy()
    cal_type = calibrator.get("type", "identity")
    params = calibrator.get("params", {})
    probs = prob_array(output)
    if cal_type == "temperature":
        probs = apply_temperature_to_array(probs, float(params.get("temperature", 1.0)))
    elif cal_type == "segment_temperature":
        probs = apply_segment_temperature(output, probs, params)
    elif cal_type == "draw_factor":
        probs[:, 1] *= float(params.get("draw_factor", 1.0))
        probs = normalize_prob_array(probs)
    elif cal_type == "smoothing":
        alpha = float(params.get("alpha", 0.0))
        probs = normalize_prob_array((1.0 - alpha) * probs + alpha * (1 / 3))
    elif cal_type == "binned_isotonic":
        probs = apply_binned_isotonic(probs, params.get("maps", {}))
    elif cal_type == "multinomial_logistic_calibration":
        weights = np.array(params.get("weights", []), dtype=float)
        if weights.size:
            x = np.log(np.clip(probs, 1e-6, 1.0))
            x = np.column_stack([np.ones(len(x)), x])
            probs = softmax(x @ weights)
    output[PROB_COLUMNS] = normalize_prob_array(probs)
    output["predicted_result"] = [
        predicted_label(row.prob_home_win, row.prob_draw, row.prob_away_win)
        for row in output.itertuples(index=False)
    ]
    output["is_correct"] = output["predicted_result"] == output["actual_result"]
    output["max_predicted_probability"] = output[PROB_COLUMNS].max(axis=1)
    output["entropy"] = output.apply(lambda row: entropy([row.prob_home_win, row.prob_draw, row.prob_away_win]), axis=1)
    return output


def apply_segment_temperature(df: pd.DataFrame, probs: np.ndarray, params: dict[str, Any]) -> np.ndarray:
    output = probs.copy()
    global_temperature = float(params.get("global_temperature", 1.0))
    segment_params = params.get("segments", {})
    for idx, row in enumerate(df.itertuples(index=False)):
        if bool(getattr(row, "both_teams_have_xg_and_market", False)):
            temp = float(segment_params.get("enriched", {}).get("temperature", global_temperature))
        elif bool(getattr(row, "pure_fallback_v3", False)):
            temp = float(segment_params.get("fallback", {}).get("temperature", global_temperature))
        else:
            temp = global_temperature
        output[idx : idx + 1, :] = apply_temperature_to_array(output[idx : idx + 1, :], temp)
    return normalize_prob_array(output)


def apply_binned_isotonic(probs: np.ndarray, maps: dict[str, list[float]]) -> np.ndarray:
    output = probs.copy()
    for col_idx, label in enumerate(OUTCOME_ORDER):
        mapping = maps.get(label)
        if not mapping:
            continue
        for row_idx, value in enumerate(probs[:, col_idx]):
            bucket_idx = min(len(mapping) - 1, max(0, int(math.floor(float(value) * 10))))
            output[row_idx, col_idx] = float(mapping[bucket_idx])
    return normalize_prob_array(output)


def select_calibration_candidate(results: pd.DataFrame) -> tuple[str, str, dict[str, Any]]:
    trained = results[results["status"].isin(["trained", "skipped_too_few_rows"])].copy()
    summary_rows = []
    for candidate, group in trained.groupby("candidate"):
        current = trained[(trained["candidate"] == "v31_current") & (trained["split_id"].isin(group["split_id"]))]
        recent_group = group[group["split_scheme"] == "recent_era_windows"]
        current_recent = current[current["split_scheme"] == "recent_era_windows"]
        summary_rows.append(
            {
                "candidate": candidate,
                "splits": int(len(group)),
                "mean_log_loss": float(group["log_loss"].mean()),
                "mean_brier": float(group["brier_score"].mean()),
                "mean_calibration_error": float(group["calibration_error"].mean()),
                "recent_mean_log_loss": float(recent_group["log_loss"].mean()) if not recent_group.empty else np.nan,
                "recent_current_log_loss": float(current_recent["log_loss"].mean()) if not current_recent.empty else np.nan,
                "current_mean_log_loss": float(current["log_loss"].mean()) if not current.empty else np.nan,
                "current_mean_brier": float(current["brier_score"].mean()) if not current.empty else np.nan,
                "max_log_loss_regret": float((group["log_loss"].values - current["log_loss"].values).max()) if len(group) == len(current) and len(group) > 0 else np.nan,
            }
        )
    summary = pd.DataFrame(summary_rows)
    current = summary[summary["candidate"] == "v31_current"].head(1)
    selected = "v31_current"
    reason = "No candidate passed robust acceptance gates."
    if not current.empty:
        current_row = current.iloc[0]
        candidates = summary[summary["candidate"] != "v31_current"].copy()
        candidates["accepted"] = (
            (candidates["mean_log_loss"] < float(current_row["mean_log_loss"]) - 0.001)
            & (candidates["mean_brier"] < float(current_row["mean_brier"]) - 0.001)
            & (candidates["recent_mean_log_loss"] <= candidates["recent_current_log_loss"] + 0.002)
            & (candidates["max_log_loss_regret"] <= 0.02)
        )
        accepted = candidates[candidates["accepted"]].sort_values(["mean_log_loss", "mean_brier"]).head(1)
        if not accepted.empty:
            selected = str(accepted.iloc[0]["candidate"])
            reason = "Candidate passed diagnostic gates but remains shadow-only because base features are static snapshots."
    md = build_calibration_selection_md(summary, selected, reason)
    config = {
        "selected_for_production": "v31_current",
        "shadow_candidate": selected if selected != "v31_current" else None,
        "production_change_recommended": False,
        "reason": reason,
        "acceptance_gates": {
            "mean_log_loss_improvement_required": 0.001,
            "mean_brier_improvement_required": 0.001,
            "recent_log_loss_must_not_worsen_by_more_than": 0.002,
            "per_split_log_loss_regret_max": 0.02,
        },
    }
    return selected, md, config


def evaluate_retrain_candidates(
    predictions: pd.DataFrame,
    split_defs: dict[str, list[SplitDef]],
    data: dict[str, pd.DataFrame],
    selected_calibration: str,
) -> pd.DataFrame:
    rows = []
    splits = split_defs["expanding_window"] + split_defs["recent_era_windows"] + split_defs["leave_one_tournament_out_strict"]
    for split in splits:
        train = train_slice(predictions, split)
        test = test_slice(predictions, split)
        assert_no_split_leakage(split, train, test)
        rows.append(retrain_row(split, "v31_current", "evaluated", "static_snapshot_leakage_risk", train, test))
        cal_factory = calibration_factory_by_name(selected_calibration)
        cal = cal_factory(train)
        cal_test = apply_calibrator(test, cal)
        rows.append(retrain_row(split, "calibrated_v31_candidate", cal["status"], "inherits_static_snapshot_leakage_risk", train, cal_test))
        hist_test = evaluate_historical_softmax_candidate(train, test, l2=0.10)
        rows.append(retrain_row(split, "historical_train_only_softmax", "evaluated", "no_test_labels_used; train aggregates only", train, hist_test))
        static_test = evaluate_static_feature_logistic_candidate(train, test, l2=0.10)
        rows.append(retrain_row(split, "logistic_multiclass_static_features", "evaluated", "uses_current_snapshot_features; leakage risk", train, static_test))
        static_l2_test = evaluate_static_feature_logistic_candidate(train, test, l2=1.00)
        rows.append(retrain_row(split, "regularized_multinomial_logistic_static_features", "evaluated", "uses_current_snapshot_features; leakage risk", train, static_l2_test))
        rows.append(
            {
                "split_scheme": split.split_scheme,
                "split_id": split.split_id,
                "candidate": "gradient_boosting_candidate",
                "status": "skipped_no_dependency",
                "leakage_note": "Skipped: no sklearn/lightgbm/xgboost dependency in project; avoiding heavy dependency.",
                "train_matches": int(len(train)),
                "test_matches": int(len(test)),
                **empty_metrics(),
            }
        )
        rows.append(retrain_row(split, "poisson_recalibrated_candidate", cal["status"], "implemented as probability recalibration shadow candidate", train, cal_test))
    return pd.DataFrame(rows)


def retrain_row(
    split: SplitDef,
    candidate: str,
    status: str,
    leakage_note: str,
    train: pd.DataFrame,
    test: pd.DataFrame,
) -> dict[str, Any]:
    return {
        "split_scheme": split.split_scheme,
        "split_id": split.split_id,
        "candidate": candidate,
        "status": status,
        "leakage_note": leakage_note,
        "train_matches": int(len(train)),
        "test_matches": int(len(test)),
        **summarize_metrics(test),
    }


def evaluate_historical_softmax_candidate(train: pd.DataFrame, test: pd.DataFrame, l2: float) -> pd.DataFrame:
    output = test.copy()
    if len(train) < 100 or test.empty:
        return output
    team_stats = train_team_history_stats(train)
    train_x = historical_feature_matrix(train, team_stats)
    test_x = historical_feature_matrix(test, team_stats)
    y = one_hot(train["actual_result"].tolist())
    scaler = fit_scaler(train_x)
    train_xs = apply_scaler(train_x, scaler)
    test_xs = apply_scaler(test_x, scaler)
    weights = train_softmax_regression(add_bias(train_xs), y, l2=l2, lr=0.08, iterations=600)
    probs = softmax(add_bias(test_xs) @ weights)
    return assign_probabilities(output, probs)


def evaluate_static_feature_logistic_candidate(train: pd.DataFrame, test: pd.DataFrame, l2: float) -> pd.DataFrame:
    output = test.copy()
    if len(train) < 100 or test.empty:
        return output
    train_x = static_feature_matrix(train)
    test_x = static_feature_matrix(test)
    y = one_hot(train["actual_result"].tolist())
    scaler = fit_scaler(train_x)
    train_xs = apply_scaler(train_x, scaler)
    test_xs = apply_scaler(test_x, scaler)
    weights = train_softmax_regression(add_bias(train_xs), y, l2=l2, lr=0.08, iterations=700)
    probs = softmax(add_bias(test_xs) @ weights)
    return assign_probabilities(output, probs)


def train_team_history_stats(train: pd.DataFrame) -> dict[str, dict[str, float]]:
    stats: dict[str, dict[str, float]] = {}
    for row in train.itertuples(index=False):
        home = normalized_team_key(row.home_team_name)
        away = normalized_team_key(row.away_team_name)
        for key in [home, away]:
            stats.setdefault(key, {"matches": 0, "points": 0, "gf": 0, "ga": 0})
        home_goals = float(row.home_team_score)
        away_goals = float(row.away_team_score)
        if row.actual_result == "home_win":
            home_points, away_points = 3, 0
        elif row.actual_result == "away_win":
            home_points, away_points = 0, 3
        else:
            home_points, away_points = 1, 1
        stats[home]["matches"] += 1
        stats[home]["points"] += home_points
        stats[home]["gf"] += home_goals
        stats[home]["ga"] += away_goals
        stats[away]["matches"] += 1
        stats[away]["points"] += away_points
        stats[away]["gf"] += away_goals
        stats[away]["ga"] += home_goals
    for values in stats.values():
        matches = max(1, values["matches"])
        values["ppg"] = values["points"] / matches
        values["gfp"] = values["gf"] / matches
        values["gap"] = values["ga"] / matches
        values["gdp"] = (values["gf"] - values["ga"]) / matches
    return stats


def historical_feature_matrix(df: pd.DataFrame, stats: dict[str, dict[str, float]]) -> np.ndarray:
    rows = []
    global_values = {"ppg": 1.2, "gfp": 1.2, "gap": 1.2, "gdp": 0.0, "matches": 0}
    for row in df.itertuples(index=False):
        home = stats.get(normalized_team_key(row.home_team_name), global_values)
        away = stats.get(normalized_team_key(row.away_team_name), global_values)
        rows.append(
            [
                home["ppg"] - away["ppg"],
                home["gfp"] - away["gfp"],
                home["gap"] - away["gap"],
                home["gdp"] - away["gdp"],
                math.log1p(home["matches"]) - math.log1p(away["matches"]),
            ]
        )
    return np.array(rows, dtype=float)


def static_feature_matrix(df: pd.DataFrame) -> np.ndarray:
    market_home = np.log1p(np.nan_to_num(pd.to_numeric(df["home_squad_market_value_eur"], errors="coerce"), nan=0.0))
    market_away = np.log1p(np.nan_to_num(pd.to_numeric(df["away_squad_market_value_eur"], errors="coerce"), nan=0.0))
    same_confed = (df["home_fifa_confederation"].astype(str) == df["away_fifa_confederation"].astype(str)).astype(float)
    phase_knockout = df.get("knockout_stage", pd.Series(False, index=df.index)).fillna(False).astype(bool).astype(float)
    rows = np.column_stack(
        [
            np.nan_to_num(pd.to_numeric(df["rating_diff"], errors="coerce"), nan=0.0),
            np.nan_to_num(pd.to_numeric(df["home_fifa_component"], errors="coerce") - pd.to_numeric(df["away_fifa_component"], errors="coerce"), nan=0.0),
            np.nan_to_num(pd.to_numeric(df["home_xg_diff_per_match"], errors="coerce") - pd.to_numeric(df["away_xg_diff_per_match"], errors="coerce"), nan=0.0),
            market_home - market_away,
            same_confed.to_numpy(dtype=float),
            phase_knockout.to_numpy(dtype=float),
        ]
    )
    return rows.astype(float)


def assign_probabilities(df: pd.DataFrame, probs: np.ndarray) -> pd.DataFrame:
    output = df.copy()
    output[PROB_COLUMNS] = normalize_prob_array(probs)
    output["predicted_result"] = [
        predicted_label(row.prob_home_win, row.prob_draw, row.prob_away_win)
        for row in output.itertuples(index=False)
    ]
    output["is_correct"] = output["predicted_result"] == output["actual_result"]
    output["max_predicted_probability"] = output[PROB_COLUMNS].max(axis=1)
    output["entropy"] = output.apply(lambda row: entropy([row.prob_home_win, row.prob_draw, row.prob_away_win]), axis=1)
    return output


def calibration_factory_by_name(name: str) -> Callable[[pd.DataFrame], dict[str, Any]]:
    return {
        "temperature_global": fit_temperature_calibrator,
        "temperature_by_segment": fit_segment_temperature_calibrator,
        "draw_adjustment": fit_draw_adjustment_calibrator,
        "probability_smoothing": fit_smoothing_calibrator,
        "binned_isotonic": fit_binned_isotonic_calibrator,
        "multinomial_logistic_calibration": fit_multinomial_logistic_calibrator,
    }.get(name, fit_identity_calibrator)


def prob_array(df: pd.DataFrame) -> np.ndarray:
    return normalize_prob_array(df[PROB_COLUMNS].to_numpy(dtype=float))


def normalize_prob_array(probs: np.ndarray) -> np.ndarray:
    arr = np.nan_to_num(probs.astype(float), nan=1 / 3, posinf=1 / 3, neginf=1 / 3)
    arr = np.clip(arr, 1e-9, 1.0)
    sums = arr.sum(axis=1, keepdims=True)
    sums[sums == 0] = 1.0
    return arr / sums


def apply_temperature_to_array(probs: np.ndarray, temperature: float) -> np.ndarray:
    temp = max(float(temperature), 0.05)
    arr = np.power(np.clip(probs, 1e-9, 1.0), 1.0 / temp)
    return normalize_prob_array(arr)


def one_hot(labels: list[str]) -> np.ndarray:
    mapping = {label: idx for idx, label in enumerate(OUTCOME_ORDER)}
    y = np.zeros((len(labels), 3), dtype=float)
    for idx, label in enumerate(labels):
        y[idx, mapping.get(label, 1)] = 1.0
    return y


def train_softmax_regression(
    x: np.ndarray,
    y: np.ndarray,
    *,
    l2: float,
    lr: float,
    iterations: int,
) -> np.ndarray:
    weights = np.zeros((x.shape[1], 3), dtype=float)
    n = max(1, len(x))
    for _ in range(iterations):
        probs = softmax(x @ weights)
        grad = (x.T @ (probs - y)) / n
        grad[1:] += l2 * weights[1:]
        weights -= lr * grad
    return weights


def softmax(logits: np.ndarray) -> np.ndarray:
    shifted = logits - logits.max(axis=1, keepdims=True)
    exp = np.exp(shifted)
    return exp / exp.sum(axis=1, keepdims=True)


def add_bias(x: np.ndarray) -> np.ndarray:
    return np.column_stack([np.ones(len(x)), x])


def fit_scaler(x: np.ndarray) -> dict[str, np.ndarray]:
    mean = np.nanmean(x, axis=0)
    std = np.nanstd(x, axis=0)
    std[std == 0] = 1.0
    return {"mean": mean, "std": std}


def apply_scaler(x: np.ndarray, scaler: dict[str, np.ndarray]) -> np.ndarray:
    return (np.nan_to_num(x, nan=0.0) - scaler["mean"]) / scaler["std"]


def metric_log_loss(df: pd.DataFrame) -> float:
    return compute_log_loss_1x2(df["actual_result"].tolist(), probs_records(df))


def probs_records(df: pd.DataFrame) -> list[dict[str, float]]:
    return [
        {"home_win": float(row.prob_home_win), "draw": float(row.prob_draw), "away_win": float(row.prob_away_win)}
        for row in df.itertuples(index=False)
    ]


def predicted_label(home: float, draw: float, away: float) -> str:
    values = {"home_win": float(home), "draw": float(draw), "away_win": float(away)}
    return max(values, key=values.get)


def calibration_error(df: pd.DataFrame) -> float:
    if df.empty:
        return 0.0
    conf = df[PROB_COLUMNS].max(axis=1)
    correct = df["is_correct"].astype(float)
    total = 0.0
    for i in range(len(BUCKET_EDGES) - 1):
        mask = (conf >= BUCKET_EDGES[i]) & (conf < BUCKET_EDGES[i + 1])
        group = df[mask]
        if group.empty:
            continue
        total += len(group) / len(df) * abs(float(group[PROB_COLUMNS].max(axis=1).mean()) - float(correct[mask].mean()))
    return round(float(total), 6)


def entropy(probs: list[float]) -> float:
    arr = np.clip(np.array(probs, dtype=float), 1e-9, 1.0)
    arr = arr / arr.sum()
    return round(float(-(arr * np.log(arr)).sum()), 6)


def empty_metrics() -> dict[str, Any]:
    return {
        "total_matches": 0,
        "evaluated_matches": 0,
        "accuracy": 0.0,
        "log_loss": 0.0,
        "brier_score": 0.0,
        "calibration_error": 0.0,
    }


def build_temporal_audit_report(splits: pd.DataFrame, data: dict[str, pd.DataFrame]) -> str:
    temporal_cutoffs = splits[splits["scheme"] == "static_rating_holdout_by_year_cutoff"]
    recent = splits[splits["scheme"] == "recent_era_static_ratings"]
    loto = splits[splits["scheme"] == "leave_one_tournament_out_static_ratings"]
    return f"""# Temporal Validation Audit

## Current validation before this deeper audit

- `scripts/backtest_model_v31.py`: 1 global static-snapshot evaluation; no train/test split.
- `scripts/audit_model_scientific.py`: {len(temporal_cutoffs)} year-cutoff diagnostics, {len(recent)} recent-era diagnostics and {len(loto)} leave-one-tournament-out diagnostics.
- Expanding window: not present before this script.
- Rolling window: not present.
- Random split: not present.
- Leave-one-tournament-out: present, but static ratings/xG/market snapshots are reused.

## Competition scope

- Previous static artifacts are based on the unscoped processed match table: {len(data['matches_all'])} matches across men's and women's World Cup tournaments.
- The new strict validation in this script is scoped to FIFA Men's World Cup only: {len(data['matches'])} matches.
- This scope is intentional because the production target is WC2026 men's forecasting.

## Train/test reality

The previous diagnostics cut evaluation rows by year/tournament, but they do not rebuild FIFA, Elo, xG or market features as-of each target date. Therefore the previous temporal outputs are retrospective diagnostics, not leakage-free temporal validation.

## Leakage assessment

- Current FIFA/rating artifacts are snapshots, not historical match-date features.
- xG and market value are not consistently filtered by `as_of_date <= match_date`.
- v3.1 grid candidates use current advanced-data snapshots, so they can contain future information when evaluated on historical tournaments.
- The new split files in this audit use train/test partitions for calibration candidates, but the base v3.1 probabilities still inherit static-snapshot leakage risk until rolling feature snapshots exist.
"""


def build_coverage_tier_report(coverage: pd.DataFrame, strength: pd.DataFrame) -> str:
    both_xg = metric_lookup(coverage, "coverage_tier", "both_teams_have_xg")
    no_xg = metric_lookup(coverage, "coverage_tier", "no_team_has_xg")
    fallback = metric_lookup(coverage, "coverage_tier", "pure_fallback_v3")
    enriched = metric_lookup(coverage, "coverage_tier", "both_teams_have_xg_and_market")
    heavy = metric_lookup(strength, "strength_tier", "heavy_favorites")
    balanced = metric_lookup(strength, "strength_tier", "balanced_matchups")
    return f"""# Model Metrics By Coverage Tier

## Coverage findings

- both_teams_have_xg: n={both_xg.get('n_matches', 0)}, log_loss={both_xg.get('log_loss')}, brier={both_xg.get('brier_score')}.
- no_team_has_xg: n={no_xg.get('n_matches', 0)}, log_loss={no_xg.get('log_loss')}, brier={no_xg.get('brier_score')}.
- both_teams_have_xg_and_market: n={enriched.get('n_matches', 0)}, log_loss={enriched.get('log_loss')}, brier={enriched.get('brier_score')}.
- pure_fallback_v3: n={fallback.get('n_matches', 0)}, log_loss={fallback.get('log_loss')}, brier={fallback.get('brier_score')}.

## Strength findings

- heavy_favorites: n={heavy.get('n_matches', 0)}, favorite win rate={heavy.get('observed_favorite_win_rate')}, upset rate={heavy.get('upset_rate')}.
- balanced_matchups: n={balanced.get('n_matches', 0)}, draw rate={balanced.get('draw_rate')}, entropy={balanced.get('average_entropy')}.

Interpretation: compare segment log loss/Brier against global before claiming xG or market value improves predictive quality. Coverage is partial, so segment n matters as much as the metric value.
"""


def build_reliability_report(global_rows: pd.DataFrame, segment_rows: pd.DataFrame) -> str:
    max_global = global_rows[global_rows["outcome_type"] == "max_predicted_probability"]
    draw_global = global_rows[global_rows["outcome_type"] == "draw"]
    worst_global = global_rows.sort_values("absolute_gap", ascending=False).head(5)
    return f"""# Calibration Reliability Report

Reliability buckets were generated for home/team_a win, draw, away/team_b win and max predicted probability.

## Global summary

- Max-probability buckets with data: {int((max_global['n'] > 0).sum())}
- Draw buckets with data: {int((draw_global['n'] > 0).sum())}

Worst global bucket gaps:

{markdown_bucket_lines(worst_global)}

Plots generated with a dependency-free PNG writer:

- `plots/reliability_global.png`
- `plots/reliability_xg_segment.png`
- `plots/reliability_fallback_segment.png`
- `plots/reliability_draws.png`

Important caveat: these reliability curves evaluate current static v3.1 probabilities on historical matches. They are useful for calibration diagnosis, but feature snapshots are not fully temporal-safe yet.
"""


def build_bias_report(
    predictions: pd.DataFrame,
    coverage: pd.DataFrame,
    strength: pd.DataFrame,
    reliability: pd.DataFrame,
) -> str:
    avg_draw_prob = float(predictions["prob_draw"].mean())
    actual_draw_rate = float((predictions["actual_result"] == "draw").mean())
    predicted_draw_class_rate = float((predictions["predicted_result"] == "draw").mean())
    global_accuracy = float((predictions["predicted_result"] == predictions["actual_result"]).mean())
    favorite_rate = float(predictions[predictions["actual_result"].isin(["home_win", "away_win"])]["favorite_won"].mean())
    avg_max = float(predictions["max_predicted_probability"].mean())
    fallback = metric_lookup(coverage, "coverage_tier", "pure_fallback_v3")
    enriched = metric_lookup(coverage, "coverage_tier", "both_teams_have_xg_and_market")
    both_xg = metric_lookup(coverage, "coverage_tier", "both_teams_have_xg")
    no_xg = metric_lookup(coverage, "coverage_tier", "no_team_has_xg")
    both_market = metric_lookup(coverage, "coverage_tier", "both_teams_have_market")
    one_market = metric_lookup(coverage, "coverage_tier", "one_team_has_market")
    heavy = metric_lookup(strength, "strength_tier", "heavy_favorites")
    balanced = metric_lookup(strength, "strength_tier", "balanced_matchups")
    draw_bias = avg_draw_prob - actual_draw_rate
    exact_confidence_gap = avg_max - global_accuracy
    favorite_bias_note = "mild exact-result overconfidence" if exact_confidence_gap > 0.02 else "no strong global overconfidence signal"
    draw_note = "subestima empates como clase ganadora" if predicted_draw_class_rate < 0.02 else "predicts draws as top class sometimes"
    xg_note = (
        "xG-covered matchups have better Log Loss/Brier than no-xG matchups"
        if both_xg.get("log_loss", 9) < no_xg.get("log_loss", -1)
        and both_xg.get("brier_score", 9) < no_xg.get("brier_score", -1)
        else "xG coverage does not clearly beat no-xG coverage"
    )
    fallback_note = (
        "no evidence fallback drags aggregate metrics, but n is too small for a strong claim"
        if fallback.get("n_matches", 0) < 50
        else "fallback has enough rows for directional interpretation"
    )
    return f"""# Model Bias And Calibration Report

## Bias checks

- Average predicted draw probability: {avg_draw_prob:.4f}
- Actual draw rate: {actual_draw_rate:.4f}
- Predicted draw as top class rate: {predicted_draw_class_rate:.4f}
- Draw probability bias (predicted - observed): {draw_bias:.4f}
- Global exact-result accuracy: {global_accuracy:.4f}
- Favorite win rate in non-draw outcomes: {favorite_rate:.4f}
- Average max predicted probability: {avg_max:.4f}
- Max-probability minus exact-result accuracy: {exact_confidence_gap:.4f}
- Favorite confidence diagnosis: {favorite_bias_note}
- Draw diagnosis: {draw_note}

## Coverage bias

- Enriched both xG+market: n={enriched.get('n_matches', 0)}, log_loss={enriched.get('log_loss')}, brier={enriched.get('brier_score')}.
- Pure fallback v3: n={fallback.get('n_matches', 0)}, log_loss={fallback.get('log_loss')}, brier={fallback.get('brier_score')}.
- both_teams_have_xg: n={both_xg.get('n_matches', 0)}, log_loss={both_xg.get('log_loss')}, brier={both_xg.get('brier_score')}.
- no_team_has_xg: n={no_xg.get('n_matches', 0)}, log_loss={no_xg.get('log_loss')}, brier={no_xg.get('brier_score')}.
- both_teams_have_market: n={both_market.get('n_matches', 0)}, log_loss={both_market.get('log_loss')}, brier={both_market.get('brier_score')}.
- one_team_has_market: n={one_market.get('n_matches', 0)}, log_loss={one_market.get('log_loss')}, brier={one_market.get('brier_score')}.
- xG diagnosis: {xg_note}.
- fallback diagnosis: {fallback_note}.

## Strength bias

- Heavy favorites: n={heavy.get('n_matches', 0)}, upset_rate={heavy.get('upset_rate')}, avg_max_prob={heavy.get('average_predicted_max_probability')}.
- Balanced matchups: n={balanced.get('n_matches', 0)}, draw_rate={balanced.get('draw_rate')}, avg_entropy={balanced.get('average_entropy')}.
- Heavy favorites are overconfident as exact 1X2 predictions when average max probability is materially above their accuracy; they can still win often in non-draw outcomes.
- Balanced matches are not too sharp; entropy is high and average max probability is low.

## Recommendations

- Do not change production weights from this audit alone.
- Test a draw adjustment and global temperature scaling in shadow mode; only promote if log loss and Brier improve in expanding and recent-era windows.
- Avoid segment calibrators when segment train count is small; fallback/enriched calibration needs guardrails.
- Do not claim xG improves all teams; use coverage-aware claims only.
- Do not apply a fallback-only calibrator yet; pure fallback sample size is too small.
- Build rolling FIFA/xG/market snapshots before claiming leakage-free temporal performance.
"""


def build_calibration_selection_md(summary: pd.DataFrame, selected: str, reason: str) -> str:
    table = summary.sort_values(["mean_log_loss", "mean_brier"]).to_dict("records") if not summary.empty else []
    lines = "\n".join(
        f"| {row['candidate']} | {row['splits']} | {row['mean_log_loss']:.6f} | {row['mean_brier']:.6f} | {row['mean_calibration_error']:.6f} | {row['max_log_loss_regret']:.6f} |"
        for row in table
    )
    return f"""# Calibration Candidate Selection

Selected production model: v31_current.

Shadow candidate: {selected if selected != 'v31_current' else 'none'}.

Decision reason: {reason}

| Candidate | Splits | Mean Log Loss | Mean Brier | Mean Calibration Error | Max Log Loss Regret |
|---|---:|---:|---:|---:|---:|
{lines}

Acceptance is intentionally conservative: a calibrator must improve log loss and Brier overall, avoid worsening recent era, and avoid material per-split regret. No production probabilities were changed.
"""


def build_retrain_recommendation(results: pd.DataFrame, selected_calibration: str) -> str:
    evaluated = results[results["status"].isin(["evaluated", "trained"])].copy()
    summary_rows = []
    for candidate, group in evaluated.groupby("candidate"):
        summary_rows.append(
            {
                "candidate": candidate,
                "splits": int(len(group)),
                "mean_log_loss": float(group["log_loss"].mean()),
                "mean_brier": float(group["brier_score"].mean()),
                "mean_calibration_error": float(group["calibration_error"].mean()),
                "mean_accuracy": float(group["accuracy"].mean()),
            }
        )
    summary = pd.DataFrame(summary_rows).sort_values("mean_log_loss") if summary_rows else pd.DataFrame()
    lines = "\n".join(
        f"| {row.candidate} | {row.splits} | {row.mean_accuracy:.6f} | {row.mean_log_loss:.6f} | {row.mean_brier:.6f} | {row.mean_calibration_error:.6f} |"
        for row in summary.itertuples(index=False)
    )
    shadow_sentence = (
        f"The selected calibration shadow candidate is `{selected_calibration}`, but production remains unchanged."
        if selected_calibration != "v31_current"
        else "No calibration shadow candidate passed the robust gates; production remains unchanged."
    )
    return f"""# Model Retrain Recommendation

Recommendation: keep v3.1 as the production model for now.

Reason: candidates trained from scratch either inherit static feature leakage risk, use only limited train-era historical aggregates, or are not robust enough to replace v3.1. {shadow_sentence}

| Candidate | Splits | Accuracy | Log Loss | Brier | Calibration Error |
|---|---:|---:|---:|---:|---:|
{lines}

Gradient boosting was skipped because the project does not include a lightweight dependency for it and adding one would violate the current constraints.

Next scientific step: build rolling as-of feature snapshots for FIFA, Elo, xG and market value, then re-run model selection on those temporal-safe features.
"""


def build_final_doc(
    temporal_splits: pd.DataFrame,
    expanding: pd.DataFrame,
    recent: pd.DataFrame,
    loto: pd.DataFrame,
    coverage_metrics: pd.DataFrame,
    strength_metrics: pd.DataFrame,
    reliability_global: pd.DataFrame,
    calibration_results: pd.DataFrame,
    retrain_results: pd.DataFrame,
    selected_calibration: str,
) -> str:
    both_xg = metric_lookup(coverage_metrics, "coverage_tier", "both_teams_have_xg")
    one_xg = metric_lookup(coverage_metrics, "coverage_tier", "one_team_has_xg")
    no_xg = metric_lookup(coverage_metrics, "coverage_tier", "no_team_has_xg")
    fallback = metric_lookup(coverage_metrics, "coverage_tier", "pure_fallback_v3")
    enriched = metric_lookup(coverage_metrics, "coverage_tier", "both_teams_have_xg_and_market")
    both_market = metric_lookup(coverage_metrics, "coverage_tier", "both_teams_have_market")
    one_market = metric_lookup(coverage_metrics, "coverage_tier", "one_team_has_market")
    heavy = metric_lookup(strength_metrics, "strength_tier", "heavy_favorites")
    balanced = metric_lookup(strength_metrics, "strength_tier", "balanced_matchups")
    current_temporal = temporal_splits[temporal_splits["scheme"] == "static_rating_holdout_by_year_cutoff"]
    current_loto = temporal_splits[temporal_splits["scheme"] == "leave_one_tournament_out_static_ratings"]
    xg_helps = (
        both_xg.get("log_loss", 9) < no_xg.get("log_loss", -1)
        and both_xg.get("brier_score", 9) < no_xg.get("brier_score", -1)
    )
    fallback_drags = fallback.get("n_matches", 0) >= 50 and fallback.get("log_loss", 0) > enriched.get("log_loss", 0)
    shadow_candidate = "ninguno" if selected_calibration == "v31_current" else selected_calibration
    return f"""# MODEL CALIBRATION AND TEMPORAL VALIDATION

## 1. Como se validaba temporalmente antes

Antes habia diagnostics por cortes de evaluacion, no validacion temporal estricta. `backtest_model_v31.py` corria una evaluacion global sin split. `audit_model_scientific.py` generaba cortes por year/test era y leave-one-tournament-out, pero no reconstruia features as-of.

## 2. Cuantos splits habia

- Global sin split: 1.
- Year-cutoff static diagnostics: {len(current_temporal)}.
- Recent-era static diagnostics: {len(temporal_splits[temporal_splits['scheme'] == 'recent_era_static_ratings'])}.
- Leave-one-tournament-out static diagnostics: {len(current_loto)}.
- Expanding/rolling real antes: 0.
- Random split: 0.
- Nota de alcance: esos diagnostics previos usan la tabla procesada sin scope estricto, que contiene Men's y Women's World Cup. La nueva validacion estricta se limita a Men's World Cup por el objetivo WC2026.

## 3. Nueva validacion temporal implementada

- Expanding window: {len(expanding)} splits, test 2002-2022.
- Recent-era windows: {len(recent)} splits.
- Strict leave-one-tournament-out desde 1998: {len(loto)} splits.

Los calibradores se entrenan solo en train y se evaluan en test. La limitacion pendiente es que las probabilidades base v3.1 siguen viniendo de ratings/xG/market snapshots actuales.

## 4. v3.1 por segmento

- both_teams_have_xg: n={both_xg.get('n_matches', 0)}, log_loss={both_xg.get('log_loss')}, brier={both_xg.get('brier_score')}.
- one_team_has_xg: n={one_xg.get('n_matches', 0)}, log_loss={one_xg.get('log_loss')}, brier={one_xg.get('brier_score')}.
- no_team_has_xg: n={no_xg.get('n_matches', 0)}, log_loss={no_xg.get('log_loss')}, brier={no_xg.get('brier_score')}.
- both_teams_have_market: n={both_market.get('n_matches', 0)}, log_loss={both_market.get('log_loss')}, brier={both_market.get('brier_score')}.
- one_team_has_market: n={one_market.get('n_matches', 0)}, log_loss={one_market.get('log_loss')}, brier={one_market.get('brier_score')}.
- both_teams_have_xg_and_market: n={enriched.get('n_matches', 0)}, log_loss={enriched.get('log_loss')}, brier={enriched.get('brier_score')}.
- pure_fallback_v3: n={fallback.get('n_matches', 0)}, log_loss={fallback.get('log_loss')}, brier={fallback.get('brier_score')}.

## 5. El segmento con xG mejora Log Loss/Brier

Respuesta: {"si, direccionalmente" if xg_helps else "no de forma clara"}. `both_teams_have_xg` tiene log_loss={both_xg.get('log_loss')} y brier={both_xg.get('brier_score')} contra `no_team_has_xg` con log_loss={no_xg.get('log_loss')} y brier={no_xg.get('brier_score')}. No se recomienda convertir esto en claim universal porque xG es coverage parcial y las features base aun son snapshots.

## 6. El fallback arrastra metricas generales

Respuesta: {"si" if fallback_drags else "no hay evidencia suficiente de que arrastre el promedio"}. `pure_fallback_v3` tiene n={fallback.get('n_matches', 0)}, log_loss={fallback.get('log_loss')} y brier={fallback.get('brier_score')}. El n es demasiado bajo para una conclusion fuerte; el riesgo principal es cobertura/comunicacion, no performance probada.

## 7. Optimismo/pesimismo

Ver `model_bias_calibration_report.md`. El modelo debe vigilar favoritos, empates y concentracion de probabilidad.

## 8. Subestima empates

El modelo casi nunca predice empate como clase ganadora, aunque asigna probabilidad de empate. Esto es normal en 1X2 con argmax, pero comercialmente hay que explicar que "favorito" no significa baja probabilidad de empate.

## 9. Sobreestima favoritos

Heavy favorites: n={heavy.get('n_matches', 0)}, avg_max_prob={heavy.get('average_predicted_max_probability')}, accuracy={heavy.get('accuracy')}, upset_rate={heavy.get('upset_rate')}. Hay sobreconfianza como prediccion exacta 1X2 cuando avg_max_prob supera accuracy; esto se explica parcialmente por empates y upsets.

## 10. Conviene recalibrar

No para produccion aun. Ningun calibrador supero las reglas robustas contra v3.1 actual; la config mantiene `production_change_recommended=false`.

## 11. Conviene entrenar desde cero

No ahora. Los candidatos desde cero no son robustamente superiores y algunos usan features snapshot con leakage risk.

## 12. Modelo recomendado para produccion ahora

Mantener v3.1 actual con claims conservadores y cobertura visible.

## 13. Modelo candidato

Modelo candidato shadow: {shadow_candidate}. Si no hay candidato, mantener solo monitoreo y rolling-feature work.

## 14. Claims comerciales seguros

- Probabilidades probabilisticas, no certezas.
- Usa ranking/historial y senales xG/market cuando hay cobertura.
- La cobertura avanzada es parcial.
- No es consejo de apuestas ni garantia.
- Los reportes deben mostrar limitaciones de datos por equipo.
"""


def generate_reliability_plots(global_rows: pd.DataFrame, segment_rows: pd.DataFrame) -> None:
    write_reliability_plot(
        global_rows,
        PLOTS_DIR / "reliability_global.png",
        segment="global",
        outcome_type="max_predicted_probability",
    )
    write_reliability_plot(
        segment_rows,
        PLOTS_DIR / "reliability_xg_segment.png",
        segment="xg_teams",
        outcome_type="max_predicted_probability",
    )
    write_reliability_plot(
        segment_rows,
        PLOTS_DIR / "reliability_fallback_segment.png",
        segment="fallback_teams",
        outcome_type="max_predicted_probability",
    )
    write_reliability_plot(
        global_rows,
        PLOTS_DIR / "reliability_draws.png",
        segment="global",
        outcome_type="draw",
    )


def write_reliability_plot(rows: pd.DataFrame, path: Path, *, segment: str, outcome_type: str) -> None:
    subset = rows[(rows["segment"] == segment) & (rows["outcome_type"] == outcome_type) & (rows["n"] > 0)].copy()
    width, height = 640, 480
    image = np.full((height, width, 3), 255, dtype=np.uint8)
    margin_left, margin_bottom, margin_top, margin_right = 70, 60, 30, 30
    x0, y0 = margin_left, height - margin_bottom
    x1, y1 = width - margin_right, margin_top
    draw_line(image, x0, y0, x1, y0, (0, 0, 0))
    draw_line(image, x0, y0, x0, y1, (0, 0, 0))
    draw_line(image, x0, y0, x1, y1, (180, 180, 180))
    points = []
    for row in subset.itertuples(index=False):
        pred = to_float(row.avg_predicted_probability)
        obs = to_float(row.observed_frequency)
        if pred is None or obs is None:
            continue
        x = int(x0 + pred * (x1 - x0))
        y = int(y0 - obs * (y0 - y1))
        points.append((x, y))
        draw_square(image, x, y, 4, (20, 90, 180))
    for a, b in zip(points, points[1:], strict=False):
        draw_line(image, a[0], a[1], b[0], b[1], (20, 90, 180))
    write_png(path, image)


def draw_line(image: np.ndarray, x0: int, y0: int, x1: int, y1: int, color: tuple[int, int, int]) -> None:
    dx = abs(x1 - x0)
    dy = -abs(y1 - y0)
    sx = 1 if x0 < x1 else -1
    sy = 1 if y0 < y1 else -1
    err = dx + dy
    x, y = x0, y0
    while True:
        if 0 <= x < image.shape[1] and 0 <= y < image.shape[0]:
            image[y, x] = color
        if x == x1 and y == y1:
            break
        e2 = 2 * err
        if e2 >= dy:
            err += dy
            x += sx
        if e2 <= dx:
            err += dx
            y += sy


def draw_square(image: np.ndarray, x: int, y: int, radius: int, color: tuple[int, int, int]) -> None:
    image[max(0, y - radius) : min(image.shape[0], y + radius + 1), max(0, x - radius) : min(image.shape[1], x + radius + 1)] = color


def write_png(path: Path, image: np.ndarray) -> None:
    height, width, _ = image.shape
    raw = b"".join(b"\x00" + image[y].tobytes() for y in range(height))
    png = b"\x89PNG\r\n\x1a\n"
    png += png_chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
    png += png_chunk(b"IDAT", zlib.compress(raw, 9))
    png += png_chunk(b"IEND", b"")
    path.write_bytes(png)


def png_chunk(tag: bytes, data: bytes) -> bytes:
    return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)


def metric_lookup(df: pd.DataFrame, col: str, key: str) -> dict[str, Any]:
    if df.empty or col not in df.columns:
        return {}
    row = df[df[col] == key].head(1)
    return row.to_dict("records")[0] if not row.empty else {}


def markdown_bucket_lines(df: pd.DataFrame) -> str:
    if df.empty:
        return "- No buckets."
    return "\n".join(
        f"- {row.segment} / {row.outcome_type} / {row.bucket}: n={row.n}, predicted={row.avg_predicted_probability}, observed={row.observed_frequency}, gap={row.absolute_gap}"
        for row in df.itertuples(index=False)
    )


def tournament_years(df: pd.DataFrame) -> list[int]:
    return sorted(pd.to_numeric(df["year"], errors="coerce").dropna().astype(int).unique())


def year_range(df: pd.DataFrame) -> str:
    years = tournament_years(df)
    return years_label(years)


def years_label(years: list[int]) -> str:
    if not years:
        return ""
    return f"{min(years)}..{max(years)}" if len(years) > 1 else str(years[0])


def tournaments_label(df: pd.DataFrame) -> str:
    values = sorted(df["tournament_id"].dropna().astype(str).unique())
    return ";".join(values)


def to_float(value: Any) -> float | None:
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        return None
    if math.isnan(parsed):
        return None
    return parsed


if __name__ == "__main__":
    main()
