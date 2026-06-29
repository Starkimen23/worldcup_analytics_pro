"""Audit Poisson v3.1 auxiliary goal distribution and simple calibrators."""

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

from backend.services.model_service import ENSEMBLE_POISSON_PARAMETERS  # noqa: E402
from src.backtesting.poisson_backtest import prepare_backtest_matches  # noqa: E402
from src.config import DEFAULT_ENCODING  # noqa: E402
from src.fifa_ranking import normalize_team_name_for_fifa_merge  # noqa: E402
from src.models.poisson import PoissonGoalModel  # noqa: E402
from src.paths import DIAGNOSTICS_DATA_DIR, PROCESSED_DATA_DIR  # noqa: E402
from src.worldcup_data_loader import load_worldcup_csv  # noqa: E402

MODEL_VERSION = "ensemble_v3_1"
MODEL_NAME = "poisson_v31_auxiliary_goal_distribution"
RATINGS_PATH = PROCESSED_DATA_DIR / "ratings" / "team_model_ratings_v31.csv"
FIXTURES_PATH = (
    PROCESSED_DATA_DIR
    / "predictions"
    / "v4_1_elo_conditional_threshold_decisions_worldcup_odds_fixtures_asof.csv"
)
PREDICTIONS_OUTPUT = DIAGNOSTICS_DATA_DIR / "poisson_v31_goal_distribution_predictions.csv"
GRID_OUTPUT = DIAGNOSTICS_DATA_DIR / "poisson_v31_goal_distribution_calibration_grid.csv"
TOTAL_GOALS_OUTPUT = DIAGNOSTICS_DATA_DIR / "poisson_v31_total_goals_calibration.csv"
METRICS_OUTPUT = DIAGNOSTICS_DATA_DIR / "poisson_v31_goal_distribution_metrics.json"
FIXTURE_VALUES_OUTPUT = (
    PROCESSED_DATA_DIR / "predictions" / "poisson_v31_auxiliary_worldcup_odds_fixtures_asof.csv"
)
REPORT_OUTPUT = PROJECT_ROOT / "reports" / "poisson_v31_goal_distribution_audit.md"
LABELS = ["home_win", "draw", "away_win"]
TOTAL_BUCKETS = ["0", "1", "2", "3", "4", "5", "6", "7+"]
EPS = 1e-15


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Audit Poisson v3.1 goal distribution.")
    parser.add_argument("--ratings", default=str(RATINGS_PATH))
    parser.add_argument("--fixtures", default=str(FIXTURES_PATH))
    parser.add_argument("--predictions-output", default=str(PREDICTIONS_OUTPUT))
    parser.add_argument("--grid-output", default=str(GRID_OUTPUT))
    parser.add_argument("--total-goals-output", default=str(TOTAL_GOALS_OUTPUT))
    parser.add_argument("--metrics-output", default=str(METRICS_OUTPUT))
    parser.add_argument("--fixture-values-output", default=str(FIXTURE_VALUES_OUTPUT))
    parser.add_argument("--report-output", default=str(REPORT_OUTPUT))
    parser.add_argument("--max-goals", type=int, default=10)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    ratings = pd.read_csv(_resolve(args.ratings), encoding=DEFAULT_ENCODING)
    matches = load_worldcup_csv("matches")
    model = build_v31_model(ratings)

    predictions = build_goal_predictions(matches, model)
    grid = evaluate_calibration_grid(predictions, max_goals=args.max_goals)
    selection = select_candidate(grid)
    total_goals = build_total_goals_calibration(predictions, selection, max_goals=args.max_goals)
    fixture_values = build_fixture_values(_read_optional_csv(_resolve(args.fixtures)), model)
    metrics = build_metrics(predictions, grid, selection, fixture_values)
    report = render_report(metrics, grid, total_goals, fixture_values)

    write_outputs(
        predictions=predictions,
        grid=grid,
        total_goals=total_goals,
        metrics=metrics,
        fixture_values=fixture_values,
        report=report,
        predictions_output=_resolve(args.predictions_output),
        grid_output=_resolve(args.grid_output),
        total_goals_output=_resolve(args.total_goals_output),
        metrics_output=_resolve(args.metrics_output),
        fixture_values_output=_resolve(args.fixture_values_output),
        report_output=_resolve(args.report_output),
    )

    current_all = metrics["current_all"]
    selected_test = metrics["selected_test"]
    print(f"evaluated_matches={metrics['evaluated_matches']}")
    print(f"current_scoreline_log_loss={current_all['scoreline_log_loss']}")
    print(f"current_total_goal_bias={current_all['total_goal_bias']}")
    print(f"selected_scale={metrics['selected_candidate']['lambda_scale']}")
    print(f"selected_rho={metrics['selected_candidate']['dixon_coles_rho']}")
    print(f"selected_test_scoreline_log_loss={selected_test['scoreline_log_loss']}")
    print(f"production_change_recommended={str(metrics['production_change_recommended']).lower()}")
    return 0


def build_v31_model(ratings: pd.DataFrame) -> PoissonGoalModel:
    return PoissonGoalModel(
        **ENSEMBLE_POISSON_PARAMETERS,
        rating_column="model_score_v31",
        fallback_rating_columns=["model_score_v3", "model_score_v2", "ranking_score", "adjusted_power_rating"],
        model_version=MODEL_VERSION,
    ).fit(ratings)


def build_goal_predictions(matches: pd.DataFrame, model: PoissonGoalModel) -> pd.DataFrame:
    prepared = prepare_backtest_matches(matches)
    rows: list[dict[str, Any]] = []
    for match in prepared.itertuples(index=False):
        base = {
            "match_id": match.match_id,
            "tournament_id": match.tournament_id,
            "tournament_name": match.tournament_name,
            "year": int(match.year) if pd.notna(match.year) else None,
            "split": split_for_year(match.year),
            "match_date": match.match_date,
            "home_team": match.home_team_name,
            "away_team": match.away_team_name,
            "home_goals": int(match.home_team_score),
            "away_goals": int(match.away_team_score),
            "total_goals": int(match.home_team_score) + int(match.away_team_score),
            "actual_scoreline": f"{int(match.home_team_score)}-{int(match.away_team_score)}",
            "actual_result": match.actual_result,
        }
        try:
            prediction = model.predict_match_probabilities(str(match.home_team_name), str(match.away_team_name))
        except ValueError as error:
            rows.append({**base, "status": "skipped", "skip_reason": str(error)})
            continue

        lambda_home = float(prediction["expected_goals_team_a"])
        lambda_away = float(prediction["expected_goals_team_b"])
        exact_prob = independent_scoreline_probability(
            int(match.home_team_score),
            int(match.away_team_score),
            lambda_home,
            lambda_away,
        )
        rows.append(
            {
                **base,
                "status": "evaluated",
                "skip_reason": None,
                "lambda_home": lambda_home,
                "lambda_away": lambda_away,
                "lambda_total": lambda_home + lambda_away,
                "prob_home_win": float(prediction["prob_team_a_win"]),
                "prob_draw": float(prediction["prob_draw"]),
                "prob_away_win": float(prediction["prob_team_b_win"]),
                "most_likely_score": prediction["most_likely_score"],
                "top_scoreline_probability": float(prediction["top_scorelines"][0]["probability"])
                if prediction["top_scorelines"]
                else None,
                "exact_score_probability_independent": exact_prob,
                "exact_score_log_loss_independent": -math.log(max(exact_prob, EPS)),
                "exact_score_top1": prediction["most_likely_score"] == base["actual_scoreline"],
                "model_version": MODEL_VERSION,
            }
        )
    return pd.DataFrame(rows)


def evaluate_calibration_grid(predictions: pd.DataFrame, *, max_goals: int) -> pd.DataFrame:
    evaluated = predictions[predictions["status"].eq("evaluated")].copy()
    scales = [round(value, 3) for value in np.arange(0.85, 1.151, 0.025)]
    rhos = [-0.20, -0.15, -0.10, -0.05, 0.0]
    rows: list[dict[str, Any]] = []
    for scale in scales:
        for rho in rhos:
            for split in ["train", "validation", "test", "all"]:
                frame = evaluated if split == "all" else evaluated[evaluated["split"].eq(split)]
                if frame.empty:
                    continue
                rows.append(evaluate_variant(frame, scale=scale, rho=rho, split=split, max_goals=max_goals))
    return pd.DataFrame(rows)


def evaluate_variant(frame: pd.DataFrame, *, scale: float, rho: float, split: str, max_goals: int) -> dict[str, Any]:
    score_probs: list[float] = []
    total_bucket_probs: list[float] = []
    over_25_probs: list[float] = []
    over_35_probs: list[float] = []
    btts_probs: list[float] = []
    predicted_total: list[float] = []
    predicted_home: list[float] = []
    predicted_away: list[float] = []
    exact_top1: list[bool] = []
    bucket_pred_rows: list[dict[str, float]] = []

    for row in frame.itertuples(index=False):
        matrix = score_matrix(float(row.lambda_home) * scale, float(row.lambda_away) * scale, rho=rho, max_goals=max_goals)
        home_goals = int(row.home_goals)
        away_goals = int(row.away_goals)
        score_probs.append(matrix[home_goals, away_goals] if home_goals <= max_goals and away_goals <= max_goals else EPS)
        bucket_probs = total_goal_bucket_probabilities(matrix)
        bucket_pred_rows.append(bucket_probs)
        total_bucket_probs.append(bucket_probs[total_bucket(int(row.total_goals))])
        over_25_probs.append(total_over_probability(matrix, 2))
        over_35_probs.append(total_over_probability(matrix, 3))
        btts_probs.append(btts_probability(matrix))
        predicted_home.append(float(row.lambda_home) * scale)
        predicted_away.append(float(row.lambda_away) * scale)
        predicted_total.append((float(row.lambda_home) + float(row.lambda_away)) * scale)
        exact_top1.append(top_scoreline(matrix) == row.actual_scoreline)

    actual_total = frame["total_goals"].to_numpy(dtype=float)
    actual_home = frame["home_goals"].to_numpy(dtype=float)
    actual_away = frame["away_goals"].to_numpy(dtype=float)
    over_25_actual = (actual_total > 2.5).astype(float)
    over_35_actual = (actual_total > 3.5).astype(float)
    btts_actual = ((actual_home > 0) & (actual_away > 0)).astype(float)
    score_probs_array = np.asarray(score_probs, dtype=float)
    total_bucket_probs_array = np.asarray(total_bucket_probs, dtype=float)

    return {
        "candidate": candidate_name(scale, rho),
        "split": split,
        "lambda_scale": scale,
        "dixon_coles_rho": rho,
        "matches": int(len(frame)),
        "scoreline_log_loss": round(float(-np.log(np.clip(score_probs_array, EPS, 1.0)).mean()), 6),
        "total_goals_bucket_log_loss": round(float(-np.log(np.clip(total_bucket_probs_array, EPS, 1.0)).mean()), 6),
        "total_goals_l1": round(total_goals_l1(bucket_pred_rows, frame), 6),
        "exact_score_top1_accuracy": round(float(np.mean(exact_top1)), 6),
        "avg_pred_home_goals": round(float(np.mean(predicted_home)), 6),
        "avg_actual_home_goals": round(float(actual_home.mean()), 6),
        "home_goal_bias": round(float(np.mean(predicted_home) - actual_home.mean()), 6),
        "avg_pred_away_goals": round(float(np.mean(predicted_away)), 6),
        "avg_actual_away_goals": round(float(actual_away.mean()), 6),
        "away_goal_bias": round(float(np.mean(predicted_away) - actual_away.mean()), 6),
        "avg_pred_total_goals": round(float(np.mean(predicted_total)), 6),
        "avg_actual_total_goals": round(float(actual_total.mean()), 6),
        "total_goal_bias": round(float(np.mean(predicted_total) - actual_total.mean()), 6),
        "total_goal_mae": round(float(np.mean(np.abs(np.asarray(predicted_total) - actual_total))), 6),
        "total_goal_rmse": round(float(np.sqrt(np.mean((np.asarray(predicted_total) - actual_total) ** 2))), 6),
        "over_2_5_brier": round(brier(over_25_actual, over_25_probs), 6),
        "over_3_5_brier": round(brier(over_35_actual, over_35_probs), 6),
        "btts_brier": round(brier(btts_actual, btts_probs), 6),
        "over_2_5_predicted_rate": round(float(np.mean(over_25_probs)), 6),
        "over_2_5_actual_rate": round(float(over_25_actual.mean()), 6),
        "btts_predicted_rate": round(float(np.mean(btts_probs)), 6),
        "btts_actual_rate": round(float(btts_actual.mean()), 6),
    }


def select_candidate(grid: pd.DataFrame) -> dict[str, Any]:
    validation = grid[grid["split"].eq("validation")].copy()
    if validation.empty:
        raise ValueError("Validation split is required for Poisson v3.1 goal audit.")
    validation = validation.sort_values(
        ["scoreline_log_loss", "total_goals_l1", "over_2_5_brier"],
        ascending=[True, True, True],
    )
    selected = validation.iloc[0].to_dict()
    current_validation = grid[
        grid["split"].eq("validation") & grid["lambda_scale"].eq(1.0) & grid["dixon_coles_rho"].eq(0.0)
    ].iloc[0].to_dict()
    selected_test = matching_grid_row(grid, selected, "test")
    current_test = grid[
        grid["split"].eq("test") & grid["lambda_scale"].eq(1.0) & grid["dixon_coles_rho"].eq(0.0)
    ].iloc[0].to_dict()
    current_all = grid[
        grid["split"].eq("all") & grid["lambda_scale"].eq(1.0) & grid["dixon_coles_rho"].eq(0.0)
    ].iloc[0].to_dict()
    selected_all = matching_grid_row(grid, selected, "all")
    return {
        "selected": selected,
        "selected_test": selected_test,
        "selected_all": selected_all,
        "current_validation": current_validation,
        "current_test": current_test,
        "current_all": current_all,
    }


def matching_grid_row(grid: pd.DataFrame, selected: dict[str, Any], split: str) -> dict[str, Any]:
    frame = grid[
        grid["split"].eq(split)
        & np.isclose(pd.to_numeric(grid["lambda_scale"], errors="coerce"), float(selected["lambda_scale"]))
        & np.isclose(pd.to_numeric(grid["dixon_coles_rho"], errors="coerce"), float(selected["dixon_coles_rho"]))
    ]
    if frame.empty:
        raise ValueError("Missing matching split for selected Poisson goal candidate.")
    return frame.iloc[0].to_dict()


def build_total_goals_calibration(predictions: pd.DataFrame, selection: dict[str, Any], *, max_goals: int) -> pd.DataFrame:
    evaluated = predictions[predictions["status"].eq("evaluated")].copy()
    variants = [
        ("current", 1.0, 0.0),
        ("selected_candidate", float(selection["selected"]["lambda_scale"]), float(selection["selected"]["dixon_coles_rho"])),
    ]
    rows: list[dict[str, Any]] = []
    for label, scale, rho in variants:
        for split in ["validation", "test", "all"]:
            frame = evaluated if split == "all" else evaluated[evaluated["split"].eq(split)]
            if frame.empty:
                continue
            predicted = {bucket: [] for bucket in TOTAL_BUCKETS}
            observed = {bucket: 0 for bucket in TOTAL_BUCKETS}
            for row in frame.itertuples(index=False):
                matrix = score_matrix(float(row.lambda_home) * scale, float(row.lambda_away) * scale, rho=rho, max_goals=max_goals)
                probs = total_goal_bucket_probabilities(matrix)
                for bucket in TOTAL_BUCKETS:
                    predicted[bucket].append(probs[bucket])
                observed[total_bucket(int(row.total_goals))] += 1
            for bucket in TOTAL_BUCKETS:
                pred_rate = float(np.mean(predicted[bucket]))
                obs_rate = observed[bucket] / len(frame)
                rows.append(
                    {
                        "variant": label,
                        "split": split,
                        "bucket": bucket,
                        "predicted_rate": round(pred_rate, 6),
                        "observed_rate": round(obs_rate, 6),
                        "gap": round(pred_rate - obs_rate, 6),
                        "matches": int(len(frame)),
                    }
                )
    return pd.DataFrame(rows)


def build_fixture_values(fixtures: pd.DataFrame, model: PoissonGoalModel) -> pd.DataFrame:
    columns = [
        "research_fixture_id",
        "match_date",
        "home_team",
        "away_team",
        "expected_goals_home",
        "expected_goals_away",
        "total_expected_goals",
        "prob_home_win_poisson",
        "prob_draw_poisson",
        "prob_away_win_poisson",
        "most_likely_score",
        "top_scoreline_probability",
        "top_scorelines_json",
        "rating_column_used",
        "rating_value_home",
        "rating_value_away",
        "model_version",
    ]
    if fixtures.empty:
        return pd.DataFrame(columns=columns)
    team_lookup = build_team_lookup(model)
    rows: list[dict[str, Any]] = []
    for fixture in fixtures.itertuples(index=False):
        home_team = resolve_team_name(team_lookup, getattr(fixture, "home_team", None))
        away_team = resolve_team_name(team_lookup, getattr(fixture, "away_team", None))
        try:
            prediction = model.predict_match_probabilities(home_team, away_team)
        except ValueError as error:
            rows.append(
                {
                    "research_fixture_id": getattr(fixture, "research_fixture_id", None),
                    "match_date": getattr(fixture, "match_date", None),
                    "home_team": getattr(fixture, "home_team", None),
                    "away_team": getattr(fixture, "away_team", None),
                    "model_version": MODEL_VERSION,
                    "error": str(error),
                }
            )
            continue
        rows.append(
            {
                "research_fixture_id": getattr(fixture, "research_fixture_id", None),
                "match_date": getattr(fixture, "match_date", None),
                "home_team": prediction["team_a"],
                "away_team": prediction["team_b"],
                "expected_goals_home": prediction["expected_goals_team_a"],
                "expected_goals_away": prediction["expected_goals_team_b"],
                "total_expected_goals": prediction["total_expected_goals"],
                "prob_home_win_poisson": prediction["prob_team_a_win"],
                "prob_draw_poisson": prediction["prob_draw"],
                "prob_away_win_poisson": prediction["prob_team_b_win"],
                "most_likely_score": prediction["most_likely_score"],
                "top_scoreline_probability": prediction["top_scorelines"][0]["probability"]
                if prediction["top_scorelines"]
                else None,
                "top_scorelines_json": json.dumps(prediction["top_scorelines"], ensure_ascii=True),
                "rating_column_used": prediction["rating_column_used"],
                "rating_value_home": prediction["rating_value_team_a"],
                "rating_value_away": prediction["rating_value_team_b"],
                "model_version": MODEL_VERSION,
            }
        )
    return pd.DataFrame(rows).reindex(columns=columns)


def build_team_lookup(model: PoissonGoalModel) -> dict[str, str]:
    lookup: dict[str, str] = {}
    table = getattr(model, "team_table", pd.DataFrame())
    if table.empty:
        return lookup
    for team_name in table.get("model_team_name", pd.Series(dtype=object)).dropna().astype(str):
        for key in team_keys(team_name):
            lookup.setdefault(key, team_name)
    return lookup


def resolve_team_name(lookup: dict[str, str], value: Any) -> str:
    for key in team_keys(value):
        if key in lookup:
            return lookup[key]
    return str(value)


def team_keys(value: Any) -> list[str]:
    normalized = normalize_team_name_for_fifa_merge(value)
    if not normalized:
        return []
    keys = [normalized]
    without_and = " ".join(part for part in normalized.split() if part != "and")
    if without_and and without_and not in keys:
        keys.append(without_and)
    return keys


def build_metrics(
    predictions: pd.DataFrame,
    grid: pd.DataFrame,
    selection: dict[str, Any],
    fixture_values: pd.DataFrame,
) -> dict[str, Any]:
    current = selection["current_all"]
    selected = selection["selected"]
    selected_test = selection["selected_test"]
    current_test = selection["current_test"]
    validation_improves = float(selected["scoreline_log_loss"]) < float(selection["current_validation"]["scoreline_log_loss"])
    test_not_worse = float(selected_test["scoreline_log_loss"]) <= float(current_test["scoreline_log_loss"])
    return {
        "model_name": MODEL_NAME,
        "model_version": MODEL_VERSION,
        "model_parameters": ENSEMBLE_POISSON_PARAMETERS,
        "v31_rating_weights": {
            "base_v3_weight": 0.78,
            "xg_weight": 0.14,
            "market_weight": 0.08,
        },
        "evaluated_matches": int(predictions["status"].eq("evaluated").sum()),
        "skipped_matches": int(predictions["status"].eq("skipped").sum()),
        "split_counts": {
            key: int(value)
            for key, value in predictions[predictions["status"].eq("evaluated")]["split"].value_counts().sort_index().items()
        },
        "current_all": compact_metric_row(current),
        "current_validation": compact_metric_row(selection["current_validation"]),
        "current_test": compact_metric_row(current_test),
        "selected_candidate": compact_metric_row(selected),
        "selected_test": compact_metric_row(selected_test),
        "selected_all": compact_metric_row(selection["selected_all"]),
        "candidate_improves_validation_scoreline_log_loss": validation_improves,
        "candidate_test_not_worse_scoreline_log_loss": test_not_worse,
        "shadow_candidate_recommended": bool(validation_improves and test_not_worse),
        "production_change_recommended": False,
        "production_change_reason": (
            "No production change: this audit uses current static v3.1 ratings against historical matches. "
            "Use the candidate as a shadow goal-distribution calibrator until rolling as-of features exist."
        ),
        "fixture_values_count": int(len(fixture_values)),
    }


def compact_metric_row(row: dict[str, Any]) -> dict[str, Any]:
    keys = [
        "candidate",
        "split",
        "lambda_scale",
        "dixon_coles_rho",
        "matches",
        "scoreline_log_loss",
        "total_goals_bucket_log_loss",
        "total_goals_l1",
        "exact_score_top1_accuracy",
        "avg_pred_total_goals",
        "avg_actual_total_goals",
        "total_goal_bias",
        "total_goal_mae",
        "total_goal_rmse",
        "over_2_5_brier",
        "over_2_5_predicted_rate",
        "over_2_5_actual_rate",
        "btts_brier",
        "btts_predicted_rate",
        "btts_actual_rate",
    ]
    return {key: to_builtin(row.get(key)) for key in keys}


def render_report(
    metrics: dict[str, Any],
    grid: pd.DataFrame,
    total_goals: pd.DataFrame,
    fixture_values: pd.DataFrame,
) -> str:
    rows = [
        metrics["current_validation"],
        metrics["selected_candidate"],
        metrics["current_test"],
        metrics["selected_test"],
        metrics["current_all"],
        metrics["selected_all"],
    ]
    top_validation = grid[grid["split"].eq("validation")].sort_values("scoreline_log_loss").head(12)
    fixture_preview = fixture_values.head(20)
    lines = [
        "# Poisson v3.1 Goal Distribution Audit",
        "",
        "## Decision",
        "",
        md_table(
            ["metric", "value"],
            [
                ["evaluated_matches", metrics["evaluated_matches"]],
                ["selected_lambda_scale", metrics["selected_candidate"]["lambda_scale"]],
                ["selected_dixon_coles_rho", metrics["selected_candidate"]["dixon_coles_rho"]],
                ["shadow_candidate_recommended", metrics["shadow_candidate_recommended"]],
                ["production_change_recommended", metrics["production_change_recommended"]],
            ],
        ),
        "",
        "## Current vs Candidate",
        "",
        md_table(
            [
                "candidate",
                "split",
                "scoreline_log_loss",
                "total_goals_l1",
                "exact_score_top1_accuracy",
                "avg_pred_total_goals",
                "avg_actual_total_goals",
                "total_goal_bias",
                "over_2_5_predicted_rate",
                "over_2_5_actual_rate",
                "btts_predicted_rate",
                "btts_actual_rate",
            ],
            rows,
        ),
        "",
        "## Top Validation Candidates",
        "",
        md_table(
            [
                "candidate",
                "lambda_scale",
                "dixon_coles_rho",
                "scoreline_log_loss",
                "total_goals_l1",
                "over_2_5_brier",
                "exact_score_top1_accuracy",
            ],
            frame_rows(
                top_validation,
                [
                    "candidate",
                    "lambda_scale",
                    "dixon_coles_rho",
                    "scoreline_log_loss",
                    "total_goals_l1",
                    "over_2_5_brier",
                    "exact_score_top1_accuracy",
                ],
            ),
        ),
        "",
        "## Total Goals Calibration",
        "",
        md_table(
            ["variant", "split", "bucket", "predicted_rate", "observed_rate", "gap"],
            frame_rows(total_goals[total_goals["split"].isin(["validation", "test"])], ["variant", "split", "bucket", "predicted_rate", "observed_rate", "gap"]),
        ),
        "",
        "## Current Fixture Values",
        "",
        md_table(
            [
                "match_date",
                "home_team",
                "away_team",
                "expected_goals_home",
                "expected_goals_away",
                "total_expected_goals",
                "prob_draw_poisson",
                "most_likely_score",
                "top_scoreline_probability",
            ],
            frame_rows(
                fixture_preview,
                [
                    "match_date",
                    "home_team",
                    "away_team",
                    "expected_goals_home",
                    "expected_goals_away",
                    "total_expected_goals",
                    "prob_draw_poisson",
                    "most_likely_score",
                    "top_scoreline_probability",
                ],
            ),
        ),
        "",
        "## Notes",
        "",
        "- v3.1 remains the scoreline auxiliary for v4.1; this audit does not promote a new goal model.",
        "- The candidate grid applies global lambda scaling plus Dixon-Coles low-score correlation.",
        "- Historical metrics use current static ratings, so candidate promotion needs a rolling as-of audit.",
    ]
    return "\n".join(lines) + "\n"


def write_outputs(
    *,
    predictions: pd.DataFrame,
    grid: pd.DataFrame,
    total_goals: pd.DataFrame,
    metrics: dict[str, Any],
    fixture_values: pd.DataFrame,
    report: str,
    predictions_output: Path,
    grid_output: Path,
    total_goals_output: Path,
    metrics_output: Path,
    fixture_values_output: Path,
    report_output: Path,
) -> None:
    for path in (predictions_output, grid_output, total_goals_output, metrics_output, fixture_values_output, report_output):
        path.parent.mkdir(parents=True, exist_ok=True)
    predictions.to_csv(predictions_output, index=False, encoding="utf-8")
    grid.to_csv(grid_output, index=False, encoding="utf-8")
    total_goals.to_csv(total_goals_output, index=False, encoding="utf-8")
    fixture_values.to_csv(fixture_values_output, index=False, encoding="utf-8")
    metrics_output.write_text(json.dumps(to_builtin(metrics), indent=2, ensure_ascii=True), encoding="utf-8")
    report_output.write_text(report, encoding="utf-8")


def score_matrix(lambda_home: float, lambda_away: float, *, rho: float, max_goals: int) -> np.ndarray:
    goals = np.arange(max_goals + 1)
    home = np.asarray([poisson_pmf(int(goal), lambda_home) for goal in goals], dtype=float)
    away = np.asarray([poisson_pmf(int(goal), lambda_away) for goal in goals], dtype=float)
    matrix = np.outer(home, away)
    if rho:
        matrix = apply_dixon_coles(matrix, lambda_home, lambda_away, rho)
    matrix = np.clip(matrix, 0.0, None)
    total = float(matrix.sum())
    if total <= 0:
        return np.full_like(matrix, 1.0 / matrix.size)
    return matrix / total


def apply_dixon_coles(matrix: np.ndarray, lambda_home: float, lambda_away: float, rho: float) -> np.ndarray:
    adjusted = matrix.copy()
    adjusted[0, 0] *= max(0.0, 1.0 - lambda_home * lambda_away * rho)
    adjusted[0, 1] *= max(0.0, 1.0 + lambda_home * rho)
    adjusted[1, 0] *= max(0.0, 1.0 + lambda_away * rho)
    adjusted[1, 1] *= max(0.0, 1.0 - rho)
    return adjusted


def independent_scoreline_probability(home_goals: int, away_goals: int, lambda_home: float, lambda_away: float) -> float:
    return poisson_pmf(home_goals, lambda_home) * poisson_pmf(away_goals, lambda_away)


def poisson_pmf(goals: int, expected_goals: float) -> float:
    value = max(float(expected_goals), EPS)
    return math.exp(goals * math.log(value) - value - math.lgamma(goals + 1))


def total_goal_bucket_probabilities(matrix: np.ndarray) -> dict[str, float]:
    result = {bucket: 0.0 for bucket in TOTAL_BUCKETS}
    for home_goals in range(matrix.shape[0]):
        for away_goals in range(matrix.shape[1]):
            result[total_bucket(home_goals + away_goals)] += float(matrix[home_goals, away_goals])
    return result


def total_bucket(total_goals: int) -> str:
    return str(total_goals) if total_goals <= 6 else "7+"


def total_over_probability(matrix: np.ndarray, threshold_goals: int) -> float:
    probability = 0.0
    for home_goals in range(matrix.shape[0]):
        for away_goals in range(matrix.shape[1]):
            if home_goals + away_goals > threshold_goals:
                probability += float(matrix[home_goals, away_goals])
    return probability


def btts_probability(matrix: np.ndarray) -> float:
    return float(matrix[1:, 1:].sum())


def top_scoreline(matrix: np.ndarray) -> str:
    home_goals, away_goals = np.unravel_index(int(np.argmax(matrix)), matrix.shape)
    return f"{home_goals}-{away_goals}"


def total_goals_l1(bucket_pred_rows: list[dict[str, float]], frame: pd.DataFrame) -> float:
    predicted = {bucket: float(np.mean([row[bucket] for row in bucket_pred_rows])) for bucket in TOTAL_BUCKETS}
    observed = {bucket: 0.0 for bucket in TOTAL_BUCKETS}
    for total in frame["total_goals"].astype(int).tolist():
        observed[total_bucket(total)] += 1.0 / len(frame)
    return float(sum(abs(predicted[bucket] - observed[bucket]) for bucket in TOTAL_BUCKETS))


def brier(actual: np.ndarray, probs: list[float]) -> float:
    values = np.asarray(probs, dtype=float)
    return float(np.mean((values - actual) ** 2))


def split_for_year(year: Any) -> str:
    if pd.isna(year):
        return "train"
    parsed = int(year)
    if parsed >= 2022:
        return "test"
    if parsed >= 2014:
        return "validation"
    return "train"


def candidate_name(scale: float, rho: float) -> str:
    if scale == 1.0 and rho == 0.0:
        return "current_v31"
    return f"lambda_scale_{scale:.3f}_dc_rho_{rho:.2f}"


def md_table(columns: list[str], rows: list[dict[str, Any]] | list[list[Any]]) -> str:
    lines = [
        "| " + " | ".join(columns) + " |",
        "| " + " | ".join(["---"] * len(columns)) + " |",
    ]
    for row in rows:
        if isinstance(row, dict):
            values = [row.get(column) for column in columns]
        else:
            values = row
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


def _read_optional_csv(path: Path) -> pd.DataFrame:
    if not path.exists():
        return pd.DataFrame()
    return pd.read_csv(path, encoding="utf-8")


def _resolve(path: str | Path) -> Path:
    candidate = Path(path)
    return candidate if candidate.is_absolute() else PROJECT_ROOT / candidate


if __name__ == "__main__":
    raise SystemExit(main())
