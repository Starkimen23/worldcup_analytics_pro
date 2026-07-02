"""Generate a deterministic daily v4 pipeline report.

The report intentionally separates data/features, calibration/backtest evidence,
and model promotion. Daily refreshes may produce candidate metrics, but this
script never promotes a model.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
V4_SCRIPT_DIR = PROJECT_ROOT / "scripts" / "v4"
if str(V4_SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(V4_SCRIPT_DIR))

from common import DEFAULT_ENCODING, DIAGNOSTICS_V4_DIR, PROCESSED_V4_DIR, rel  # noqa: E402

DYNAMIC_ELO_SUMMARY_PATH = DIAGNOSTICS_V4_DIR / "dynamic_elo_update_summary.json"
FEATURES_SUMMARY_PATH = DIAGNOSTICS_V4_DIR / "match_features_update_summary.json"
RESULT_CHANGE_AUDIT_PATH = DIAGNOSTICS_V4_DIR / "international_results_change_audit.csv"
MODEL_COMPARISON_PATH = DIAGNOSTICS_V4_DIR / "v4_model_comparison.csv"
TEMPORAL_BACKTEST_PATH = DIAGNOSTICS_V4_DIR / "v4_temporal_backtest.csv"
V41_METRICS_PATH = DIAGNOSTICS_V4_DIR / "v4_1_weighted_softmax_metrics.csv"
V41_ACCEPTANCE_PATH = DIAGNOSTICS_V4_DIR / "v4_1_weighted_softmax_acceptance.csv"
MODEL_CALIBRATION_SUMMARY_PATH = DIAGNOSTICS_V4_DIR / "daily_model_calibration_summary.json"

MATCHES_PATH = PROCESSED_V4_DIR / "international_matches_clean.csv"
ELO_PATH = PROCESSED_V4_DIR / "team_dynamic_elo_asof.csv"
CURRENT_ELO_PATH = PROCESSED_V4_DIR / "team_current_elo.csv"
FEATURE_STORE_PATH = PROCESSED_V4_DIR / "match_feature_store_asof.csv"
REPORT_JSON_PATH = DIAGNOSTICS_V4_DIR / "daily_pipeline_report.json"
REPORT_MD_PATH = DIAGNOSTICS_V4_DIR / "daily_pipeline_report.md"
SNAPSHOT_DIR = PROCESSED_V4_DIR / "snapshots"

DEFAULT_THRESHOLDS = {
    "max_match_row_delta_warning": 100,
    "max_feature_row_delta_warning": 1000,
    "max_feature_changed_rows_warning": 5000,
    "max_new_matches_review": 50,
    "max_backfill_matches_review": 25,
    "max_result_corrections_review": 0,
    "feature_numeric_tolerance": 0.001,
}

FEATURE_IDENTITY_COLUMNS = ["match_date", "home_team", "away_team", "home_score", "away_score"]
FEATURE_TARGET_COLUMNS = {"result"}
SERVED_PREDICTIVE_FEATURE_COLUMNS = {
    "elo_pre_home",
    "elo_pre_away",
    "elo_diff_pre",
    "last_10_points_home",
    "last_10_points_away",
    "goal_diff_last_10_home",
    "goal_diff_last_10_away",
    "average_opponent_elo_last_10_home",
    "average_opponent_elo_last_10_away",
    "days_since_last_match_home",
    "days_since_last_match_away",
    "neutral",
    "match_importance",
}
CONTEXT_FEATURE_COLUMNS = {
    "fifa_current_rank_home",
    "fifa_current_rank_away",
    "fifa_rank_asof_home",
    "fifa_rank_asof_away",
    "fifa_points_asof_home",
    "fifa_points_asof_away",
    "fifa_ranking_date_home",
    "fifa_ranking_date_away",
    "squad_market_value_home",
    "squad_market_value_away",
    "top5_value_share_home",
    "top5_value_share_away",
}
METADATA_FEATURE_COLUMNS = {
    "match_id",
    "source",
    "fifa_feature_status",
    "market_feature_status",
    "context_feature_status",
    "leakage_safe_core_features_available",
    "leakage_safe_feature",
    "current_snapshot_feature",
    "forecast_only_feature",
    "missing_feature",
    "updated_at",
    "generated_at",
}


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate daily v4 pipeline report.")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--json-path", type=Path, default=REPORT_JSON_PATH)
    parser.add_argument("--md-path", type=Path, default=REPORT_MD_PATH)
    args = parser.parse_args()

    report = build_report()
    markdown = render_markdown(report)
    if args.dry_run:
        print(json.dumps(report, indent=2, ensure_ascii=True, sort_keys=True))
        print(markdown)
        return
    changed = write_report(report, markdown, args.json_path, args.md_path)
    print(json.dumps({"report_changed": changed, "json": rel(args.json_path), "markdown": rel(args.md_path)}, sort_keys=True))


def build_report() -> dict[str, Any]:
    dynamic_elo = read_json(DYNAMIC_ELO_SUMMARY_PATH)
    feature_summary = read_json(FEATURES_SUMMARY_PATH)
    matches = read_csv_if_exists(MATCHES_PATH)
    feature_store = read_csv_if_exists(FEATURE_STORE_PATH)
    result_audit = read_csv_if_exists(RESULT_CHANGE_AUDIT_PATH)
    snapshot_dir = latest_snapshot_dir()
    previous_matches = read_csv_if_exists(snapshot_dir / MATCHES_PATH.name) if snapshot_dir else pd.DataFrame()
    previous_features = read_csv_if_exists(snapshot_dir / FEATURE_STORE_PATH.name) if snapshot_dir else pd.DataFrame()
    previous_elo = read_csv_if_exists(snapshot_dir / ELO_PATH.name) if snapshot_dir else pd.DataFrame()

    model_comparison = latest_model_comparison()
    temporal_backtest = latest_temporal_backtest()
    v41_metrics = latest_v41_metrics()
    v41_acceptance = v41_acceptance_summary()
    model_calibration = read_json(MODEL_CALIBRATION_SUMMARY_PATH)

    latest_match_date = latest_date(matches, "match_date")
    latest_feature_date = latest_date(feature_store, "match_date")
    governance = build_governance(
        matches=matches,
        previous_matches=previous_matches,
        feature_store=feature_store,
        previous_features=previous_features,
        previous_elo=previous_elo,
        result_audit=result_audit,
        dynamic_elo=dynamic_elo,
        feature_summary=feature_summary,
        snapshot_dir=snapshot_dir,
    )
    promotion = build_promotion(governance, model_calibration, v41_acceptance)
    return {
        "pipeline": "update-v4-data-daily",
        "governance": governance,
        "data_feature_refresh": {
            "matches_rows": int(len(matches)),
            "latest_match_date": latest_match_date,
            "dynamic_elo_rows": csv_row_count(ELO_PATH),
            "current_elo_rows": csv_row_count(CURRENT_ELO_PATH),
            "feature_store_rows": int(len(feature_store)),
            "latest_feature_store_match_date": latest_feature_date,
            "new_matches_processed": dynamic_elo.get("new_matches_processed"),
            "elo_changed": dynamic_elo.get("changed"),
            "features_changed": feature_summary.get("changed"),
            "result_corrections_logged": int(len(result_audit)),
            "latest_result_correction_detected_at": latest_date(result_audit, "detected_at"),
        },
        "calibration_backtest": {
            "daily_model_calibration": model_calibration,
            "v4_model_comparison": model_comparison,
            "v4_temporal_backtest": temporal_backtest,
            "v4_1_weighted_softmax_metrics": v41_metrics,
            "v4_1_acceptance": v41_acceptance,
            "evidence_files": [
                rel(path)
                for path in (
                    MODEL_COMPARISON_PATH,
                    TEMPORAL_BACKTEST_PATH,
                    V41_METRICS_PATH,
                    V41_ACCEPTANCE_PATH,
                    MODEL_CALIBRATION_SUMMARY_PATH,
                )
                if path.exists()
            ],
        },
        "promotion": promotion,
    }


def build_governance(
    *,
    matches: pd.DataFrame,
    previous_matches: pd.DataFrame,
    feature_store: pd.DataFrame,
    previous_features: pd.DataFrame,
    previous_elo: pd.DataFrame,
    result_audit: pd.DataFrame,
    dynamic_elo: dict[str, Any],
    feature_summary: dict[str, Any] | None = None,
    snapshot_dir: Path | None,
) -> dict[str, Any]:
    thresholds = governance_thresholds()
    match_row_delta = int(len(matches) - len(previous_matches)) if not previous_matches.empty else None
    feature_row_delta = int(len(feature_store) - len(previous_features)) if not previous_features.empty else None
    new_matches = new_match_rows(matches, previous_matches)
    previous_elo_date = latest_date(previous_elo, "match_date")
    previous_feature_date = latest_date(previous_features, "match_date")
    feature_change = compare_feature_store(
        feature_store,
        previous_features,
        previous_feature_date=previous_feature_date,
        numeric_tolerance=float(thresholds["feature_numeric_tolerance"]),
    )
    feature_changed_rows = feature_change["feature_store_changed_rows"]
    backfill = backfill_rows(new_matches, previous_elo_date)
    corrections = int(len(result_audit))
    warnings: list[str] = []
    review_reasons: list[str] = []
    review_required = False
    feature_summary = feature_summary or {}
    expected_rebuild_change = bool(
        dynamic_elo.get("reason") == "incremental_backfill_detected"
        or feature_summary.get("rebuilt_form_features")
        or feature_summary.get("rebuilt_match_feature_store")
    )

    if match_row_delta is not None and abs(match_row_delta) > thresholds["max_match_row_delta_warning"]:
        review_required = True
        review_reasons.append("match_row_delta_exceeds_threshold")
        warnings.append(f"match row delta {match_row_delta} exceeds {thresholds['max_match_row_delta_warning']}")
    if feature_row_delta is not None and abs(feature_row_delta) > thresholds["max_feature_row_delta_warning"]:
        review_required = True
        review_reasons.append("feature_store_row_delta_exceeds_threshold")
        warnings.append(f"feature store row delta {feature_row_delta} exceeds {thresholds['max_feature_row_delta_warning']}")
    if feature_changed_rows is not None and feature_changed_rows > thresholds["max_feature_changed_rows_warning"]:
        review_required = True
        review_reasons.append("predictive_feature_changes_exceed_threshold")
        warnings.append(
            f"predictive feature changed rows {feature_changed_rows} exceeds {thresholds['max_feature_changed_rows_warning']}"
        )
    if len(new_matches) > thresholds["max_new_matches_review"]:
        review_required = True
        review_reasons.append("new_matches_exceed_threshold")
        warnings.append(f"new matches {len(new_matches)} exceeds {thresholds['max_new_matches_review']}")
    if len(backfill) > thresholds["max_backfill_matches_review"]:
        review_required = True
        review_reasons.append("backfill_matches_exceed_threshold")
        warnings.append(f"backfill matches {len(backfill)} exceeds {thresholds['max_backfill_matches_review']}")
    if feature_change["feature_store_added_backfill_rows"] > thresholds["max_backfill_matches_review"]:
        review_required = True
        review_reasons.append("feature_added_backfill_rows_exceed_threshold")
        warnings.append(
            "feature-store added backfill rows "
            f"{feature_change['feature_store_added_backfill_rows']} exceeds {thresholds['max_backfill_matches_review']}"
        )
    if corrections > thresholds["max_result_corrections_review"]:
        review_required = True
        review_reasons.append("result_corrections_exceed_threshold")
        warnings.append(f"result corrections {corrections} exceeds {thresholds['max_result_corrections_review']}")
    if feature_change["structural_added_columns"] or feature_change["structural_removed_columns"]:
        review_required = True
        review_reasons.append("feature_store_schema_changed")
        warnings.append("feature store schema changed")
    if feature_change["target_changed_rows"] > 0:
        review_required = True
        review_reasons.append("historical_result_target_changed")
        warnings.append(f"feature-store target rows changed: {feature_change['target_changed_rows']}")

    return {
        "review_required": review_required,
        "review_reasons": review_reasons,
        "warnings": warnings,
        "thresholds": thresholds,
        "snapshot_dir": snapshot_dir.as_posix() if snapshot_dir else None,
        "match_row_delta": match_row_delta,
        "feature_store_row_delta": feature_row_delta,
        "feature_store_changed_rows": feature_changed_rows,
        "feature_store_total_aligned_changed_rows": feature_change["total_aligned_changed_rows"],
        "predictive_feature_changed_rows": feature_change["predictive_feature_changed_rows"],
        "predictive_feature_precision_changed_rows": feature_change["predictive_feature_precision_changed_rows"],
        "predictive_feature_changed_columns": feature_change["predictive_feature_changed_columns"],
        "predictive_feature_precision_columns": feature_change["predictive_feature_precision_columns"],
        "metadata_changed_rows": feature_change["metadata_changed_rows"],
        "metadata_changed_columns": feature_change["metadata_changed_columns"],
        "context_feature_changed_rows": feature_change["context_feature_changed_rows"],
        "target_changed_rows": feature_change["target_changed_rows"],
        "structural_added_columns": feature_change["structural_added_columns"],
        "structural_removed_columns": feature_change["structural_removed_columns"],
        "feature_store_common_rows": feature_change["common_rows"],
        "feature_store_added_rows": feature_change["added_rows"],
        "feature_store_removed_rows": feature_change["removed_rows"],
        "feature_store_added_backfill_rows": feature_change["feature_store_added_backfill_rows"],
        "feature_store_added_min_date": feature_change["added_min_date"],
        "feature_store_added_max_date": feature_change["added_max_date"],
        "feature_store_order_changed": feature_change["order_changed"],
        "feature_store_comparison_mode": feature_change["comparison_mode"],
        "feature_numeric_tolerance": feature_change["numeric_tolerance"],
        "expected_rebuild_change": expected_rebuild_change,
        "feature_store_rebuilt": bool(feature_summary.get("rebuilt_match_feature_store")),
        "form_features_rebuilt": bool(feature_summary.get("rebuilt_form_features")),
        "new_match_count": int(len(new_matches)),
        "new_match_min_date": min_date(new_matches, "match_date"),
        "new_match_max_date": latest_date(new_matches, "match_date"),
        "backfill_match_count": int(len(backfill)),
        "backfill_min_date": min_date(backfill, "match_date"),
        "backfill_max_date": latest_date(backfill, "match_date"),
        "previous_elo_latest_match_date": previous_elo_date,
        "result_correction_count": corrections,
        "dynamic_elo_reason": dynamic_elo.get("reason"),
    }


def build_promotion(
    governance: dict[str, Any],
    model_calibration: dict[str, Any],
    v41_acceptance: dict[str, Any],
) -> dict[str, Any]:
    candidate_generated = bool(model_calibration.get("calibration_ran"))
    accepted = bool(v41_acceptance.get("passed"))
    if not candidate_generated:
        recommendation = "keep_current"
    elif not accepted:
        recommendation = "reject_candidate"
    elif governance.get("review_required") or governance.get("warnings"):
        recommendation = "review_candidate"
    else:
        recommendation = "promotable"
    return {
        "auto_promotion_enabled": False,
        "production_model_changed": False,
        "candidate_generated": candidate_generated,
        "promotion_recommendation": recommendation,
        "active_model_change_requires_explicit_flag": True,
        "decision": "no_auto_promotion_from_daily_data_refresh",
        "notes": (
            "Daily refresh updates data/features and records calibration/backtest evidence. "
            "Model promotion remains a separate gated decision."
        ),
    }


def governance_thresholds() -> dict[str, int | float]:
    thresholds = {}
    env_names = {
        "max_match_row_delta_warning": "DA_MAX_MATCH_ROW_DELTA_WARNING",
        "max_feature_row_delta_warning": "DA_MAX_FEATURE_ROW_DELTA_WARNING",
        "max_feature_changed_rows_warning": "DA_MAX_FEATURE_CHANGED_ROWS_WARNING",
        "max_new_matches_review": "DA_MAX_NEW_MATCHES_REVIEW",
        "max_backfill_matches_review": "DA_MAX_BACKFILL_MATCHES_REVIEW",
        "max_result_corrections_review": "DA_MAX_RESULT_CORRECTIONS_REVIEW",
        "feature_numeric_tolerance": "DA_FEATURE_NUMERIC_TOLERANCE",
    }
    for key, env_name in env_names.items():
        default = DEFAULT_THRESHOLDS[key]
        raw = os.getenv(env_name, str(default))
        thresholds[key] = float(raw) if isinstance(default, float) else int(raw)
    return thresholds


def new_match_rows(matches: pd.DataFrame, previous_matches: pd.DataFrame) -> pd.DataFrame:
    if matches.empty:
        return matches
    if previous_matches.empty or "match_key" not in matches.columns or "match_key" not in previous_matches.columns:
        return matches.iloc[0:0].copy()
    previous_keys = set(previous_matches["match_key"].astype(str))
    return matches[~matches["match_key"].astype(str).isin(previous_keys)].copy()


def backfill_rows(new_matches: pd.DataFrame, previous_elo_date: str | None) -> pd.DataFrame:
    if new_matches.empty or previous_elo_date is None:
        return new_matches.iloc[0:0].copy()
    previous_date = pd.to_datetime(previous_elo_date, errors="coerce")
    if pd.isna(previous_date):
        return new_matches.iloc[0:0].copy()
    dates = pd.to_datetime(new_matches["match_date"], errors="coerce")
    return new_matches[dates <= previous_date].copy()


def changed_row_count(current: pd.DataFrame, previous: pd.DataFrame) -> int | None:
    if current.empty or previous.empty:
        return None
    current_rows = current.apply(lambda row: "|".join(row.map(str)), axis=1).reset_index(drop=True)
    previous_rows = previous.apply(lambda row: "|".join(row.map(str)), axis=1).reset_index(drop=True)
    common = min(len(current_rows), len(previous_rows))
    changed = int((current_rows.iloc[:common] != previous_rows.iloc[:common]).sum())
    changed += abs(len(current_rows) - len(previous_rows))
    return changed


def compare_feature_store(
    current: pd.DataFrame,
    previous: pd.DataFrame,
    *,
    previous_feature_date: str | None,
    numeric_tolerance: float,
) -> dict[str, Any]:
    if current.empty or previous.empty:
        return empty_feature_change_summary(numeric_tolerance)

    added_columns = sorted(set(current.columns) - set(previous.columns))
    removed_columns = sorted(set(previous.columns) - set(current.columns))
    missing_identity = [
        column for column in FEATURE_IDENTITY_COLUMNS if column not in current.columns or column not in previous.columns
    ]
    if missing_identity:
        legacy_changed = changed_row_count(current, previous)
        return {
            **empty_feature_change_summary(numeric_tolerance),
            "comparison_mode": "row_position_fallback",
            "feature_store_changed_rows": legacy_changed,
            "total_aligned_changed_rows": legacy_changed,
            "structural_added_columns": added_columns,
            "structural_removed_columns": removed_columns,
            "missing_identity_columns": missing_identity,
        }

    current_keyed = add_feature_identity(current)
    previous_keyed = add_feature_identity(previous)
    current_index = current_keyed.index
    previous_index = previous_keyed.index
    common_index = current_index.intersection(previous_index)
    added_index = current_index.difference(previous_index)
    removed_index = previous_index.difference(current_index)

    common_set = set(common_index.tolist())
    current_sequence = [key for key in current_index.tolist() if key in common_set]
    previous_sequence = [key for key in previous_index.tolist() if key in common_set]
    order_changed = current_sequence != previous_sequence

    exact_rows_by_category: dict[str, set[tuple[Any, ...]]] = {
        "predictive": set(),
        "context": set(),
        "metadata": set(),
        "target": set(),
        "other": set(),
    }
    meaningful_rows_by_category: dict[str, set[tuple[Any, ...]]] = {
        "predictive": set(),
        "context": set(),
        "target": set(),
        "other": set(),
    }
    precision_rows_by_category: dict[str, set[tuple[Any, ...]]] = {
        "predictive": set(),
        "context": set(),
        "target": set(),
        "other": set(),
    }
    meaningful_columns_by_category: dict[str, dict[str, int]] = {
        "predictive": {},
        "context": {},
        "target": {},
        "other": {},
    }
    precision_columns_by_category: dict[str, dict[str, int]] = {
        "predictive": {},
        "context": {},
        "target": {},
        "other": {},
    }
    exact_columns_by_category: dict[str, dict[str, int]] = {
        "predictive": {},
        "context": {},
        "metadata": {},
        "target": {},
        "other": {},
    }

    comparable_columns = [
        column
        for column in current.columns
        if column in previous.columns and column not in FEATURE_IDENTITY_COLUMNS
    ]
    total_exact_rows: set[tuple[Any, ...]] = set()
    for column in comparable_columns:
        category = feature_column_category(column)
        current_values = current_keyed.loc[common_index, column]
        previous_values = previous_keyed.loc[common_index, column]
        exact_changed, meaningful_changed, precision_changed = feature_column_changes(
            current_values,
            previous_values,
            numeric_tolerance=numeric_tolerance,
        )
        exact_count = int(exact_changed.sum())
        if exact_count:
            exact_keys = set(exact_changed[exact_changed].index.tolist())
            exact_rows_by_category[category].update(exact_keys)
            exact_columns_by_category[category][column] = exact_count
            total_exact_rows.update(exact_keys)
        if category != "metadata":
            meaningful_count = int(meaningful_changed.sum())
            if meaningful_count:
                meaningful_keys = set(meaningful_changed[meaningful_changed].index.tolist())
                meaningful_rows_by_category[category].update(meaningful_keys)
                meaningful_columns_by_category[category][column] = meaningful_count
            precision_count = int(precision_changed.sum())
            if precision_count:
                precision_keys = set(precision_changed[precision_changed].index.tolist())
                precision_rows_by_category[category].update(precision_keys)
                precision_columns_by_category[category][column] = precision_count

    meaningful_rows = set().union(*meaningful_rows_by_category.values())
    predictive_meaningful_rows = meaningful_rows_by_category["predictive"]
    predictive_precision_only_rows = precision_rows_by_category["predictive"] - predictive_meaningful_rows
    added_min_date, added_max_date = min_max_dates_from_index(added_index)
    return {
        "comparison_mode": "identity_aligned",
        "numeric_tolerance": numeric_tolerance,
        "common_rows": int(len(common_index)),
        "added_rows": int(len(added_index)),
        "removed_rows": int(len(removed_index)),
        "added_min_date": added_min_date,
        "added_max_date": added_max_date,
        "feature_store_added_backfill_rows": count_backfill_index_rows(added_index, previous_feature_date),
        "order_changed": bool(order_changed),
        "feature_store_changed_rows": int(len(meaningful_rows)),
        "total_aligned_changed_rows": int(len(total_exact_rows)),
        "predictive_feature_changed_rows": int(len(predictive_meaningful_rows)),
        "predictive_feature_precision_changed_rows": int(len(predictive_precision_only_rows)),
        "metadata_changed_rows": int(len(exact_rows_by_category["metadata"])),
        "context_feature_changed_rows": int(len(meaningful_rows_by_category["context"])),
        "target_changed_rows": int(len(meaningful_rows_by_category["target"])),
        "other_feature_changed_rows": int(len(meaningful_rows_by_category["other"])),
        "predictive_feature_changed_columns": sort_count_dict(meaningful_columns_by_category["predictive"]),
        "predictive_feature_precision_columns": sort_count_dict(precision_columns_by_category["predictive"]),
        "metadata_changed_columns": sort_count_dict(exact_columns_by_category["metadata"]),
        "context_feature_changed_columns": sort_count_dict(meaningful_columns_by_category["context"]),
        "target_changed_columns": sort_count_dict(meaningful_columns_by_category["target"]),
        "other_feature_changed_columns": sort_count_dict(meaningful_columns_by_category["other"]),
        "structural_added_columns": added_columns,
        "structural_removed_columns": removed_columns,
        "missing_identity_columns": [],
    }


def empty_feature_change_summary(numeric_tolerance: float) -> dict[str, Any]:
    return {
        "comparison_mode": "unavailable",
        "numeric_tolerance": numeric_tolerance,
        "common_rows": None,
        "added_rows": None,
        "removed_rows": None,
        "added_min_date": None,
        "added_max_date": None,
        "feature_store_added_backfill_rows": 0,
        "order_changed": False,
        "feature_store_changed_rows": None,
        "total_aligned_changed_rows": None,
        "predictive_feature_changed_rows": 0,
        "predictive_feature_precision_changed_rows": 0,
        "metadata_changed_rows": 0,
        "context_feature_changed_rows": 0,
        "target_changed_rows": 0,
        "other_feature_changed_rows": 0,
        "predictive_feature_changed_columns": {},
        "predictive_feature_precision_columns": {},
        "metadata_changed_columns": {},
        "context_feature_changed_columns": {},
        "target_changed_columns": {},
        "other_feature_changed_columns": {},
        "structural_added_columns": [],
        "structural_removed_columns": [],
        "missing_identity_columns": [],
    }


def add_feature_identity(frame: pd.DataFrame) -> pd.DataFrame:
    keyed = frame.copy()
    keyed["__feature_identity_occurrence"] = keyed.groupby(FEATURE_IDENTITY_COLUMNS, dropna=False).cumcount()
    return keyed.set_index(FEATURE_IDENTITY_COLUMNS + ["__feature_identity_occurrence"])


def feature_column_category(column: str) -> str:
    if column in SERVED_PREDICTIVE_FEATURE_COLUMNS:
        return "predictive"
    if column in CONTEXT_FEATURE_COLUMNS:
        return "context"
    if column in METADATA_FEATURE_COLUMNS:
        return "metadata"
    if column in FEATURE_TARGET_COLUMNS:
        return "target"
    return "other"


def feature_column_changes(
    current_values: pd.Series,
    previous_values: pd.Series,
    *,
    numeric_tolerance: float,
) -> tuple[pd.Series, pd.Series, pd.Series]:
    current_numeric = pd.to_numeric(current_values, errors="coerce")
    previous_numeric = pd.to_numeric(previous_values, errors="coerce")
    numeric_like = current_numeric.notna().any() or previous_numeric.notna().any()
    if numeric_like:
        current_numeric = current_numeric.astype("float64")
        previous_numeric = previous_numeric.astype("float64")
        both_missing = current_numeric.isna() & previous_numeric.isna()
        diff = (current_numeric - previous_numeric).abs()
        exact_changed = ~(both_missing | (diff == 0))
        meaningful_changed = ~(both_missing | (diff <= numeric_tolerance))
        precision_changed = exact_changed & ~meaningful_changed
        return exact_changed, meaningful_changed, precision_changed

    current_text = current_values.fillna("__NA__").astype(str)
    previous_text = previous_values.fillna("__NA__").astype(str)
    exact_changed = current_text != previous_text
    return exact_changed, exact_changed.copy(), pd.Series(False, index=current_values.index)


def min_max_dates_from_index(index: pd.MultiIndex) -> tuple[str | None, str | None]:
    if len(index) == 0 or "match_date" not in index.names:
        return None, None
    dates = pd.to_datetime(index.get_level_values("match_date"), errors="coerce")
    clean = dates.dropna()
    if clean.empty:
        return None, None
    return clean.min().date().isoformat(), clean.max().date().isoformat()


def count_backfill_index_rows(index: pd.MultiIndex, previous_feature_date: str | None) -> int:
    if len(index) == 0 or previous_feature_date is None or "match_date" not in index.names:
        return 0
    cutoff = pd.to_datetime(previous_feature_date, errors="coerce")
    if pd.isna(cutoff):
        return 0
    dates = pd.to_datetime(index.get_level_values("match_date"), errors="coerce")
    return int((dates <= cutoff).sum())


def sort_count_dict(values: dict[str, int]) -> dict[str, int]:
    return dict(sorted(values.items(), key=lambda item: (-item[1], item[0])))


def latest_snapshot_dir() -> Path | None:
    if not SNAPSHOT_DIR.exists():
        return None
    dirs = [path for path in SNAPSHOT_DIR.iterdir() if path.is_dir()]
    if not dirs:
        return None
    return max(dirs, key=lambda path: path.name)


def latest_model_comparison() -> list[dict[str, Any]]:
    frame = read_csv_if_exists(MODEL_COMPARISON_PATH)
    if frame.empty:
        return []
    columns = [
        "model",
        "evaluated_matches",
        "accuracy",
        "log_loss",
        "brier_score",
        "draw_f1",
        "leakage_safe_backtest",
        "production_candidate",
        "decision",
    ]
    existing = [column for column in columns if column in frame.columns]
    return frame[existing].head(5).to_dict("records")


def latest_temporal_backtest() -> list[dict[str, Any]]:
    frame = read_csv_if_exists(TEMPORAL_BACKTEST_PATH)
    if frame.empty:
        return []
    columns = ["model", "segment", "evaluated_matches", "accuracy", "log_loss", "draw_f1"]
    existing = [column for column in columns if column in frame.columns]
    return frame[existing].head(12).to_dict("records")


def latest_v41_metrics() -> list[dict[str, Any]]:
    frame = read_csv_if_exists(V41_METRICS_PATH)
    if frame.empty:
        return []
    columns = ["model", "split", "evaluated_matches", "accuracy", "log_loss", "ece", "draw_f1", "production_candidate", "decision"]
    existing = [column for column in columns if column in frame.columns]
    return frame[existing].to_dict("records")


def v41_acceptance_summary() -> dict[str, Any]:
    frame = read_csv_if_exists(V41_ACCEPTANCE_PATH)
    if frame.empty:
        return {"available": False, "passed": False, "checks": []}
    checks = frame.to_dict("records")
    passed = all(str(row.get("passed")).casefold() == "true" for row in checks)
    return {"available": True, "passed": bool(passed), "checks": checks}


def render_markdown(report: dict[str, Any]) -> str:
    governance = report["governance"]
    refresh = report["data_feature_refresh"]
    calibration = report["calibration_backtest"]
    promotion = report["promotion"]
    lines = [
        "# Daily V4 Pipeline Report",
        "",
        "## Data And Features",
        f"- Matches rows: {refresh['matches_rows']}",
        f"- Latest match date: {refresh['latest_match_date']}",
        f"- New matches processed by Elo: {refresh['new_matches_processed']}",
        f"- Dynamic Elo rows: {refresh['dynamic_elo_rows']}",
        f"- Current Elo rows: {refresh['current_elo_rows']}",
        f"- Feature store rows: {refresh['feature_store_rows']}",
        f"- Latest feature-store match date: {refresh['latest_feature_store_match_date']}",
        f"- Result correction audit rows: {refresh['result_corrections_logged']}",
        "",
        "## Governance",
        f"- Review required: {governance['review_required']}",
        f"- Review reasons: {', '.join(governance['review_reasons']) or 'none'}",
        f"- Match row delta: {governance['match_row_delta']}",
        f"- Feature-store row delta: {governance['feature_store_row_delta']}",
        f"- Feature-store changed rows (material): {governance['feature_store_changed_rows']}",
        f"- Feature-store exact aligned changed rows: {governance['feature_store_total_aligned_changed_rows']}",
        f"- Predictive feature changed rows: {governance['predictive_feature_changed_rows']}",
        f"- Predictive precision-only changed rows: {governance['predictive_feature_precision_changed_rows']}",
        f"- Metadata changed rows: {governance['metadata_changed_rows']}",
        f"- Context/non-served feature changed rows: {governance['context_feature_changed_rows']}",
        f"- Target changed rows: {governance['target_changed_rows']}",
        f"- Structural added columns: {', '.join(governance['structural_added_columns']) or 'none'}",
        f"- Structural removed columns: {', '.join(governance['structural_removed_columns']) or 'none'}",
        f"- Feature-store common/add/remove rows: {governance['feature_store_common_rows']}/"
        f"{governance['feature_store_added_rows']}/{governance['feature_store_removed_rows']}",
        f"- Feature-store added backfill rows: {governance['feature_store_added_backfill_rows']}",
        f"- Feature-store order changed: {governance['feature_store_order_changed']}",
        f"- Expected rebuild change: {governance['expected_rebuild_change']}",
        f"- Feature numeric tolerance: {governance['feature_numeric_tolerance']}",
        f"- Top predictive changed columns: {format_count_dict(governance['predictive_feature_changed_columns'])}",
        f"- Top precision-only columns: {format_count_dict(governance['predictive_feature_precision_columns'])}",
        f"- Top metadata changed columns: {format_count_dict(governance['metadata_changed_columns'])}",
        f"- New match count: {governance['new_match_count']}",
        f"- Backfill match count: {governance['backfill_match_count']}",
        f"- Backfill min date: {governance['backfill_min_date']}",
        f"- Dynamic Elo reason: {governance['dynamic_elo_reason']}",
        f"- Warnings: {', '.join(governance['warnings']) or 'none'}",
        "",
        "## Calibration And Backtest",
        f"- Evidence files: {', '.join(calibration['evidence_files']) or 'none'}",
        f"- Daily calibration ran: {calibration['daily_model_calibration'].get('calibration_ran')}",
        f"- Daily calibration reason: {calibration['daily_model_calibration'].get('reason')}",
        f"- V4.1 acceptance available: {calibration['v4_1_acceptance']['available']}",
        f"- V4.1 acceptance passed: {calibration['v4_1_acceptance']['passed']}",
        "",
        "## Promotion",
        f"- Production model changed: {promotion['production_model_changed']}",
        f"- Candidate generated: {promotion['candidate_generated']}",
        f"- Promotion recommendation: {promotion['promotion_recommendation']}",
        f"- Auto promotion enabled: {promotion['auto_promotion_enabled']}",
        f"- Active model change requires explicit flag: {promotion['active_model_change_requires_explicit_flag']}",
        f"- Notes: {promotion['notes']}",
    ]
    return "\n".join(lines) + "\n"


def format_count_dict(values: dict[str, int], limit: int = 6) -> str:
    if not values:
        return "none"
    items = list(values.items())[:limit]
    suffix = "" if len(values) <= limit else f", +{len(values) - limit} more"
    return ", ".join(f"{key}={value}" for key, value in items) + suffix


def write_report(report: dict[str, Any], markdown: str, json_path: Path, md_path: Path) -> bool:
    json_text = json.dumps(report, indent=2, ensure_ascii=True, sort_keys=True) + "\n"
    changed = write_text_if_changed(json_path, json_text)
    changed = write_text_if_changed(md_path, markdown) or changed
    return changed


def write_text_if_changed(path: Path, text: str) -> bool:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists() and path.read_text(encoding=DEFAULT_ENCODING) == text:
        return False
    path.write_text(text, encoding=DEFAULT_ENCODING)
    return True


def read_json(path: Path) -> dict[str, Any]:
    if not path.exists() or path.stat().st_size == 0:
        return {}
    return json.loads(path.read_text(encoding=DEFAULT_ENCODING))


def read_csv_if_exists(path: Path) -> pd.DataFrame:
    if not path.exists() or path.stat().st_size == 0:
        return pd.DataFrame()
    return pd.read_csv(path, encoding=DEFAULT_ENCODING, low_memory=False)


def csv_row_count(path: Path) -> int:
    return int(len(read_csv_if_exists(path)))


def latest_date(frame: pd.DataFrame, column: str) -> str | None:
    if frame.empty or column not in frame.columns:
        return None
    dates = pd.to_datetime(frame[column], errors="coerce")
    if dates.dropna().empty:
        return None
    return dates.max().date().isoformat()


def min_date(frame: pd.DataFrame, column: str) -> str | None:
    if frame.empty or column not in frame.columns:
        return None
    dates = pd.to_datetime(frame[column], errors="coerce")
    if dates.dropna().empty:
        return None
    return dates.min().date().isoformat()


if __name__ == "__main__":
    main()
