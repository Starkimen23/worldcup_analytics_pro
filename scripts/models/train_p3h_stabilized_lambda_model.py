"""Train and audit P3H stabilized learned lambda model."""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import xgboost as xgb

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.config import DEFAULT_ENCODING  # noqa: E402
from src.models.p3g_lambda_residual import P3G_FEATURE_NAMES, predict_lambdas  # noqa: E402
from src.models.p3h_stabilized_lambda_model import (  # noqa: E402
    CLIP_GRID,
    EPSILON,
    GAMMA_GRID,
    LAMBDA_MAX,
    LAMBDA_MIN,
    MODEL_NAME,
    MODEL_VERSION,
    RHO_GRID,
    RHO_STRATEGIES,
    TOTAL_DELTA_GRID,
    bucket_probabilities,
    dixon_coles_scoreline_matrix,
    expected_total_goals,
    over_probability,
    predict_stabilized_lambdas,
    promotion_decision,
    score_probability,
    top_scoreline,
)
from src.paths import DIAGNOSTICS_DATA_DIR, PROCESSED_DATA_DIR  # noqa: E402


P3G_HISTORICAL_PATH = DIAGNOSTICS_DATA_DIR / "p3g_historical_predictions.csv"
P3G_FEATURE_FRAME_PATH = DIAGNOSTICS_DATA_DIR / "p3g_training_feature_frame.csv"
P3G_FIXTURE_PATH = PROCESSED_DATA_DIR / "predictions" / "p3g_worldcup_scoreline_predictions.csv"
FUTURE_FEATURES_PATH = PROCESSED_DATA_DIR / "features" / "v4_1_future_features_from_odds.csv"

MODEL_DIR = PROJECT_ROOT / "models" / "goal_model"
METADATA_PATH = MODEL_DIR / "p3h_goal_model_metadata.json"
METRICS_PATH = DIAGNOSTICS_DATA_DIR / "p3h_goal_model_metrics.json"
ROLLING_METRICS_PATH = DIAGNOSTICS_DATA_DIR / "p3h_rolling_origin_metrics.json"
FIXTURE_PREDICTIONS_PATH = PROCESSED_DATA_DIR / "predictions" / "p3h_worldcup_scoreline_predictions.csv"
REPORT_PATH = PROJECT_ROOT / "reports" / "p3h_stabilized_lambda_model_report.md"

BASELINE_SCORELINE_LOG_LOSS = 3.240639
BASELINE_EXACT_TOP1 = 0.101763
BASELINE_TOTAL_GOALS_BIAS_ABS = 0.133721
BASELINE_OVER_25_GAP = 0.015131
BASELINE_ONE_X_TWO_LOG_LOSS = 1.017800
MATERIAL_FOLD_WORSE_THRESHOLD = 0.015
MATERIAL_TEST_WORSE_THRESHOLD = 0.010
STRONG_SCORELINE_IMPROVEMENT = 0.050
RHO_REGULARIZATION = 0.05
RHO_SHRINKAGE_MATCHES = 120.0
MIN_RHO_BIN_MATCHES = 35
TOTAL_BUCKETS = ["0", "1", "2", "3", "4", "5+"]
LABELS = ["home_win", "draw", "away_win"]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Train P3H stabilized lambda goal model.")
    parser.add_argument("--p3g-historical", default=str(P3G_HISTORICAL_PATH))
    parser.add_argument("--p3g-feature-frame", default=str(P3G_FEATURE_FRAME_PATH))
    parser.add_argument("--p3g-fixtures", default=str(P3G_FIXTURE_PATH))
    parser.add_argument("--future-features", default=str(FUTURE_FEATURES_PATH))
    parser.add_argument("--metadata-output", default=str(METADATA_PATH))
    parser.add_argument("--metrics-output", default=str(METRICS_PATH))
    parser.add_argument("--rolling-metrics-output", default=str(ROLLING_METRICS_PATH))
    parser.add_argument("--fixture-predictions-output", default=str(FIXTURE_PREDICTIONS_PATH))
    parser.add_argument("--report-output", default=str(REPORT_PATH))
    parser.add_argument("--max-goals", type=int, default=10)
    parser.add_argument("--rolling-folds", type=int, default=5)
    parser.add_argument("--top-independent-candidates", type=int, default=40)
    parser.add_argument("--num-boost-round", type=int, default=450)
    parser.add_argument("--early-stopping-rounds", type=int, default=35)
    parser.add_argument("--seed", type=int, default=20260629)
    parser.add_argument("--tests-passed", action="store_true")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    outputs = train_and_audit(
        p3g_historical_path=_resolve(args.p3g_historical),
        p3g_feature_frame_path=_resolve(args.p3g_feature_frame),
        p3g_fixture_path=_resolve(args.p3g_fixtures),
        future_features_path=_resolve(args.future_features),
        max_goals=int(args.max_goals),
        rolling_folds=int(args.rolling_folds),
        top_independent_candidates=int(args.top_independent_candidates),
        num_boost_round=int(args.num_boost_round),
        early_stopping_rounds=int(args.early_stopping_rounds),
        seed=int(args.seed),
        tests_passed=bool(args.tests_passed),
    )
    write_outputs(
        outputs,
        metadata_output=_resolve(args.metadata_output),
        metrics_output=_resolve(args.metrics_output),
        rolling_metrics_output=_resolve(args.rolling_metrics_output),
        fixture_predictions_output=_resolve(args.fixture_predictions_output),
        report_output=_resolve(args.report_output),
    )
    decision = outputs["metrics"]["decision"]
    selected = outputs["metrics"]["selected_candidate"]
    print(f"evaluated_matches={outputs['metrics']['evaluated_matches']}")
    print(f"selected_gamma={selected['gamma']}")
    print(f"selected_clip={selected['clip_value']}")
    print(f"selected_total_delta={selected['total_delta']}")
    print(f"selected_rho_strategy={selected['rho_strategy']}")
    print(f"rolling_mean_scoreline_log_loss={selected['rolling_mean_scoreline_log_loss']}")
    print(f"global_scoreline_log_loss={outputs['metrics']['p3h_all']['scoreline_log_loss']}")
    print(f"promote_to_shadow={str(decision['promote_to_shadow']).lower()}")
    print(f"promote_to_production={str(decision['promote_to_production']).lower()}")
    return 0


def train_and_audit(
    *,
    p3g_historical_path: Path,
    p3g_feature_frame_path: Path,
    p3g_fixture_path: Path,
    future_features_path: Path,
    max_goals: int,
    rolling_folds: int,
    top_independent_candidates: int,
    num_boost_round: int,
    early_stopping_rounds: int,
    seed: int,
    tests_passed: bool,
) -> dict[str, Any]:
    historical = pd.read_csv(p3g_historical_path, encoding=DEFAULT_ENCODING, low_memory=False)
    feature_frame = pd.read_csv(p3g_feature_frame_path, encoding=DEFAULT_ENCODING, low_memory=False)
    full_frame = enrich_historical_frame(historical, feature_frame)
    base_train = full_frame[full_frame["split"].eq("train")].copy()

    independent_configs = build_independent_configs()
    rolling_frames = build_rolling_prediction_frames(
        feature_frame,
        max_goals=max_goals,
        fold_count=rolling_folds,
        num_boost_round=num_boost_round,
        early_stopping_rounds=early_stopping_rounds,
        seed=seed,
    )
    independent_rolling = evaluate_rolling_candidates(
        rolling_frames,
        independent_configs,
        max_goals=max_goals,
    )
    top_configs = choose_top_independent_configs(
        independent_configs,
        independent_rolling,
        top_n=top_independent_candidates,
    )
    extended_configs = build_extended_configs(top_configs)
    static_grid = evaluate_static_candidates(
        full_frame,
        extended_configs,
        rho_fit_frame=base_train,
        max_goals=max_goals,
    )
    rolling_grid = evaluate_rolling_candidates(
        rolling_frames,
        extended_configs,
        max_goals=max_goals,
    )
    selection = select_model(static_grid, rolling_grid, tests_passed=tests_passed)
    selected_config = config_from_row(selection["selected_candidate"])

    p3h_rho_params = estimate_rho_parameters(
        base_train,
        selected_config,
        max_goals=max_goals,
    )
    p3h_scored = build_scored_frame(
        full_frame,
        selected_config,
        rho_params=p3h_rho_params,
        max_goals=max_goals,
        variant=MODEL_NAME,
    )
    baseline_scored = build_scored_frame(
        full_frame,
        baseline_config(),
        rho_params={},
        max_goals=max_goals,
        variant="baseline_v31",
    )
    p3g_scored = build_scored_frame(
        full_frame,
        p3g_config(),
        rho_params={},
        max_goals=max_goals,
        variant="p3g_learned_lambda_residual",
    )

    metrics_by_variant = summarize_core_splits(
        baseline_scored=baseline_scored,
        p3g_scored=p3g_scored,
        p3h_scored=p3h_scored,
    )
    selected_fold_details = build_selected_rolling_details(
        rolling_frames,
        selected_config,
        max_goals=max_goals,
    )
    segment_metrics = build_segment_metrics(p3h_scored)
    draw_calibration = build_draw_calibration(p3h_scored)
    bucket_calibration = build_total_goal_bucket_calibration(p3h_scored)

    all_rho_params = estimate_rho_parameters(full_frame, selected_config, max_goals=max_goals)
    fixtures = build_fixture_predictions(
        pd.read_csv(p3g_fixture_path, encoding=DEFAULT_ENCODING, low_memory=False),
        _read_optional_csv(future_features_path),
        selected_config,
        rho_params=all_rho_params,
        max_goals=max_goals,
    )

    selected_row = selection["selected_candidate"]
    decision = selection["decision"]
    metadata = {
        "model_name": MODEL_NAME,
        "model_version": MODEL_VERSION,
        "poisson_baseline_version": "ensemble_v3_1",
        "p3g_source_model_version": "p3g_2026_06_29",
        "xgboost_version": xgb.__version__,
        "lambda_formula": (
            "log_lambda_p3h = log_lambda_v31 + gamma * "
            "clip(log_lambda_p3g - log_lambda_v31, -clip_value, clip_value); "
            "then both lambdas are multiplied by exp(total_delta / 2)"
        ),
        "gamma_grid": GAMMA_GRID,
        "clip_grid": CLIP_GRID,
        "total_delta_grid": TOTAL_DELTA_GRID,
        "rho_grid": RHO_GRID,
        "rho_strategies": RHO_STRATEGIES,
        "lambda_caps": {"min": LAMBDA_MIN, "max": LAMBDA_MAX},
        "rolling_origin_policy": rolling_policy_summary(rolling_frames),
        "selection_policy": {
            "primary_metric": "mean rolling scoreline log loss",
            "material_fold_worse_threshold": MATERIAL_FOLD_WORSE_THRESHOLD,
            "material_test_worse_threshold": MATERIAL_TEST_WORSE_THRESHOLD,
            "over_2_5_baseline_gap": BASELINE_OVER_25_GAP,
            "strong_scoreline_improvement": STRONG_SCORELINE_IMPROVEMENT,
        },
        "selected_candidate": selected_row,
        "selected_rho_parameters_train_split": p3h_rho_params,
        "selected_rho_parameters_all_history_for_fixture_shadow": all_rho_params,
        "p2f_excluded": True,
        "decision_policy_features_used": False,
        **decision,
    }
    metrics = {
        "model_name": MODEL_NAME,
        "model_version": MODEL_VERSION,
        "evaluated_matches": int(len(full_frame)),
        "baseline_constants": {
            "scoreline_log_loss": BASELINE_SCORELINE_LOG_LOSS,
            "exact_score_top1": BASELINE_EXACT_TOP1,
            "total_goals_bias_abs": BASELINE_TOTAL_GOALS_BIAS_ABS,
            "over_2_5_gap": BASELINE_OVER_25_GAP,
            "one_x_two_log_loss": BASELINE_ONE_X_TWO_LOG_LOSS,
        },
        "grid_counts": {
            "independent_candidates": int(len(independent_configs)),
            "extended_candidates": int(len(extended_configs)),
            "rolling_folds": int(len(rolling_frames)),
        },
        "selected_candidate": selected_row,
        "baseline_validation": metrics_by_variant["baseline_validation"],
        "baseline_test": metrics_by_variant["baseline_test"],
        "baseline_all": metrics_by_variant["baseline_all"],
        "p3g_validation": metrics_by_variant["p3g_validation"],
        "p3g_test": metrics_by_variant["p3g_test"],
        "p3g_all": metrics_by_variant["p3g_all"],
        "p3h_validation": metrics_by_variant["p3h_validation"],
        "p3h_test": metrics_by_variant["p3h_test"],
        "p3h_all": metrics_by_variant["p3h_all"],
        "checks": selection["checks"],
        "decision": decision,
        "total_goal_bucket_calibration": bucket_calibration,
        "draw_bucket_calibration": draw_calibration,
        "segment_metrics": segment_metrics,
        "top_candidate_grid": top_grid_rows(static_grid, rolling_grid),
    }
    rolling_metrics = {
        "model_name": MODEL_NAME,
        "model_version": MODEL_VERSION,
        "fold_policy": rolling_policy_summary(rolling_frames),
        "selected_candidate": selected_row,
        "selected_fold_metrics": selected_fold_details,
        "independent_grid_top": independent_rolling.sort_values("rolling_mean_scoreline_log_loss")
        .head(20)
        .to_dict("records"),
        "extended_grid_top": rolling_grid.sort_values("rolling_mean_scoreline_log_loss")
        .head(20)
        .to_dict("records"),
    }
    report = render_report(metrics, rolling_metrics, fixtures)
    return {
        "metadata": metadata,
        "metrics": metrics,
        "rolling_metrics": rolling_metrics,
        "fixture_predictions": fixtures,
        "report": report,
    }


def enrich_historical_frame(historical: pd.DataFrame, feature_frame: pd.DataFrame) -> pd.DataFrame:
    extra_columns = [
        "match_id",
        "tournament_name",
        "is_neutral",
        "is_major_tournament",
        "is_qualifier",
        "is_friendly",
        "elo_diff",
        "elo_diff_abs",
        "xg_coverage_flag",
        "v4_feature_fallback_used",
    ]
    available = [column for column in extra_columns if column in feature_frame.columns]
    frame = historical.merge(feature_frame[available].drop_duplicates("match_id"), on="match_id", how="left")
    for column in ["is_neutral", "is_major_tournament", "is_qualifier", "is_friendly", "xg_coverage_flag"]:
        frame[column] = numeric_series(frame, column)
    frame["elo_diff"] = numeric_series(frame, "elo_diff")
    frame["elo_diff_abs"] = numeric_series(frame, "elo_diff_abs", default_series=frame["elo_diff"].abs())
    frame["match_date"] = pd.to_datetime(frame["match_date"]).dt.date.astype(str)
    frame["year"] = pd.to_numeric(frame["year"], errors="coerce").astype(int)
    frame["competition_type"] = frame.apply(competition_type_for_row, axis=1)
    frame["is_neutral_segment"] = np.where(frame["is_neutral"].astype(float) >= 0.5, "neutral", "not_neutral")
    frame["major_tournament"] = np.where(
        frame["is_major_tournament"].astype(float) >= 0.5,
        "major_tournament",
        "not_major_tournament",
    )
    frame["xg_coverage_segment"] = np.where(frame["xg_coverage_flag"].astype(float) >= 0.5, "xg_available", "xg_missing")
    frame["strength_diff_bin"] = frame["elo_diff_abs"].map(strength_diff_bin)
    return frame


def competition_type_for_row(row: pd.Series) -> str:
    if float(row.get("is_friendly", 0.0) or 0.0) >= 0.5:
        return "friendly"
    if float(row.get("is_qualifier", 0.0) or 0.0) >= 0.5:
        return "qualifier"
    if float(row.get("is_major_tournament", 0.0) or 0.0) >= 0.5:
        return "major_tournament"
    return "other"


def build_independent_configs() -> list[dict[str, Any]]:
    return [
        candidate_config(gamma=gamma, clip_value=clip_value, total_delta=total_delta, rho_strategy="none")
        for gamma in GAMMA_GRID
        for clip_value in CLIP_GRID
        for total_delta in TOTAL_DELTA_GRID
    ]


def build_extended_configs(top_configs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    configs: dict[str, dict[str, Any]] = {}
    for config in top_configs:
        for rho_strategy in RHO_STRATEGIES:
            extended = candidate_config(
                gamma=float(config["gamma"]),
                clip_value=float(config["clip_value"]),
                total_delta=float(config["total_delta"]),
                rho_strategy=rho_strategy,
            )
            configs[extended["candidate_id"]] = extended
    for endpoint in [baseline_config(), p3g_config()]:
        configs[endpoint["candidate_id"]] = endpoint
    return list(configs.values())


def candidate_config(*, gamma: float, clip_value: float, total_delta: float, rho_strategy: str) -> dict[str, Any]:
    return {
        "candidate_id": (
            f"gamma_{float(gamma):.2f}_clip_{float(clip_value):.2f}_"
            f"td_{float(total_delta):+.2f}_rho_{rho_strategy}"
        ),
        "gamma": float(gamma),
        "clip_value": float(clip_value),
        "total_delta": float(total_delta),
        "rho_strategy": str(rho_strategy),
    }


def baseline_config() -> dict[str, Any]:
    return candidate_config(gamma=0.0, clip_value=0.15, total_delta=0.0, rho_strategy="none")


def p3g_config() -> dict[str, Any]:
    return candidate_config(gamma=1.0, clip_value=10.0, total_delta=0.0, rho_strategy="none")


def build_rolling_prediction_frames(
    feature_frame: pd.DataFrame,
    *,
    max_goals: int,
    fold_count: int,
    num_boost_round: int,
    early_stopping_rounds: int,
    seed: int,
) -> list[dict[str, Any]]:
    _ = max_goals
    source = feature_frame.copy()
    for column in P3G_FEATURE_NAMES + ["home_goals", "away_goals", "lambda_home_v31", "lambda_away_v31"]:
        source[column] = pd.to_numeric(source[column], errors="coerce").replace([np.inf, -np.inf], np.nan).fillna(0.0)
    source["year"] = pd.to_numeric(source["year"], errors="coerce").astype(int)
    folds = temporal_folds(source["year"].dropna().astype(int).unique().tolist(), fold_count=fold_count)
    frames: list[dict[str, Any]] = []
    for fold_index, validation_years in enumerate(folds, start=1):
        start_year = int(min(validation_years))
        train_all = source[source["year"] < start_year].copy()
        validation = source[source["year"].isin(validation_years)].copy()
        inner_train, inner_validation = split_inner_train_validation(train_all)
        params = p3g_xgb_params(seed + fold_index)
        home_model = train_count_model(
            inner_train,
            inner_validation,
            target_column="home_goals",
            base_lambda_column="lambda_home_v31",
            params=params,
            num_boost_round=num_boost_round,
            early_stopping_rounds=early_stopping_rounds,
        )
        away_model = train_count_model(
            inner_train,
            inner_validation,
            target_column="away_goals",
            base_lambda_column="lambda_away_v31",
            params=params,
            num_boost_round=num_boost_round,
            early_stopping_rounds=early_stopping_rounds,
        )
        frames.append(
            {
                "fold": f"fold_{fold_index}",
                "train_year_min": int(train_all["year"].min()),
                "train_year_max": int(train_all["year"].max()),
                "validation_years": [int(year) for year in validation_years],
                "train": fold_prediction_frame(train_all, home_model, away_model),
                "validation": fold_prediction_frame(validation, home_model, away_model),
                "home_best_iteration": int(getattr(home_model, "best_iteration", num_boost_round - 1)),
                "away_best_iteration": int(getattr(away_model, "best_iteration", num_boost_round - 1)),
            }
        )
        print(
            f"p3h_rolling_fold={fold_index} train_max_year={int(train_all['year'].max())} "
            f"validation_years={','.join(str(int(year)) for year in validation_years)}"
        )
    return frames


def temporal_folds(years: list[int], *, fold_count: int) -> list[list[int]]:
    unique_years = sorted({int(year) for year in years})
    if len(unique_years) < 10:
        raise ValueError("Not enough temporal years for rolling-origin evaluation.")
    train_year_count = max(7, int(math.ceil(len(unique_years) * 0.36)))
    validation_years = unique_years[train_year_count:]
    chunks = [chunk.tolist() for chunk in np.array_split(np.asarray(validation_years, dtype=int), fold_count) if len(chunk)]
    if len(chunks) < 4:
        raise ValueError("P3H requires at least four rolling-origin folds.")
    return [[int(year) for year in chunk] for chunk in chunks]


def split_inner_train_validation(train_all: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    years = sorted(train_all["year"].dropna().astype(int).unique().tolist())
    holdout_count = max(1, int(math.ceil(len(years) * 0.18)))
    validation_years = set(years[-holdout_count:])
    inner_train = train_all[~train_all["year"].isin(validation_years)].copy()
    inner_validation = train_all[train_all["year"].isin(validation_years)].copy()
    if inner_train.empty or inner_validation.empty:
        midpoint = max(1, int(len(train_all) * 0.8))
        inner_train = train_all.iloc[:midpoint].copy()
        inner_validation = train_all.iloc[midpoint:].copy()
    return inner_train, inner_validation


def p3g_xgb_params(seed: int) -> dict[str, Any]:
    return {
        "objective": "count:poisson",
        "eval_metric": "poisson-nloglik",
        "eta": 0.03,
        "max_depth": 2,
        "min_child_weight": 10,
        "subsample": 0.85,
        "colsample_bytree": 0.85,
        "lambda": 10.0,
        "alpha": 1.0,
        "tree_method": "hist",
        "seed": int(seed),
        "verbosity": 0,
    }


def train_count_model(
    train: pd.DataFrame,
    validation: pd.DataFrame,
    *,
    target_column: str,
    base_lambda_column: str,
    params: dict[str, Any],
    num_boost_round: int,
    early_stopping_rounds: int,
) -> xgb.Booster:
    dtrain = make_dmatrix(train, target_column=target_column, base_lambda_column=base_lambda_column)
    dval = make_dmatrix(validation, target_column=target_column, base_lambda_column=base_lambda_column)
    return xgb.train(
        params,
        dtrain,
        num_boost_round=num_boost_round,
        evals=[(dtrain, "train"), (dval, "validation")],
        early_stopping_rounds=early_stopping_rounds,
        verbose_eval=False,
    )


def make_dmatrix(frame: pd.DataFrame, *, target_column: str, base_lambda_column: str) -> xgb.DMatrix:
    return xgb.DMatrix(
        frame[P3G_FEATURE_NAMES].to_numpy(dtype=float),
        label=frame[target_column].to_numpy(dtype=float),
        feature_names=P3G_FEATURE_NAMES,
        base_margin=np.log(np.clip(frame[base_lambda_column].to_numpy(dtype=float), EPSILON, None)),
    )


def fold_prediction_frame(frame: pd.DataFrame, home_model: xgb.Booster, away_model: xgb.Booster) -> pd.DataFrame:
    predictions = predict_lambdas(home_model, away_model, frame)
    output = enrich_historical_frame(
        pd.DataFrame(
            {
                "match_id": frame["match_id"],
                "match_date": frame["match_date"],
                "year": frame["year"],
                "split": frame.get("split", "rolling"),
                "home_team": frame["home_team"],
                "away_team": frame["away_team"],
                "home_goals": frame["home_goals"],
                "away_goals": frame["away_goals"],
                "total_goals": frame["total_goals"],
                "actual_scoreline": frame["actual_scoreline"],
                "actual_result": frame["actual_result"],
                "lambda_home_v31": frame["lambda_home_v31"],
                "lambda_away_v31": frame["lambda_away_v31"],
                "lambda_home_p3g": predictions.lambda_home,
                "lambda_away_p3g": predictions.lambda_away,
            }
        ),
        frame,
    )
    return output


def evaluate_static_candidates(
    frame: pd.DataFrame,
    configs: list[dict[str, Any]],
    *,
    rho_fit_frame: pd.DataFrame,
    max_goals: int,
) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    for config in configs:
        rho_params = estimate_rho_parameters(rho_fit_frame, config, max_goals=max_goals)
        row = {**config, "rho_parameters": rho_params}
        for split in ["validation", "test", "all"]:
            split_frame = frame if split == "all" else frame[frame["split"].eq(split)]
            scored = build_scored_frame(split_frame, config, rho_params=rho_params, max_goals=max_goals, variant=MODEL_NAME)
            metric = summarize_scored_frame(scored, variant=MODEL_NAME, split=split)
            row.update(prefix_metric(metric, split))
        rows.append(row)
    return pd.DataFrame(rows)


def evaluate_rolling_candidates(
    rolling_frames: list[dict[str, Any]],
    configs: list[dict[str, Any]],
    *,
    max_goals: int,
) -> pd.DataFrame:
    baseline_by_fold = {
        fold["fold"]: summarize_scored_frame(
            build_scored_frame(fold["validation"], baseline_config(), rho_params={}, max_goals=max_goals, variant="baseline_v31"),
            variant="baseline_v31",
            split=fold["fold"],
        )
        for fold in rolling_frames
    }
    rows: list[dict[str, Any]] = []
    for config in configs:
        fold_metrics = []
        for fold in rolling_frames:
            rho_params = estimate_rho_parameters(fold["train"], config, max_goals=max_goals)
            scored = build_scored_frame(
                fold["validation"],
                config,
                rho_params=rho_params,
                max_goals=max_goals,
                variant=MODEL_NAME,
            )
            metric = summarize_scored_frame(scored, variant=MODEL_NAME, split=fold["fold"])
            baseline = baseline_by_fold[fold["fold"]]
            metric["baseline_scoreline_log_loss"] = baseline["scoreline_log_loss"]
            metric["scoreline_log_loss_delta_vs_v31"] = round(
                float(metric["scoreline_log_loss"]) - float(baseline["scoreline_log_loss"]),
                6,
            )
            metric["materially_worse_vs_v31"] = (
                float(metric["scoreline_log_loss_delta_vs_v31"]) > MATERIAL_FOLD_WORSE_THRESHOLD
            )
            metric["validation_years"] = fold["validation_years"]
            fold_metrics.append(metric)
        rows.append({**config, **aggregate_rolling_metrics(fold_metrics), "fold_metrics": fold_metrics})
    return pd.DataFrame(rows)


def choose_top_independent_configs(
    configs: list[dict[str, Any]],
    rolling_grid: pd.DataFrame,
    *,
    top_n: int,
) -> list[dict[str, Any]]:
    config_by_id = {config["candidate_id"]: config for config in configs}
    ordered = rolling_grid.sort_values(
        ["rolling_mean_scoreline_log_loss", "rolling_over_2_5_gap_abs", "rolling_abs_total_goals_bias"],
        ascending=[True, True, True],
    )
    selected_ids = ordered["candidate_id"].head(top_n).astype(str).tolist()
    for endpoint in [baseline_config(), p3g_config()]:
        selected_ids.append(endpoint["candidate_id"])
        config_by_id[endpoint["candidate_id"]] = endpoint
    unique_ids = []
    for candidate_id in selected_ids:
        if candidate_id not in unique_ids:
            unique_ids.append(candidate_id)
    return [config_by_id[candidate_id] for candidate_id in unique_ids if candidate_id in config_by_id]


def aggregate_rolling_metrics(fold_metrics: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "rolling_folds": int(len(fold_metrics)),
        "rolling_mean_scoreline_log_loss": round(mean_metric(fold_metrics, "scoreline_log_loss"), 6),
        "rolling_baseline_mean_scoreline_log_loss": round(mean_metric(fold_metrics, "baseline_scoreline_log_loss"), 6),
        "rolling_mean_exact_top1_accuracy": round(mean_metric(fold_metrics, "exact_score_top1_accuracy"), 6),
        "rolling_total_goals_bias": round(mean_metric(fold_metrics, "total_goals_bias"), 6),
        "rolling_abs_total_goals_bias": round(abs(mean_metric(fold_metrics, "total_goals_bias")), 6),
        "rolling_over_2_5_gap_abs": round(mean_metric(fold_metrics, "over_2_5_gap_abs"), 6),
        "rolling_one_x_two_log_loss": round(mean_metric(fold_metrics, "one_x_two_log_loss"), 6),
        "material_fold_worse_count": int(sum(bool(row["materially_worse_vs_v31"]) for row in fold_metrics)),
    }


def mean_metric(rows: list[dict[str, Any]], key: str) -> float:
    return float(np.mean([float(row[key]) for row in rows])) if rows else math.nan


def select_model(static_grid: pd.DataFrame, rolling_grid: pd.DataFrame, *, tests_passed: bool) -> dict[str, Any]:
    static_columns = [column for column in static_grid.columns if column != "fold_metrics"]
    rolling_columns = [
        "candidate_id",
        "rolling_folds",
        "rolling_mean_scoreline_log_loss",
        "rolling_baseline_mean_scoreline_log_loss",
        "rolling_mean_exact_top1_accuracy",
        "rolling_total_goals_bias",
        "rolling_abs_total_goals_bias",
        "rolling_over_2_5_gap_abs",
        "rolling_one_x_two_log_loss",
        "material_fold_worse_count",
    ]
    combined = static_grid[static_columns].merge(rolling_grid[rolling_columns], on="candidate_id", how="inner")
    baseline_row = combined[combined["candidate_id"].eq(baseline_config()["candidate_id"])].iloc[0]
    checks_rows = []
    for row in combined.to_dict("records"):
        checks = build_guardrail_checks(row, baseline_row, tests_passed=tests_passed)
        fail_count = int(sum(not bool(value) for value in checks.values()))
        checks_rows.append({**row, "guardrail_fail_count": fail_count, **{f"check_{k}": v for k, v in checks.items()}})
    checked = pd.DataFrame(checks_rows)
    shadow_eligible = checked[
        checked["check_global_scoreline_log_loss_improves"]
        & checked["check_total_goals_bias_improves"]
        & checked["check_exact_top1_at_or_above_baseline"]
        & checked["check_one_x_two_log_loss_improves"]
    ].copy()
    selection_pool = shadow_eligible if not shadow_eligible.empty else checked
    selected = selection_pool.sort_values(
        [
            "guardrail_fail_count",
            "rolling_mean_scoreline_log_loss",
            "all_scoreline_log_loss",
            "all_over_2_5_gap_abs",
            "all_total_goals_bias",
        ],
        ascending=[True, True, True, True, True],
    ).iloc[0].to_dict()
    checks = build_guardrail_checks(selected, baseline_row, tests_passed=tests_passed)
    decision = promotion_decision(checks, selected_parameters=selected)
    return {
        "selected_candidate": compact_candidate_row(selected),
        "checks": checks,
        "decision": decision,
    }


def build_guardrail_checks(row: dict[str, Any] | pd.Series, baseline_row: dict[str, Any] | pd.Series, *, tests_passed: bool) -> dict[str, bool]:
    global_improvement = float(row["all_scoreline_log_loss"]) < BASELINE_SCORELINE_LOG_LOSS
    strong_global_improvement = (BASELINE_SCORELINE_LOG_LOSS - float(row["all_scoreline_log_loss"])) >= STRONG_SCORELINE_IMPROVEMENT
    over_gap = float(row["all_over_2_5_gap_abs"])
    over_guardrail = over_gap <= BASELINE_OVER_25_GAP or (
        over_gap <= BASELINE_OVER_25_GAP + 0.003 and strong_global_improvement
    )
    return {
        "rolling_mean_scoreline_log_loss_improves": float(row["rolling_mean_scoreline_log_loss"])
        < float(row["rolling_baseline_mean_scoreline_log_loss"]),
        "material_fold_worse_count_ok": int(row["material_fold_worse_count"]) <= 1,
        "test_scoreline_log_loss_not_materially_worse": float(row["test_scoreline_log_loss"])
        <= float(baseline_row["test_scoreline_log_loss"]) + MATERIAL_TEST_WORSE_THRESHOLD,
        "global_scoreline_log_loss_improves": global_improvement,
        "total_goals_bias_improves": abs(float(row["all_total_goals_bias"])) < BASELINE_TOTAL_GOALS_BIAS_ABS,
        "total_goals_bias_under_0_10": abs(float(row["all_total_goals_bias"])) <= 0.10,
        "over_2_5_guardrail_ok": over_guardrail,
        "exact_top1_at_or_above_baseline": float(row["all_exact_score_top1_accuracy"]) >= BASELINE_EXACT_TOP1,
        "one_x_two_log_loss_improves": float(row["all_one_x_two_log_loss"]) < BASELINE_ONE_X_TWO_LOG_LOSS,
        "tests_passed": bool(tests_passed),
        "p2f_untouched": True,
    }


def compact_candidate_row(row: dict[str, Any]) -> dict[str, Any]:
    keys = [
        "candidate_id",
        "gamma",
        "clip_value",
        "total_delta",
        "rho_strategy",
        "rolling_mean_scoreline_log_loss",
        "rolling_baseline_mean_scoreline_log_loss",
        "material_fold_worse_count",
        "validation_scoreline_log_loss",
        "test_scoreline_log_loss",
        "all_scoreline_log_loss",
        "all_exact_score_top1_accuracy",
        "all_total_goals_bias",
        "all_over_2_5_gap_abs",
        "all_one_x_two_log_loss",
        "all_one_x_two_brier",
    ]
    return {key: to_builtin(row.get(key)) for key in keys}


def config_from_row(row: dict[str, Any]) -> dict[str, Any]:
    return candidate_config(
        gamma=float(row["gamma"]),
        clip_value=float(row["clip_value"]),
        total_delta=float(row["total_delta"]),
        rho_strategy=str(row["rho_strategy"]),
    )


def estimate_rho_parameters(frame: pd.DataFrame, config: dict[str, Any], *, max_goals: int) -> dict[str, Any]:
    strategy = str(config.get("rho_strategy", "none"))
    if strategy == "none" or frame.empty:
        return {"strategy": "none", "rho": 0.0}
    lambdas = predict_stabilized_lambdas(
        frame,
        gamma=float(config["gamma"]),
        clip_value=float(config["clip_value"]),
        total_delta=float(config["total_delta"]),
    )
    if strategy == "global_regularized":
        rho = regularized_best_rho(frame, lambdas.lambda_home, lambdas.lambda_away, max_goals=max_goals)
        return {"strategy": strategy, "rho": rho}
    if strategy == "expected_total_bin":
        bins = {}
        totals = lambdas.lambda_home + lambdas.lambda_away
        for label in ["low_total", "mid_total", "high_total"]:
            indices = np.asarray([expected_total_goals_bin(value) == label for value in totals], dtype=bool)
            bins[label] = regularized_best_rho_for_mask(frame, lambdas.lambda_home, lambdas.lambda_away, indices, max_goals=max_goals)
        return {"strategy": strategy, "bins": bins}
    if strategy == "strength_diff_bin":
        bins = {}
        labels = frame["elo_diff_abs"].map(strength_diff_bin).astype(str).to_numpy()
        for label in ["close_match", "medium_match", "mismatch"]:
            indices = labels == label
            bins[label] = regularized_best_rho_for_mask(frame, lambdas.lambda_home, lambdas.lambda_away, indices, max_goals=max_goals)
        return {"strategy": strategy, "bins": bins}
    raise ValueError(f"Unknown rho strategy: {strategy}")


def regularized_best_rho_for_mask(
    frame: pd.DataFrame,
    lambda_home: np.ndarray,
    lambda_away: np.ndarray,
    mask: np.ndarray,
    *,
    max_goals: int,
) -> float:
    if int(mask.sum()) < MIN_RHO_BIN_MATCHES:
        return 0.0
    return regularized_best_rho(
        frame.loc[mask].reset_index(drop=True),
        lambda_home[mask],
        lambda_away[mask],
        max_goals=max_goals,
    )


def regularized_best_rho(
    frame: pd.DataFrame,
    lambda_home: np.ndarray,
    lambda_away: np.ndarray,
    *,
    max_goals: int,
) -> float:
    best_rho = 0.0
    best_objective = math.inf
    for rho in RHO_GRID:
        loss = scoreline_log_loss_for_lambdas(frame, lambda_home, lambda_away, rho=float(rho), max_goals=max_goals)
        objective = loss + RHO_REGULARIZATION * float(rho) ** 2
        if objective < best_objective:
            best_objective = objective
            best_rho = float(rho)
    shrink = len(frame) / (len(frame) + RHO_SHRINKAGE_MATCHES)
    return round(float(best_rho) * float(shrink), 6)


def scoreline_log_loss_for_lambdas(
    frame: pd.DataFrame,
    lambda_home: np.ndarray,
    lambda_away: np.ndarray,
    *,
    rho: float,
    max_goals: int,
) -> float:
    probs = []
    for index, row in enumerate(frame.itertuples(index=False)):
        matrix = dixon_coles_scoreline_matrix(float(lambda_home[index]), float(lambda_away[index]), rho=rho, max_goals=max_goals)
        probs.append(score_probability(matrix, int(row.home_goals), int(row.away_goals)))
    return float(-np.log(np.clip(np.asarray(probs, dtype=float), EPSILON, 1.0)).mean())


def build_scored_frame(
    frame: pd.DataFrame,
    config: dict[str, Any],
    *,
    rho_params: dict[str, Any],
    max_goals: int,
    variant: str,
) -> pd.DataFrame:
    if frame.empty:
        return frame.copy()
    lambdas = predict_stabilized_lambdas(
        frame,
        gamma=float(config["gamma"]),
        clip_value=float(config["clip_value"]),
        total_delta=float(config["total_delta"]),
    )
    rows = []
    for index, row in enumerate(frame.itertuples(index=False)):
        lambda_home = float(lambdas.lambda_home[index])
        lambda_away = float(lambdas.lambda_away[index])
        lambda_total = lambda_home + lambda_away
        rho = rho_for_row(row, lambda_total=lambda_total, strategy=str(config["rho_strategy"]), rho_params=rho_params)
        matrix = dixon_coles_scoreline_matrix(lambda_home, lambda_away, rho=rho, max_goals=max_goals)
        buckets = bucket_probabilities(matrix)
        one_x_two_probs = [buckets["home_win"], buckets["draw"], buckets["away_win"]]
        rows.append(
            {
                **row._asdict(),
                "variant": variant,
                "candidate_id": config["candidate_id"],
                "gamma": float(config["gamma"]),
                "clip_value": float(config["clip_value"]),
                "total_delta": float(config["total_delta"]),
                "rho_strategy": str(config["rho_strategy"]),
                "rho_applied": rho,
                "lambda_home_p3h": lambda_home,
                "lambda_away_p3h": lambda_away,
                "lambda_total_p3h": lambda_total,
                "expected_total_goals_bin": expected_total_goals_bin(lambda_total),
                "p3h_top_scoreline": top_scoreline(matrix),
                "p3h_score_probability": score_probability(matrix, int(row.home_goals), int(row.away_goals))
                if hasattr(row, "home_goals")
                else np.nan,
                "p3h_home_win": buckets["home_win"],
                "p3h_draw": buckets["draw"],
                "p3h_away_win": buckets["away_win"],
                "p3h_expected_total_goals": expected_total_goals(matrix),
                "p3h_over_2_5": over_probability(matrix, 2),
                "p3h_draw_bucket": draw_probability_bin(buckets["draw"]),
                "p3h_one_x_two_probability_actual": one_x_two_probs[result_index(getattr(row, "actual_result", "draw"))]
                if hasattr(row, "actual_result")
                else np.nan,
            }
        )
    return pd.DataFrame(rows)


def summarize_scored_frame(scored: pd.DataFrame, *, variant: str, split: str) -> dict[str, Any]:
    if scored.empty:
        return {"variant": variant, "split": split, "matches": 0}
    score_probs = scored["p3h_score_probability"].to_numpy(dtype=float)
    top_scores = scored["p3h_top_scoreline"].astype(str).to_numpy()
    actual_scores = scored["actual_scoreline"].astype(str).to_numpy()
    expected_totals = scored["p3h_expected_total_goals"].to_numpy(dtype=float)
    actual_total = scored["total_goals"].to_numpy(dtype=float)
    over_25 = scored["p3h_over_2_5"].to_numpy(dtype=float)
    one_x_two_probs = scored[["p3h_home_win", "p3h_draw", "p3h_away_win"]].to_numpy(dtype=float)
    actual_idx = np.asarray([result_index(value) for value in scored["actual_result"]], dtype=int)
    actual_one_hot = np.eye(3)[actual_idx]
    return {
        "variant": variant,
        "split": split,
        "matches": int(len(scored)),
        "scoreline_log_loss": round(float(-np.log(np.clip(score_probs, EPSILON, 1.0)).mean()), 6),
        "exact_score_top1_accuracy": round(float(np.mean(top_scores == actual_scores)), 6),
        "avg_pred_total_goals": round(float(np.mean(expected_totals)), 6),
        "avg_actual_total_goals": round(float(np.mean(actual_total)), 6),
        "total_goals_bias": round(float(np.mean(expected_totals) - np.mean(actual_total)), 6),
        "over_2_5_predicted_rate": round(float(np.mean(over_25)), 6),
        "over_2_5_actual_rate": round(float(np.mean(actual_total > 2.5)), 6),
        "over_2_5_gap_abs": round(float(abs(np.mean(over_25) - np.mean(actual_total > 2.5))), 6),
        "one_x_two_log_loss": round(
            float(-np.log(np.clip(one_x_two_probs[np.arange(len(scored)), actual_idx], EPSILON, 1.0)).mean()),
            6,
        ),
        "one_x_two_brier": round(float(np.mean(np.sum((one_x_two_probs - actual_one_hot) ** 2, axis=1))), 6),
        "draw_bucket_winner_count": int(np.sum(np.argmax(one_x_two_probs, axis=1) == 1)),
    }


def summarize_core_splits(
    *,
    baseline_scored: pd.DataFrame,
    p3g_scored: pd.DataFrame,
    p3h_scored: pd.DataFrame,
) -> dict[str, dict[str, Any]]:
    result: dict[str, dict[str, Any]] = {}
    for label, frame, variant in [
        ("baseline", baseline_scored, "baseline_v31"),
        ("p3g", p3g_scored, "p3g_learned_lambda_residual"),
        ("p3h", p3h_scored, MODEL_NAME),
    ]:
        for split in ["validation", "test", "all"]:
            split_frame = frame if split == "all" else frame[frame["split"].eq(split)]
            result[f"{label}_{split}"] = summarize_scored_frame(split_frame, variant=variant, split=split)
    return result


def build_selected_rolling_details(
    rolling_frames: list[dict[str, Any]],
    selected_config: dict[str, Any],
    *,
    max_goals: int,
) -> list[dict[str, Any]]:
    details = []
    for fold in rolling_frames:
        rho_params = estimate_rho_parameters(fold["train"], selected_config, max_goals=max_goals)
        scored = build_scored_frame(
            fold["validation"],
            selected_config,
            rho_params=rho_params,
            max_goals=max_goals,
            variant=MODEL_NAME,
        )
        baseline = summarize_scored_frame(
            build_scored_frame(fold["validation"], baseline_config(), rho_params={}, max_goals=max_goals, variant="baseline_v31"),
            variant="baseline_v31",
            split=fold["fold"],
        )
        metric = summarize_scored_frame(scored, variant=MODEL_NAME, split=fold["fold"])
        metric["validation_years"] = fold["validation_years"]
        metric["train_year_min"] = fold["train_year_min"]
        metric["train_year_max"] = fold["train_year_max"]
        metric["baseline_scoreline_log_loss"] = baseline["scoreline_log_loss"]
        metric["scoreline_log_loss_delta_vs_v31"] = round(
            float(metric["scoreline_log_loss"]) - float(baseline["scoreline_log_loss"]),
            6,
        )
        metric["rho_parameters"] = rho_params
        metric["draw_bucket_calibration"] = draw_calibration_for_frame(scored, split=fold["fold"])
        metric["segment_metrics"] = segment_metrics_for_frame(scored, split=fold["fold"])
        details.append(metric)
    return details


def build_segment_metrics(scored: pd.DataFrame) -> list[dict[str, Any]]:
    rows = []
    for split in ["validation", "test", "all"]:
        split_frame = scored if split == "all" else scored[scored["split"].eq(split)]
        rows.extend(segment_metrics_for_frame(split_frame, split=split))
    return rows


def segment_metrics_for_frame(scored: pd.DataFrame, *, split: str) -> list[dict[str, Any]]:
    rows = []
    segment_columns = [
        "competition_type",
        "is_neutral_segment",
        "major_tournament",
        "strength_diff_bin",
        "expected_total_goals_bin",
        "xg_coverage_segment",
    ]
    for column in segment_columns:
        if column not in scored.columns:
            continue
        for segment, group in scored.groupby(column, dropna=False):
            if group.empty:
                continue
            metric = summarize_scored_frame(group, variant=MODEL_NAME, split=split)
            rows.append(
                {
                    "split": split,
                    "segment": column,
                    "bucket": str(segment),
                    "matches": metric["matches"],
                    "scoreline_log_loss": metric["scoreline_log_loss"],
                    "exact_score_top1_accuracy": metric["exact_score_top1_accuracy"],
                    "total_goals_bias": metric["total_goals_bias"],
                    "over_2_5_gap_abs": metric["over_2_5_gap_abs"],
                    "one_x_two_log_loss": metric["one_x_two_log_loss"],
                }
            )
    return rows


def build_draw_calibration(scored: pd.DataFrame) -> list[dict[str, Any]]:
    rows = []
    for split in ["validation", "test", "all"]:
        split_frame = scored if split == "all" else scored[scored["split"].eq(split)]
        rows.extend(draw_calibration_for_frame(split_frame, split=split))
    return rows


def draw_calibration_for_frame(scored: pd.DataFrame, *, split: str) -> list[dict[str, Any]]:
    rows = []
    if scored.empty:
        return rows
    for bucket, group in scored.groupby("p3h_draw_bucket", dropna=False):
        actual_draw = group["actual_result"].astype(str).eq("draw").mean()
        predicted_draw = group["p3h_draw"].astype(float).mean()
        rows.append(
            {
                "split": split,
                "draw_bucket": str(bucket),
                "matches": int(len(group)),
                "predicted_draw_rate": round(float(predicted_draw), 6),
                "observed_draw_rate": round(float(actual_draw), 6),
                "gap": round(float(predicted_draw - actual_draw), 6),
            }
        )
    return rows


def build_total_goal_bucket_calibration(scored: pd.DataFrame) -> list[dict[str, Any]]:
    rows = []
    for split in ["validation", "test", "all"]:
        split_frame = scored if split == "all" else scored[scored["split"].eq(split)]
        if split_frame.empty:
            continue
        for bucket in TOTAL_BUCKETS:
            observed = split_frame["total_goals"].astype(int).map(total_bucket).eq(bucket).mean()
            predicted = []
            for row in split_frame.itertuples(index=False):
                matrix = dixon_coles_scoreline_matrix(
                    float(row.lambda_home_p3h),
                    float(row.lambda_away_p3h),
                    rho=float(row.rho_applied),
                    max_goals=10,
                )
                predicted.append(total_bucket_probability(matrix, bucket))
            rows.append(
                {
                    "split": split,
                    "bucket": bucket,
                    "matches": int(len(split_frame)),
                    "predicted_rate": round(float(np.mean(predicted)), 6),
                    "observed_rate": round(float(observed), 6),
                    "gap": round(float(np.mean(predicted) - observed), 6),
                }
            )
    return rows


def build_fixture_predictions(
    fixtures: pd.DataFrame,
    future_features: pd.DataFrame,
    selected_config: dict[str, Any],
    *,
    rho_params: dict[str, Any],
    max_goals: int,
) -> pd.DataFrame:
    if fixtures.empty:
        return pd.DataFrame()
    frame = fixtures.copy()
    if not future_features.empty and "research_fixture_id" in future_features.columns:
        extras = [
            column
            for column in [
                "research_fixture_id",
                "elo_diff",
                "is_neutral",
                "is_major_tournament",
                "is_qualifier",
                "is_friendly",
            ]
            if column in future_features.columns
        ]
        frame = frame.merge(future_features[extras].drop_duplicates("research_fixture_id"), on="research_fixture_id", how="left")
    frame["home_goals"] = 0
    frame["away_goals"] = 0
    frame["total_goals"] = 0
    frame["actual_scoreline"] = "0-0"
    frame["actual_result"] = "draw"
    frame["split"] = "future"
    frame["year"] = pd.to_datetime(frame["match_date"]).dt.year
    frame["elo_diff"] = numeric_series(frame, "elo_diff")
    frame["elo_diff_abs"] = normalized_or_raw_elo_abs(frame["elo_diff"])
    for column in ["is_neutral", "is_major_tournament", "is_qualifier", "is_friendly", "xg_coverage_flag"]:
        frame[column] = numeric_series(frame, column)
    frame["competition_type"] = frame.apply(competition_type_for_row, axis=1)
    frame["is_neutral_segment"] = np.where(frame["is_neutral"].astype(float) >= 0.5, "neutral", "not_neutral")
    frame["major_tournament"] = np.where(frame["is_major_tournament"].astype(float) >= 0.5, "major_tournament", "not_major_tournament")
    frame["xg_coverage_segment"] = "future_unknown"
    frame["strength_diff_bin"] = frame["elo_diff_abs"].map(strength_diff_bin)
    scored = build_scored_frame(frame, selected_config, rho_params=rho_params, max_goals=max_goals, variant=MODEL_NAME)
    output_columns = [
        "research_fixture_id",
        "match_date",
        "home_team",
        "away_team",
        "lambda_home_v31",
        "lambda_away_v31",
        "lambda_home_p3g",
        "lambda_away_p3g",
        "lambda_home_p3h",
        "lambda_away_p3h",
        "lambda_total_p3h",
        "rho_applied",
        "p3h_top_scoreline",
        "p3h_expected_total_goals",
        "p3h_home_win",
        "p3h_draw",
        "p3h_away_win",
        "p3h_over_2_5",
        "expected_total_goals_bin",
        "strength_diff_bin",
    ]
    output = scored[output_columns].copy()
    output["selected_gamma"] = float(selected_config["gamma"])
    output["selected_clip"] = float(selected_config["clip_value"])
    output["selected_total_delta"] = float(selected_config["total_delta"])
    output["selected_rho_strategy"] = str(selected_config["rho_strategy"])
    output["model_name"] = MODEL_NAME
    output["model_version"] = MODEL_VERSION
    output["scoreline_layer_uses_p2f"] = False
    return output


def rho_for_row(row: Any, *, lambda_total: float, strategy: str, rho_params: dict[str, Any]) -> float:
    if strategy == "none":
        return 0.0
    if strategy == "global_regularized":
        return float(rho_params.get("rho", 0.0) or 0.0)
    if strategy == "expected_total_bin":
        return float(rho_params.get("bins", {}).get(expected_total_goals_bin(lambda_total), 0.0) or 0.0)
    if strategy == "strength_diff_bin":
        value = getattr(row, "elo_diff_abs", 0.0)
        return float(rho_params.get("bins", {}).get(strength_diff_bin(value), 0.0) or 0.0)
    return 0.0


def expected_total_goals_bin(lambda_total: float) -> str:
    parsed = float(lambda_total)
    if parsed < 2.25:
        return "low_total"
    if parsed < 3.00:
        return "mid_total"
    return "high_total"


def strength_diff_bin(elo_diff_abs: Any) -> str:
    value = abs(float(elo_diff_abs or 0.0))
    if value < 75.0:
        return "close_match"
    if value < 175.0:
        return "medium_match"
    return "mismatch"


def draw_probability_bin(draw_probability: float) -> str:
    value = float(draw_probability)
    if value < 0.22:
        return "low_draw_prob"
    if value < 0.28:
        return "mid_draw_prob"
    return "high_draw_prob"


def normalized_or_raw_elo_abs(values: pd.Series) -> pd.Series:
    parsed = pd.to_numeric(values, errors="coerce").fillna(0.0).abs()
    if float(parsed.max()) <= 5.0:
        return parsed * 400.0
    return parsed


def numeric_series(
    frame: pd.DataFrame,
    column: str,
    *,
    default: float = 0.0,
    default_series: pd.Series | None = None,
) -> pd.Series:
    if column in frame.columns:
        source = frame[column]
    elif default_series is not None:
        source = default_series
    else:
        source = pd.Series(default, index=frame.index)
    return pd.to_numeric(source, errors="coerce").fillna(default)


def prefix_metric(metric: dict[str, Any], prefix: str) -> dict[str, Any]:
    return {
        f"{prefix}_{key}": value
        for key, value in metric.items()
        if key not in {"variant", "split"}
    }


def total_bucket(total_goals: int) -> str:
    return str(total_goals) if int(total_goals) <= 4 else "5+"


def total_bucket_probability(matrix: np.ndarray, bucket: str) -> float:
    total = 0.0
    for home_goals in range(matrix.shape[0]):
        for away_goals in range(matrix.shape[1]):
            if total_bucket(home_goals + away_goals) == bucket:
                total += float(matrix[home_goals, away_goals])
    return total


def result_index(result: str) -> int:
    return {"home_win": 0, "draw": 1, "away_win": 2}.get(str(result), 1)


def top_grid_rows(static_grid: pd.DataFrame, rolling_grid: pd.DataFrame) -> list[dict[str, Any]]:
    merged = static_grid.merge(
        rolling_grid[
            [
                "candidate_id",
                "rolling_mean_scoreline_log_loss",
                "rolling_baseline_mean_scoreline_log_loss",
                "material_fold_worse_count",
            ]
        ],
        on="candidate_id",
        suffixes=("", "_rolling"),
    )
    columns = [
        "candidate_id",
        "gamma",
        "clip_value",
        "total_delta",
        "rho_strategy",
        "rolling_mean_scoreline_log_loss",
        "rolling_baseline_mean_scoreline_log_loss",
        "material_fold_worse_count",
        "all_scoreline_log_loss",
        "all_exact_score_top1_accuracy",
        "all_total_goals_bias",
        "all_over_2_5_gap_abs",
        "all_one_x_two_log_loss",
        "test_scoreline_log_loss",
    ]
    return merged.sort_values("rolling_mean_scoreline_log_loss").head(20)[columns].to_dict("records")


def rolling_policy_summary(rolling_frames: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [
        {
            "fold": frame["fold"],
            "train_year_min": frame["train_year_min"],
            "train_year_max": frame["train_year_max"],
            "validation_years": frame["validation_years"],
            "validation_matches": int(len(frame["validation"])),
            "home_best_iteration": frame["home_best_iteration"],
            "away_best_iteration": frame["away_best_iteration"],
        }
        for frame in rolling_frames
    ]


def render_report(metrics: dict[str, Any], rolling_metrics: dict[str, Any], fixtures: pd.DataFrame) -> str:
    decision = metrics["decision"]
    selected = metrics["selected_candidate"]
    comparison_rows = [
        metrics["baseline_validation"],
        metrics["p3g_validation"],
        metrics["p3h_validation"],
        metrics["baseline_test"],
        metrics["p3g_test"],
        metrics["p3h_test"],
        metrics["baseline_all"],
        metrics["p3g_all"],
        metrics["p3h_all"],
    ]
    guardrail_rows = [{"check": key, "passed": value} for key, value in metrics["checks"].items()]
    selected_fold_rows = rolling_metrics["selected_fold_metrics"]
    recommendation = (
        "P3H can run as shadow because it preserves the useful P3G global signal while production remains blocked."
        if decision["promote_to_shadow"] and not decision["promote_to_production"]
        else "P3H is production-eligible under the current guardrails."
        if decision["promote_to_production"]
        else "P3H does not clear shadow; next candidates should be P3I/P3J: bivariate, Negative Binomial, or Bayesian dynamic attack-defense."
    )
    lines = [
        "# P3H Stabilized Learned Lambda Model",
        "",
        "## Decision",
        "",
        md_table(
            ["metric", "value"],
            [
                ["model_version", MODEL_VERSION],
                ["promote_to_shadow", decision["promote_to_shadow"]],
                ["promote_to_production", decision["promote_to_production"]],
                ["production_change_recommended", decision["production_change_recommended"]],
                ["selected_gamma", selected["gamma"]],
                ["selected_clip", selected["clip_value"]],
                ["selected_total_delta", selected["total_delta"]],
                ["selected_rho_strategy", selected["rho_strategy"]],
                ["reason", decision["reason"]],
                ["recommendation", recommendation],
            ],
        ),
        "",
        "## Guardrails",
        "",
        md_table(["check", "passed"], guardrail_rows),
        "",
        "## Baseline vs P3G vs P3H",
        "",
        md_table(
            [
                "variant",
                "split",
                "matches",
                "scoreline_log_loss",
                "exact_score_top1_accuracy",
                "total_goals_bias",
                "over_2_5_predicted_rate",
                "over_2_5_actual_rate",
                "over_2_5_gap_abs",
                "one_x_two_log_loss",
                "one_x_two_brier",
                "draw_bucket_winner_count",
            ],
            comparison_rows,
        ),
        "",
        "## Rolling Origin",
        "",
        md_table(
            [
                "split",
                "validation_years",
                "matches",
                "baseline_scoreline_log_loss",
                "scoreline_log_loss",
                "scoreline_log_loss_delta_vs_v31",
                "exact_score_top1_accuracy",
                "total_goals_bias",
                "over_2_5_gap_abs",
                "one_x_two_log_loss",
                "draw_bucket_winner_count",
            ],
            selected_fold_rows,
        ),
        "",
        "## Draw Calibration",
        "",
        md_table(
            ["split", "draw_bucket", "matches", "predicted_draw_rate", "observed_draw_rate", "gap"],
            metrics["draw_bucket_calibration"],
        ),
        "",
        "## Segment Performance",
        "",
        md_table(
            [
                "split",
                "segment",
                "bucket",
                "matches",
                "scoreline_log_loss",
                "exact_score_top1_accuracy",
                "total_goals_bias",
                "over_2_5_gap_abs",
                "one_x_two_log_loss",
            ],
            metrics["segment_metrics"],
        ),
        "",
        "## Fixture Shadow Predictions",
        "",
        md_table(
            [
                "match_date",
                "home_team",
                "away_team",
                "lambda_home_v31",
                "lambda_away_v31",
                "lambda_home_p3g",
                "lambda_away_p3g",
                "lambda_home_p3h",
                "lambda_away_p3h",
                "p3h_top_scoreline",
                "p3h_expected_total_goals",
                "p3h_over_2_5",
            ],
            frame_rows(
                fixtures.head(20),
                [
                    "match_date",
                    "home_team",
                    "away_team",
                    "lambda_home_v31",
                    "lambda_away_v31",
                    "lambda_home_p3g",
                    "lambda_away_p3g",
                    "lambda_home_p3h",
                    "lambda_away_p3h",
                    "p3h_top_scoreline",
                    "p3h_expected_total_goals",
                    "p3h_over_2_5",
                ],
            ),
        ),
        "",
        "## Notes",
        "",
        "- P3H does not touch P2F or production simulation endpoints.",
        "- Rolling folds retrain the P3G residual model using only matches before each fold, then apply the P3H shrinkage/calibration grid to the fold.",
        "- Gamma 0 is the Poisson v3.1 anchor; gamma 1 with a high clip is the P3G endpoint.",
    ]
    return "\n".join(lines) + "\n"


def write_outputs(
    outputs: dict[str, Any],
    *,
    metadata_output: Path,
    metrics_output: Path,
    rolling_metrics_output: Path,
    fixture_predictions_output: Path,
    report_output: Path,
) -> None:
    for path in [metadata_output, metrics_output, rolling_metrics_output, fixture_predictions_output, report_output]:
        path.parent.mkdir(parents=True, exist_ok=True)
    metadata_output.write_text(json.dumps(to_builtin(outputs["metadata"]), indent=2, ensure_ascii=True), encoding="utf-8")
    metrics_output.write_text(json.dumps(to_builtin(outputs["metrics"]), indent=2, ensure_ascii=True), encoding="utf-8")
    rolling_metrics_output.write_text(
        json.dumps(to_builtin(outputs["rolling_metrics"]), indent=2, ensure_ascii=True),
        encoding="utf-8",
    )
    outputs["fixture_predictions"].to_csv(fixture_predictions_output, index=False, encoding=DEFAULT_ENCODING)
    report_output.write_text(outputs["report"], encoding="utf-8")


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
    available = [column for column in columns if column in frame.columns]
    return [{column: to_builtin(row.get(column)) for column in available} for row in frame[available].to_dict("records")]


def format_cell(value: Any) -> str:
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return ""
    if isinstance(value, list):
        return ", ".join(str(item) for item in value)
    if isinstance(value, float):
        return f"{value:.6g}"
    text = str(value)
    return text.replace("|", "\\|")


def to_builtin(value: Any) -> Any:
    if isinstance(value, dict):
        return {str(key): to_builtin(item) for key, item in value.items()}
    if isinstance(value, list):
        return [to_builtin(item) for item in value]
    if isinstance(value, tuple):
        return [to_builtin(item) for item in value]
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating,)):
        return float(value)
    if isinstance(value, (np.bool_,)):
        return bool(value)
    if isinstance(value, pd.DataFrame):
        return value.to_dict("records")
    if isinstance(value, pd.Series):
        return value.to_dict()
    try:
        if pd.isna(value):
            return None
    except (TypeError, ValueError):
        pass
    return value


def _read_optional_csv(path: Path) -> pd.DataFrame:
    if not path.exists():
        return pd.DataFrame()
    return pd.read_csv(path, encoding=DEFAULT_ENCODING, low_memory=False)


def _resolve(path: str | Path) -> Path:
    candidate = Path(path)
    return candidate if candidate.is_absolute() else PROJECT_ROOT / candidate


if __name__ == "__main__":
    raise SystemExit(main())
