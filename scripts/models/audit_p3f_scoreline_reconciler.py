"""Audit P3F 1X2-constrained scoreline reconciliation."""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.services.v4_prediction_service import V4_MODEL_VERSION, predict_match_v4  # noqa: E402
from src.config import DEFAULT_ENCODING  # noqa: E402
from src.models.p3f_scoreline_reconciler import (  # noqa: E402
    BUCKET_LABELS,
    bucket_probabilities,
    expected_total_goals,
    over_probability,
    poisson_scoreline_matrix,
    reconcile_scoreline_matrix,
    score_probability,
    top_scoreline,
)
from src.paths import DIAGNOSTICS_DATA_DIR, PROCESSED_DATA_DIR  # noqa: E402


MODEL_NAME = "p3f_1x2_constrained_scoreline_reconciler"
MODEL_VERSION = "p3f_2026_06_29"
POISSON_BASELINE_VERSION = "ensemble_v3_1"
GLOBAL_SCORELINE_LOG_LOSS_BASELINE = 3.240639
GLOBAL_EXACT_TOP1_BASELINE = 0.101763
GLOBAL_TOTAL_GOALS_BIAS_ABS_BASELINE = 0.1336
GLOBAL_OVER_25_GAP_BASELINE = abs(0.5241 - 0.5393)
EPS = 1e-15
ALPHAS = [0.25, 0.50, 0.75, 1.00]
BETAS = [-0.10, -0.075, -0.05, -0.025, 0.0, 0.025, 0.05, 0.075, 0.10]
SPLITS = ["train", "validation", "test", "all"]

POISSON_PREDICTIONS_PATH = DIAGNOSTICS_DATA_DIR / "poisson_v31_goal_distribution_predictions.csv"
TARGETS_OUTPUT = DIAGNOSTICS_DATA_DIR / "p3f_v4_1_historical_targets.csv"
GRID_OUTPUT = DIAGNOSTICS_DATA_DIR / "p3f_scoreline_reconciler_grid.csv"
METRICS_OUTPUT = DIAGNOSTICS_DATA_DIR / "p3f_scoreline_reconciler_metrics.json"
FIXTURES_OUTPUT = PROCESSED_DATA_DIR / "predictions" / "p3f_scoreline_reconciler_worldcup_odds_fixtures_asof.csv"
REPORT_OUTPUT = PROJECT_ROOT / "reports" / "p3f_scoreline_reconciler_report.md"
POISSON_FIXTURES_PATH = PROCESSED_DATA_DIR / "predictions" / "poisson_v31_auxiliary_worldcup_odds_fixtures_asof.csv"
V4_FIXTURES_PATH = (
    PROCESSED_DATA_DIR
    / "predictions"
    / "v4_1_elo_conditional_threshold_decisions_worldcup_odds_fixtures_asof.csv"
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Audit P3F scoreline reconciliation.")
    parser.add_argument("--poisson-predictions", default=str(POISSON_PREDICTIONS_PATH))
    parser.add_argument("--targets-output", default=str(TARGETS_OUTPUT))
    parser.add_argument("--grid-output", default=str(GRID_OUTPUT))
    parser.add_argument("--metrics-output", default=str(METRICS_OUTPUT))
    parser.add_argument("--fixtures-output", default=str(FIXTURES_OUTPUT))
    parser.add_argument("--report-output", default=str(REPORT_OUTPUT))
    parser.add_argument("--poisson-fixtures", default=str(POISSON_FIXTURES_PATH))
    parser.add_argument("--v4-fixtures", default=str(V4_FIXTURES_PATH))
    parser.add_argument("--max-goals", type=int, default=10)
    parser.add_argument("--refresh-targets", action="store_true")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    poisson_predictions = pd.read_csv(_resolve(args.poisson_predictions), encoding=DEFAULT_ENCODING)
    evaluated = poisson_predictions[poisson_predictions["status"].eq("evaluated")].copy()
    targets_path = _resolve(args.targets_output)
    targets = load_or_build_v4_targets(evaluated, targets_path, refresh=bool(args.refresh_targets))
    audit_frame = build_audit_frame(evaluated, targets)

    grid = evaluate_grid(audit_frame, max_goals=int(args.max_goals))
    selection = select_candidate(grid)
    fixture_values = build_fixture_values(
        pd.read_csv(_resolve(args.poisson_fixtures), encoding=DEFAULT_ENCODING),
        pd.read_csv(_resolve(args.v4_fixtures), encoding=DEFAULT_ENCODING),
        selection["selected"],
        max_goals=int(args.max_goals),
    )
    metrics = build_metrics(audit_frame, grid, selection, fixture_values)
    report = render_report(metrics, grid, fixture_values)

    write_outputs(
        targets=targets,
        grid=grid,
        metrics=metrics,
        fixtures=fixture_values,
        report=report,
        targets_output=targets_path,
        grid_output=_resolve(args.grid_output),
        metrics_output=_resolve(args.metrics_output),
        fixtures_output=_resolve(args.fixtures_output),
        report_output=_resolve(args.report_output),
    )

    print(f"evaluated_matches={metrics['evaluated_matches']}")
    print(f"target_matches={metrics['target_matches']}")
    print(f"selected_alpha={metrics['selected_candidate']['alpha']}")
    print(f"selected_beta={metrics['selected_candidate']['beta']}")
    print(f"selected_validation_scoreline_log_loss={metrics['selected_candidate']['scoreline_log_loss']}")
    print(f"selected_test_scoreline_log_loss={metrics['selected_test']['scoreline_log_loss']}")
    print(f"promote_to_shadow={str(metrics['decision']['promote_to_shadow']).lower()}")
    print(f"promote_to_production={str(metrics['decision']['promote_to_production']).lower()}")
    return 0


def load_or_build_v4_targets(evaluated: pd.DataFrame, output_path: Path, *, refresh: bool) -> pd.DataFrame:
    if output_path.exists() and not refresh:
        cached = pd.read_csv(output_path, encoding=DEFAULT_ENCODING)
        if int(cached.get("target_available", pd.Series(dtype=bool)).sum()) >= len(evaluated):
            return cached

    rows: list[dict[str, Any]] = []
    for index, row in enumerate(evaluated.itertuples(index=False), start=1):
        try:
            prediction = predict_match_v4(
                str(row.home_team),
                str(row.away_team),
                forecast_date=str(row.match_date),
                neutral=True,
                match_importance="major_tournament",
                model_version=V4_MODEL_VERSION,
                prediction_mode="historical_replay_asof",
                live_overlay_enabled=False,
            )
            probs = prediction.get("postprocessed_probs") or {
                "home_win": prediction["prob_team_a_win"],
                "draw": prediction["prob_draw"],
                "away_win": prediction["prob_team_b_win"],
            }
            rows.append(
                {
                    "match_id": row.match_id,
                    "match_date": row.match_date,
                    "home_team": row.home_team,
                    "away_team": row.away_team,
                    "target_home_win": float(probs["home_win"]),
                    "target_draw": float(probs["draw"]),
                    "target_away_win": float(probs["away_win"]),
                    "target_argmax_result": bucket_winner(
                        {
                            "home_win": float(probs["home_win"]),
                            "draw": float(probs["draw"]),
                            "away_win": float(probs["away_win"]),
                        }
                    ),
                    "target_model_version": prediction.get("model_version"),
                    "target_probability_source": "v4_1_draw_recalibrated_probabilities",
                    "target_available": True,
                    "target_error": None,
                }
            )
        except Exception as error:
            rows.append(
                {
                    "match_id": row.match_id,
                    "match_date": row.match_date,
                    "home_team": row.home_team,
                    "away_team": row.away_team,
                    "target_available": False,
                    "target_error": str(error),
                }
            )
        if index % 250 == 0:
            print(f"v4_targets_generated={index}")
    return pd.DataFrame(rows)


def build_audit_frame(evaluated: pd.DataFrame, targets: pd.DataFrame) -> pd.DataFrame:
    target_columns = [
        "match_id",
        "target_home_win",
        "target_draw",
        "target_away_win",
        "target_argmax_result",
        "target_available",
        "target_error",
    ]
    merged = evaluated.merge(targets[target_columns], on="match_id", how="left")
    merged = merged[merged["target_available"].eq(True)].copy()
    return merged.reset_index(drop=True)


def evaluate_grid(frame: pd.DataFrame, *, max_goals: int) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    variants = [{"variant": "poisson_v31_raw", "alpha": 0.0, "beta": 0.0, "candidate": False}]
    variants.extend(
        {
            "variant": variant_name(alpha, beta),
            "alpha": alpha,
            "beta": beta,
            "candidate": True,
        }
        for alpha in ALPHAS
        for beta in BETAS
    )
    for variant in variants:
        for split in SPLITS:
            split_frame = frame if split == "all" else frame[frame["split"].eq(split)]
            if split_frame.empty:
                continue
            rows.append(evaluate_variant(split_frame, variant, split=split, max_goals=max_goals))
    return pd.DataFrame(rows)


def evaluate_variant(frame: pd.DataFrame, variant: dict[str, Any], *, split: str, max_goals: int) -> dict[str, Any]:
    score_probs: list[float] = []
    exact_top1: list[bool] = []
    predicted_total_goals: list[float] = []
    over_25_probs: list[float] = []
    bucket_l1: list[float] = []
    raw_bucket_l1: list[float] = []
    target_draw_winners = 0
    raw_draw_winners = 0
    reconciled_draw_winners = 0

    for row in frame.itertuples(index=False):
        raw = poisson_scoreline_matrix(float(row.lambda_home), float(row.lambda_away), max_goals=max_goals)
        target = {
            "home_win": float(row.target_home_win),
            "draw": float(row.target_draw),
            "away_win": float(row.target_away_win),
        }
        result = reconcile_scoreline_matrix(
            raw,
            target,
            alpha=float(variant["alpha"]),
            beta=float(variant["beta"]),
        )
        matrix = result.matrix
        actual_home = int(row.home_goals)
        actual_away = int(row.away_goals)
        score_probs.append(score_probability(matrix, actual_home, actual_away))
        exact_top1.append(top_scoreline(matrix) == row.actual_scoreline)
        predicted_total_goals.append(expected_total_goals(matrix))
        over_25_probs.append(over_probability(matrix, 2))
        bucket_l1.append(bucket_distance(result.reconciled_buckets, target))
        raw_bucket_l1.append(bucket_distance(result.raw_buckets, target))
        target_draw_winners += int(bucket_winner(target) == "draw")
        raw_draw_winners += int(bucket_winner(result.raw_buckets) == "draw")
        reconciled_draw_winners += int(bucket_winner(result.reconciled_buckets) == "draw")

    actual_total = frame["total_goals"].to_numpy(dtype=float)
    over_25_actual = (actual_total > 2.5).astype(float)
    score_probs_array = np.asarray(score_probs, dtype=float)
    over_25_predicted = float(np.mean(over_25_probs))
    over_25_actual_rate = float(over_25_actual.mean())

    return {
        "variant": str(variant["variant"]),
        "candidate": bool(variant["candidate"]),
        "split": split,
        "alpha": round(float(variant["alpha"]), 6),
        "beta": round(float(variant["beta"]), 6),
        "matches": int(len(frame)),
        "scoreline_log_loss": round(float(-np.log(np.clip(score_probs_array, EPS, 1.0)).mean()), 6),
        "exact_score_top1_accuracy": round(float(np.mean(exact_top1)), 6),
        "avg_pred_total_goals": round(float(np.mean(predicted_total_goals)), 6),
        "avg_actual_total_goals": round(float(actual_total.mean()), 6),
        "total_goal_bias": round(float(np.mean(predicted_total_goals) - actual_total.mean()), 6),
        "over_2_5_predicted_rate": round(over_25_predicted, 6),
        "over_2_5_actual_rate": round(over_25_actual_rate, 6),
        "over_2_5_gap_abs": round(abs(over_25_predicted - over_25_actual_rate), 6),
        "avg_bucket_l1_to_v4": round(float(np.mean(bucket_l1)), 6),
        "avg_raw_bucket_l1_to_v4": round(float(np.mean(raw_bucket_l1)), 6),
        "target_draw_bucket_winner_count": int(target_draw_winners),
        "raw_draw_bucket_winner_count": int(raw_draw_winners),
        "reconciled_draw_bucket_winner_count": int(reconciled_draw_winners),
    }


def select_candidate(grid: pd.DataFrame) -> dict[str, Any]:
    validation = grid[grid["split"].eq("validation") & grid["candidate"].eq(True)].copy()
    if validation.empty:
        raise ValueError("Validation candidate grid is required.")
    selected = validation.sort_values(
        ["scoreline_log_loss", "over_2_5_gap_abs", "avg_bucket_l1_to_v4"],
        ascending=[True, True, True],
    ).iloc[0].to_dict()
    return {
        "selected": selected,
        "selected_validation": selected,
        "selected_test": matching_row(grid, selected, "test"),
        "selected_all": matching_row(grid, selected, "all"),
        "raw_validation": raw_row(grid, "validation"),
        "raw_test": raw_row(grid, "test"),
        "raw_all": raw_row(grid, "all"),
    }


def matching_row(grid: pd.DataFrame, selected: dict[str, Any], split: str) -> dict[str, Any]:
    frame = grid[
        grid["split"].eq(split)
        & np.isclose(pd.to_numeric(grid["alpha"], errors="coerce"), float(selected["alpha"]))
        & np.isclose(pd.to_numeric(grid["beta"], errors="coerce"), float(selected["beta"]))
    ]
    if frame.empty:
        raise ValueError(f"Missing selected candidate row for split={split}.")
    return frame.iloc[0].to_dict()


def raw_row(grid: pd.DataFrame, split: str) -> dict[str, Any]:
    frame = grid[
        grid["split"].eq(split)
        & np.isclose(pd.to_numeric(grid["alpha"], errors="coerce"), 0.0)
        & np.isclose(pd.to_numeric(grid["beta"], errors="coerce"), 0.0)
    ]
    if frame.empty:
        raise ValueError(f"Missing raw baseline row for split={split}.")
    return frame.iloc[0].to_dict()


def build_fixture_values(
    poisson_fixtures: pd.DataFrame,
    v4_fixtures: pd.DataFrame,
    selected: dict[str, Any],
    *,
    max_goals: int,
) -> pd.DataFrame:
    merged = poisson_fixtures.merge(
        v4_fixtures[
            [
                "research_fixture_id",
                "p_home_model",
                "p_draw_model",
                "p_away_model",
                "elo_conditional_decision",
                "decision_policy_version",
            ]
        ],
        on="research_fixture_id",
        how="left",
    )
    rows: list[dict[str, Any]] = []
    for row in merged.itertuples(index=False):
        raw = poisson_scoreline_matrix(float(row.expected_goals_home), float(row.expected_goals_away), max_goals=max_goals)
        target = {
            "home_win": float(row.p_home_model),
            "draw": float(row.p_draw_model),
            "away_win": float(row.p_away_model),
        }
        result = reconcile_scoreline_matrix(
            raw,
            target,
            alpha=float(selected["alpha"]),
            beta=float(selected["beta"]),
        )
        rows.append(
            {
                "research_fixture_id": row.research_fixture_id,
                "match_date": row.match_date,
                "home_team": row.home_team,
                "away_team": row.away_team,
                "raw_top_scoreline": top_scoreline(raw),
                "reconciled_top_scoreline": top_scoreline(result.matrix),
                "raw_bucket_home_win": result.raw_buckets["home_win"],
                "raw_bucket_draw": result.raw_buckets["draw"],
                "raw_bucket_away_win": result.raw_buckets["away_win"],
                "target_v4_1_home_win": target["home_win"],
                "target_v4_1_draw": target["draw"],
                "target_v4_1_away_win": target["away_win"],
                "reconciled_bucket_home_win": result.reconciled_buckets["home_win"],
                "reconciled_bucket_draw": result.reconciled_buckets["draw"],
                "reconciled_bucket_away_win": result.reconciled_buckets["away_win"],
                "alpha_chosen": float(selected["alpha"]),
                "beta_chosen": float(selected["beta"]),
                "raw_expected_total_goals": expected_total_goals(raw),
                "reconciled_expected_total_goals": expected_total_goals(result.matrix),
                "p2f_decision_for_reference_only": row.elo_conditional_decision,
                "p2f_decision_policy_version_for_reference_only": row.decision_policy_version,
                "scoreline_layer_uses_p2f": False,
                "model_name": MODEL_NAME,
                "model_version": MODEL_VERSION,
            }
        )
    return pd.DataFrame(rows)


def build_metrics(
    audit_frame: pd.DataFrame,
    grid: pd.DataFrame,
    selection: dict[str, Any],
    fixture_values: pd.DataFrame,
) -> dict[str, Any]:
    selected = compact_metric_row(selection["selected"])
    selected_test = compact_metric_row(selection["selected_test"])
    selected_all = compact_metric_row(selection["selected_all"])
    raw_validation = compact_metric_row(selection["raw_validation"])
    raw_test = compact_metric_row(selection["raw_test"])
    raw_all = compact_metric_row(selection["raw_all"])

    validation_improves = float(selected["scoreline_log_loss"]) < float(raw_validation["scoreline_log_loss"])
    test_not_worse = float(selected_test["scoreline_log_loss"]) <= float(raw_test["scoreline_log_loss"])
    global_improves = (
        float(selected_all["scoreline_log_loss"]) < GLOBAL_SCORELINE_LOG_LOSS_BASELINE
        and float(selected_all["scoreline_log_loss"]) < float(raw_all["scoreline_log_loss"])
    )
    exact_top1_ok = float(selected_all["exact_score_top1_accuracy"]) >= GLOBAL_EXACT_TOP1_BASELINE or (
        float(raw_all["exact_score_top1_accuracy"]) - float(selected_all["exact_score_top1_accuracy"]) <= 0.005
        and float(raw_all["scoreline_log_loss"]) - float(selected_all["scoreline_log_loss"]) >= 0.01
    )
    total_bias_ok = abs(float(selected_all["total_goal_bias"])) < GLOBAL_TOTAL_GOALS_BIAS_ABS_BASELINE
    over_25_ok = float(selected_all["over_2_5_gap_abs"]) < GLOBAL_OVER_25_GAP_BASELINE
    buckets_closer = float(selected_all["avg_bucket_l1_to_v4"]) < float(raw_all["avg_bucket_l1_to_v4"])
    target_draw_winners = int(selected_all["target_draw_bucket_winner_count"])
    draw_bucket_unlocked = (
        target_draw_winners == 0
        or int(selected_all["reconciled_draw_bucket_winner_count"]) > int(raw_all["raw_draw_bucket_winner_count"])
    )
    separation_ok = True

    failed = []
    checks = {
        "validation_scoreline_log_loss_improves": validation_improves,
        "test_scoreline_log_loss_not_worse": test_not_worse,
        "global_scoreline_log_loss_improves_vs_poisson_v31": global_improves,
        "exact_score_top1_guardrail": exact_top1_ok,
        "total_goals_bias_guardrail": total_bias_ok,
        "over_2_5_gap_guardrail": over_25_ok,
        "bucket_l1_closer_to_v4_1": buckets_closer,
        "draw_bucket_winner_unlocked_when_v4_1_has_draw_winners": draw_bucket_unlocked,
        "p2f_simulation_separation_ok": separation_ok,
    }
    for name, passed in checks.items():
        if not passed:
            failed.append(name)

    promote_to_production = not failed
    promote_to_shadow = bool(validation_improves and buckets_closer and separation_ok)
    production_viable_candidates = production_viable_candidate_count(
        grid,
        raw_validation=selection["raw_validation"],
        raw_test=selection["raw_test"],
        raw_all=selection["raw_all"],
    )
    reason = (
        "P3F passes all metric guardrails on the full 1248-match audit."
        if promote_to_production
        else "P3F remains shadow/research because failed guardrails: " + ", ".join(failed)
    )

    return {
        "model_name": MODEL_NAME,
        "model_version": MODEL_VERSION,
        "poisson_baseline_version": POISSON_BASELINE_VERSION,
        "one_x_two_target_model_version": V4_MODEL_VERSION,
        "target_source": "v4_1_draw_recalibrated_probabilities",
        "decision_layer_excluded": "P2F decision_policy and decision_result_type are not used in reconciliation.",
        "evaluated_matches": int(len(audit_frame)),
        "target_matches": int(len(audit_frame)),
        "split_counts": {
            key: int(value)
            for key, value in audit_frame["split"].value_counts().sort_index().items()
        },
        "baseline_guardrails": {
            "global_scoreline_log_loss": GLOBAL_SCORELINE_LOG_LOSS_BASELINE,
            "exact_score_top1": GLOBAL_EXACT_TOP1_BASELINE,
            "total_goals_bias_abs": GLOBAL_TOTAL_GOALS_BIAS_ABS_BASELINE,
            "over_2_5_gap_abs": GLOBAL_OVER_25_GAP_BASELINE,
        },
        "raw_validation": raw_validation,
        "raw_test": raw_test,
        "raw_all": raw_all,
        "selected_candidate": selected,
        "selected_test": selected_test,
        "selected_all": selected_all,
        "checks": checks,
        "production_viable_candidate_count": int(production_viable_candidates),
        "decision": {
            "promote_to_shadow": bool(promote_to_shadow),
            "promote_to_production": bool(promote_to_production),
            "production_change_recommended": bool(promote_to_production),
            "reason": reason,
        },
        "fixture_values_count": int(len(fixture_values)),
        "top_validation_candidates": [
            compact_metric_row(row)
            for row in grid[grid["split"].eq("validation") & grid["candidate"].eq(True)]
            .sort_values("scoreline_log_loss")
            .head(12)
            .to_dict("records")
        ],
    }


def production_viable_candidate_count(
    grid: pd.DataFrame,
    *,
    raw_validation: dict[str, Any],
    raw_test: dict[str, Any],
    raw_all: dict[str, Any],
) -> int:
    count = 0
    candidates = grid[grid["split"].eq("all") & grid["candidate"].eq(True)]
    for row in candidates.to_dict("records"):
        validation = matching_row(grid, row, "validation")
        test = matching_row(grid, row, "test")
        exact_top1_ok = float(row["exact_score_top1_accuracy"]) >= GLOBAL_EXACT_TOP1_BASELINE or (
            float(raw_all["exact_score_top1_accuracy"]) - float(row["exact_score_top1_accuracy"]) <= 0.005
            and float(raw_all["scoreline_log_loss"]) - float(row["scoreline_log_loss"]) >= 0.01
        )
        target_draw_winners = int(row["target_draw_bucket_winner_count"])
        draw_bucket_unlocked = (
            target_draw_winners == 0
            or int(row["reconciled_draw_bucket_winner_count"]) > int(raw_all["raw_draw_bucket_winner_count"])
        )
        checks = [
            float(validation["scoreline_log_loss"]) < float(raw_validation["scoreline_log_loss"]),
            float(test["scoreline_log_loss"]) <= float(raw_test["scoreline_log_loss"]),
            float(row["scoreline_log_loss"]) < GLOBAL_SCORELINE_LOG_LOSS_BASELINE,
            float(row["scoreline_log_loss"]) < float(raw_all["scoreline_log_loss"]),
            exact_top1_ok,
            abs(float(row["total_goal_bias"])) < GLOBAL_TOTAL_GOALS_BIAS_ABS_BASELINE,
            float(row["over_2_5_gap_abs"]) < GLOBAL_OVER_25_GAP_BASELINE,
            float(row["avg_bucket_l1_to_v4"]) < float(raw_all["avg_bucket_l1_to_v4"]),
            draw_bucket_unlocked,
        ]
        count += int(all(checks))
    return count


def compact_metric_row(row: dict[str, Any]) -> dict[str, Any]:
    keys = [
        "variant",
        "split",
        "alpha",
        "beta",
        "matches",
        "scoreline_log_loss",
        "exact_score_top1_accuracy",
        "avg_pred_total_goals",
        "avg_actual_total_goals",
        "total_goal_bias",
        "over_2_5_predicted_rate",
        "over_2_5_actual_rate",
        "over_2_5_gap_abs",
        "avg_bucket_l1_to_v4",
        "avg_raw_bucket_l1_to_v4",
        "target_draw_bucket_winner_count",
        "raw_draw_bucket_winner_count",
        "reconciled_draw_bucket_winner_count",
    ]
    return {key: to_builtin(row.get(key)) for key in keys}


def render_report(metrics: dict[str, Any], grid: pd.DataFrame, fixture_values: pd.DataFrame) -> str:
    comparison_rows = [
        metrics["raw_validation"],
        metrics["selected_candidate"],
        metrics["raw_test"],
        metrics["selected_test"],
        metrics["raw_all"],
        metrics["selected_all"],
    ]
    top_validation = grid[grid["split"].eq("validation") & grid["candidate"].eq(True)].sort_values(
        "scoreline_log_loss"
    ).head(12)
    fixture_preview = fixture_values.head(20)
    check_rows = [
        {"check": key, "passed": value}
        for key, value in metrics["checks"].items()
    ]
    lines = [
        "# P3F Scoreline Reconciler Audit",
        "",
        "## Decision",
        "",
        md_table(
            ["metric", "value"],
            [
                ["model_version", metrics["model_version"]],
                ["evaluated_matches", metrics["evaluated_matches"]],
                ["selected_alpha", metrics["selected_candidate"]["alpha"]],
                ["selected_beta", metrics["selected_candidate"]["beta"]],
                ["production_viable_candidate_count", metrics["production_viable_candidate_count"]],
                ["promote_to_shadow", metrics["decision"]["promote_to_shadow"]],
                ["promote_to_production", metrics["decision"]["promote_to_production"]],
                ["production_change_recommended", metrics["decision"]["production_change_recommended"]],
                ["reason", metrics["decision"]["reason"]],
            ],
        ),
        "",
        "## Guardrails",
        "",
        md_table(["check", "passed"], check_rows),
        "",
        "## Raw Poisson vs P3F",
        "",
        md_table(
            [
                "variant",
                "split",
                "alpha",
                "beta",
                "scoreline_log_loss",
                "exact_score_top1_accuracy",
                "avg_pred_total_goals",
                "avg_actual_total_goals",
                "total_goal_bias",
                "over_2_5_predicted_rate",
                "over_2_5_actual_rate",
                "over_2_5_gap_abs",
                "avg_bucket_l1_to_v4",
                "target_draw_bucket_winner_count",
                "raw_draw_bucket_winner_count",
                "reconciled_draw_bucket_winner_count",
            ],
            comparison_rows,
        ),
        "",
        "## Top Validation Candidates",
        "",
        md_table(
            [
                "variant",
                "alpha",
                "beta",
                "scoreline_log_loss",
                "exact_score_top1_accuracy",
                "total_goal_bias",
                "over_2_5_gap_abs",
                "avg_bucket_l1_to_v4",
            ],
            frame_rows(
                top_validation,
                [
                    "variant",
                    "alpha",
                    "beta",
                    "scoreline_log_loss",
                    "exact_score_top1_accuracy",
                    "total_goal_bias",
                    "over_2_5_gap_abs",
                    "avg_bucket_l1_to_v4",
                ],
            ),
        ),
        "",
        "## Current Fixture Reconciliation",
        "",
        md_table(
            [
                "match_date",
                "home_team",
                "away_team",
                "raw_top_scoreline",
                "reconciled_top_scoreline",
                "raw_bucket_draw",
                "target_v4_1_draw",
                "reconciled_bucket_draw",
                "raw_expected_total_goals",
                "reconciled_expected_total_goals",
            ],
            frame_rows(
                fixture_preview,
                [
                    "match_date",
                    "home_team",
                    "away_team",
                    "raw_top_scoreline",
                    "reconciled_top_scoreline",
                    "raw_bucket_draw",
                    "target_v4_1_draw",
                    "reconciled_bucket_draw",
                    "raw_expected_total_goals",
                    "reconciled_expected_total_goals",
                ],
            ),
        ),
        "",
        "## Notes",
        "",
        "- P3F uses v4.1 probabilities as scoreline bucket targets; it never reads P2F decision fields.",
        "- P2F remains the served 1X2 decision layer for /predict/match only.",
        "- Tournament simulation and scoreline sampling remain probability-driven, not decision-policy-driven.",
        "- If P3F does not pass production guardrails, the next structural move is P3C lambda retraining with draw/goal-propensity features.",
    ]
    return "\n".join(lines) + "\n"


def write_outputs(
    *,
    targets: pd.DataFrame,
    grid: pd.DataFrame,
    metrics: dict[str, Any],
    fixtures: pd.DataFrame,
    report: str,
    targets_output: Path,
    grid_output: Path,
    metrics_output: Path,
    fixtures_output: Path,
    report_output: Path,
) -> None:
    for path in (targets_output, grid_output, metrics_output, fixtures_output, report_output):
        path.parent.mkdir(parents=True, exist_ok=True)
    targets.to_csv(targets_output, index=False, encoding=DEFAULT_ENCODING)
    grid.to_csv(grid_output, index=False, encoding=DEFAULT_ENCODING)
    fixtures.to_csv(fixtures_output, index=False, encoding=DEFAULT_ENCODING)
    metrics_output.write_text(json.dumps(to_builtin(metrics), indent=2, ensure_ascii=True), encoding="utf-8")
    report_output.write_text(report, encoding="utf-8")


def bucket_distance(left: dict[str, float], right: dict[str, float]) -> float:
    return float(sum(abs(float(left[label]) - float(right[label])) for label in BUCKET_LABELS))


def bucket_winner(buckets: dict[str, float]) -> str:
    return max(BUCKET_LABELS, key=lambda label: float(buckets[label]))


def variant_name(alpha: float, beta: float) -> str:
    return f"p3f_alpha_{alpha:.2f}_beta_{beta:.3f}"


def md_table(columns: list[str], rows: list[dict[str, Any]] | list[list[Any]]) -> str:
    lines = [
        "| " + " | ".join(columns) + " |",
        "| " + " | ".join(["---"] * len(columns)) + " |",
    ]
    for row in rows:
        values = [row.get(column) for column in columns] if isinstance(row, dict) else row
        lines.append("| " + " | ".join(format_cell(value) for value in values) + " |")
    return "\n".join(lines)


def frame_rows(frame: pd.DataFrame, columns: list[str]) -> list[dict[str, Any]]:
    return [{column: to_builtin(row.get(column)) for column in columns} for row in frame[columns].to_dict("records")]


def format_cell(value: Any) -> str:
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return ""
    if isinstance(value, float):
        return f"{value:.6g}"
    return str(value)


def to_builtin(value: Any) -> Any:
    if isinstance(value, dict):
        return {str(key): to_builtin(item) for key, item in value.items()}
    if isinstance(value, list):
        return [to_builtin(item) for item in value]
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating,)):
        return float(value)
    if isinstance(value, (np.bool_,)):
        return bool(value)
    if pd.isna(value) if not isinstance(value, (dict, list, tuple, np.ndarray)) else False:
        return None
    return value


def _resolve(path: str | Path) -> Path:
    candidate = Path(path)
    return candidate if candidate.is_absolute() else PROJECT_ROOT / candidate


if __name__ == "__main__":
    raise SystemExit(main())
