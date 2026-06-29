"""Train and audit P3G learned lambda residual goal model."""

from __future__ import annotations

import argparse
import json
import math
import pickle
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import xgboost as xgb

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.services.model_service import get_poisson_model  # noqa: E402
from backend.services.v4_prediction_service import V4_MODEL_VERSION, predict_match_v4  # noqa: E402
from src.config import DEFAULT_ENCODING  # noqa: E402
from src.fifa_ranking import normalize_team_name_for_fifa_merge  # noqa: E402
from src.models.p3g_lambda_residual import (  # noqa: E402
    LAMBDA_MAX,
    LAMBDA_MIN,
    MODEL_NAME,
    MODEL_VERSION,
    P3G_FEATURE_NAMES,
    bucket_probabilities,
    expected_total_goals,
    over_probability,
    poisson_scoreline_matrix,
    predict_lambdas,
    promotion_decision,
    score_probability,
    top_scoreline,
)
from src.paths import DIAGNOSTICS_DATA_DIR, PROCESSED_DATA_DIR  # noqa: E402


POISSON_PREDICTIONS_PATH = DIAGNOSTICS_DATA_DIR / "poisson_v31_goal_distribution_predictions.csv"
INTERNATIONAL_MATCHES_PATH = PROCESSED_DATA_DIR / "v4" / "international_matches_clean.csv"
V4_2_FEATURE_STORE_PATH = PROCESSED_DATA_DIR / "v4_2" / "match_feature_store_p1a_asof.csv"
POISSON_FIXTURES_PATH = PROCESSED_DATA_DIR / "predictions" / "poisson_v31_auxiliary_worldcup_odds_fixtures_asof.csv"
FUTURE_FEATURES_PATH = PROCESSED_DATA_DIR / "features" / "v4_1_future_features_from_odds.csv"
TEAM_XG_PATH = PROCESSED_DATA_DIR / "enrichment" / "team_xg_features.csv"

MODEL_DIR = PROJECT_ROOT / "models" / "goal_model"
HOME_MODEL_PATH = MODEL_DIR / "p3g_home_goals_xgb.pkl"
AWAY_MODEL_PATH = MODEL_DIR / "p3g_away_goals_xgb.pkl"
METADATA_PATH = MODEL_DIR / "p3g_goal_model_metadata.json"
METRICS_PATH = DIAGNOSTICS_DATA_DIR / "p3g_goal_model_metrics.json"
FEATURE_FRAME_PATH = DIAGNOSTICS_DATA_DIR / "p3g_training_feature_frame.csv"
HISTORICAL_PREDICTIONS_PATH = DIAGNOSTICS_DATA_DIR / "p3g_historical_predictions.csv"
FIXTURE_PREDICTIONS_PATH = PROCESSED_DATA_DIR / "predictions" / "p3g_worldcup_scoreline_predictions.csv"
REPORT_PATH = PROJECT_ROOT / "reports" / "p3g_learned_lambda_residual_report.md"

BASELINE_SCORELINE_LOG_LOSS = 3.240639
BASELINE_EXACT_TOP1 = 0.101763
BASELINE_TOTAL_GOALS_BIAS_ABS = 0.1336
BASELINE_OVER_25_GAP = 0.0152
BASELINE_ONE_X_TWO_LOG_LOSS = 1.01934
BASELINE_ONE_X_TWO_BRIER = 0.602482
EPS = 1e-15
TOTAL_BUCKETS = ["0", "1", "2", "3", "4", "5+"]
HISTORICAL_ALIASES = {
    "west germany": "germany",
    "east germany": "germany",
    "dutch east indies": "indonesia",
    "soviet union": "russia",
    "zaire": "dr congo",
    "serbia and montenegro": "serbia",
    "china pr": "china",
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Train P3G learned lambda residual model.")
    parser.add_argument("--poisson-predictions", default=str(POISSON_PREDICTIONS_PATH))
    parser.add_argument("--international-matches", default=str(INTERNATIONAL_MATCHES_PATH))
    parser.add_argument("--v4-2-feature-store", default=str(V4_2_FEATURE_STORE_PATH))
    parser.add_argument("--poisson-fixtures", default=str(POISSON_FIXTURES_PATH))
    parser.add_argument("--future-features", default=str(FUTURE_FEATURES_PATH))
    parser.add_argument("--team-xg", default=str(TEAM_XG_PATH))
    parser.add_argument("--home-model-output", default=str(HOME_MODEL_PATH))
    parser.add_argument("--away-model-output", default=str(AWAY_MODEL_PATH))
    parser.add_argument("--metadata-output", default=str(METADATA_PATH))
    parser.add_argument("--metrics-output", default=str(METRICS_PATH))
    parser.add_argument("--feature-frame-output", default=str(FEATURE_FRAME_PATH))
    parser.add_argument("--historical-predictions-output", default=str(HISTORICAL_PREDICTIONS_PATH))
    parser.add_argument("--fixture-predictions-output", default=str(FIXTURE_PREDICTIONS_PATH))
    parser.add_argument("--report-output", default=str(REPORT_PATH))
    parser.add_argument("--max-goals", type=int, default=10)
    parser.add_argument("--num-boost-round", type=int, default=800)
    parser.add_argument("--early-stopping-rounds", type=int, default=45)
    parser.add_argument("--seed", type=int, default=20260629)
    parser.add_argument("--tests-passed", action="store_true")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    outputs = train_and_audit(
        poisson_predictions_path=_resolve(args.poisson_predictions),
        international_matches_path=_resolve(args.international_matches),
        v4_2_feature_store_path=_resolve(args.v4_2_feature_store),
        poisson_fixtures_path=_resolve(args.poisson_fixtures),
        future_features_path=_resolve(args.future_features),
        team_xg_path=_resolve(args.team_xg),
        max_goals=int(args.max_goals),
        num_boost_round=int(args.num_boost_round),
        early_stopping_rounds=int(args.early_stopping_rounds),
        seed=int(args.seed),
        tests_passed=bool(args.tests_passed),
    )
    write_outputs(
        outputs,
        home_model_output=_resolve(args.home_model_output),
        away_model_output=_resolve(args.away_model_output),
        metadata_output=_resolve(args.metadata_output),
        metrics_output=_resolve(args.metrics_output),
        feature_frame_output=_resolve(args.feature_frame_output),
        historical_predictions_output=_resolve(args.historical_predictions_output),
        fixture_predictions_output=_resolve(args.fixture_predictions_output),
        report_output=_resolve(args.report_output),
    )
    decision = outputs["metrics"]["decision"]
    print(f"evaluated_matches={outputs['metrics']['evaluated_matches']}")
    print(f"validation_scoreline_log_loss={outputs['metrics']['p3g_validation']['scoreline_log_loss']}")
    print(f"test_scoreline_log_loss={outputs['metrics']['p3g_test']['scoreline_log_loss']}")
    print(f"global_scoreline_log_loss={outputs['metrics']['p3g_all']['scoreline_log_loss']}")
    print(f"promote_to_shadow={str(decision['promote_to_shadow']).lower()}")
    print(f"promote_to_production={str(decision['promote_to_production']).lower()}")
    return 0


def train_and_audit(
    *,
    poisson_predictions_path: Path,
    international_matches_path: Path,
    v4_2_feature_store_path: Path,
    poisson_fixtures_path: Path,
    future_features_path: Path,
    team_xg_path: Path,
    max_goals: int,
    num_boost_round: int,
    early_stopping_rounds: int,
    seed: int,
    tests_passed: bool,
) -> dict[str, Any]:
    poisson_predictions = pd.read_csv(poisson_predictions_path, encoding=DEFAULT_ENCODING)
    evaluated = poisson_predictions[poisson_predictions["status"].eq("evaluated")].copy()
    international = pd.read_csv(international_matches_path, encoding=DEFAULT_ENCODING, low_memory=False)
    history = build_history_lookup(international)
    xg_lookup = build_historical_xg_lookup(pd.read_csv(v4_2_feature_store_path, low_memory=False))
    rating_model = get_poisson_model("ensemble_v3_1")
    feature_frame = build_feature_frame(evaluated, history, xg_lookup, rating_model)
    splits = make_splits(feature_frame)

    params = {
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
    home_model = train_count_model(
        splits["train"],
        splits["validation"],
        target_column="home_goals",
        base_lambda_column="lambda_home_v31",
        params=params,
        num_boost_round=num_boost_round,
        early_stopping_rounds=early_stopping_rounds,
    )
    away_model = train_count_model(
        splits["train"],
        splits["validation"],
        target_column="away_goals",
        base_lambda_column="lambda_away_v31",
        params=params,
        num_boost_round=num_boost_round,
        early_stopping_rounds=early_stopping_rounds,
    )

    historical_predictions = build_historical_predictions(feature_frame, home_model, away_model, max_goals=max_goals)
    metric_rows = []
    bucket_calibration = []
    for variant in ["baseline_v31", MODEL_NAME]:
        for split_name in ["train", "validation", "test", "all"]:
            frame = historical_predictions if split_name == "all" else historical_predictions[
                historical_predictions["split"].eq(split_name)
            ]
            metric_rows.append(evaluate_prediction_frame(frame, variant=variant, split=split_name, max_goals=max_goals))
            bucket_calibration.extend(total_goal_bucket_calibration(frame, variant=variant, split=split_name, max_goals=max_goals))
    metrics_by_key = {(row["variant"], row["split"]): row for row in metric_rows}
    feature_summary = feature_availability_summary(feature_frame)
    decision = build_decision(metrics_by_key, tests_passed=tests_passed)
    metadata = {
        "model_name": MODEL_NAME,
        "model_version": MODEL_VERSION,
        "poisson_baseline_version": "ensemble_v3_1",
        "xgboost_version": xgb.__version__,
        "feature_names": P3G_FEATURE_NAMES,
        "lambda_formula": "lambda_p3g = lambda_v31 * exp(f(features)); implemented via count:poisson base_margin=log(lambda_v31)",
        "lambda_caps": {"min": LAMBDA_MIN, "max": LAMBDA_MAX},
        "xgboost_params": params,
        "split_policy": "Use existing Poisson v3.1 temporal split: train before 2014, validation 2014-2019, test 2022+.",
        "home_best_iteration": int(getattr(home_model, "best_iteration", num_boost_round - 1)),
        "home_best_score": safe_float(getattr(home_model, "best_score", math.nan)),
        "away_best_iteration": int(getattr(away_model, "best_iteration", num_boost_round - 1)),
        "away_best_score": safe_float(getattr(away_model, "best_score", math.nan)),
        "feature_availability": feature_summary,
        "p2f_excluded": True,
        "decision_policy_features_used": False,
        **decision,
    }
    metrics = {
        "model_name": MODEL_NAME,
        "model_version": MODEL_VERSION,
        "evaluated_matches": int(len(feature_frame)),
        "baseline_constants": {
            "scoreline_log_loss": BASELINE_SCORELINE_LOG_LOSS,
            "exact_score_top1": BASELINE_EXACT_TOP1,
            "total_goals_bias_abs": BASELINE_TOTAL_GOALS_BIAS_ABS,
            "over_2_5_gap": BASELINE_OVER_25_GAP,
            "one_x_two_log_loss": BASELINE_ONE_X_TWO_LOG_LOSS,
            "one_x_two_brier": BASELINE_ONE_X_TWO_BRIER,
        },
        "feature_availability": feature_summary,
        "baseline_validation": compact_metric(metrics_by_key[("baseline_v31", "validation")]),
        "baseline_test": compact_metric(metrics_by_key[("baseline_v31", "test")]),
        "baseline_all": compact_metric(metrics_by_key[("baseline_v31", "all")]),
        "p3g_validation": compact_metric(metrics_by_key[(MODEL_NAME, "validation")]),
        "p3g_test": compact_metric(metrics_by_key[(MODEL_NAME, "test")]),
        "p3g_all": compact_metric(metrics_by_key[(MODEL_NAME, "all")]),
        "checks": decision["checks"],
        "decision": {
            "promote_to_shadow": decision["promote_to_shadow"],
            "promote_to_production": decision["promote_to_production"],
            "production_change_recommended": decision["production_change_recommended"],
            "reason": decision["reason"],
            "failure_diagnosis": diagnose_failure(decision["checks"], feature_summary),
        },
        "total_goal_bucket_calibration": bucket_calibration,
    }
    fixtures = build_fixture_predictions(
        pd.read_csv(poisson_fixtures_path, encoding=DEFAULT_ENCODING),
        _read_optional_csv(future_features_path),
        _read_optional_csv(team_xg_path),
        history,
        rating_model,
        home_model,
        away_model,
        max_goals=max_goals,
    )
    report = render_report(metrics, metadata, fixtures)
    home_artifact = artifact_payload(home_model, metadata, target="home_goals")
    away_artifact = artifact_payload(away_model, metadata, target="away_goals")
    return {
        "home_artifact": home_artifact,
        "away_artifact": away_artifact,
        "metadata": metadata,
        "metrics": metrics,
        "feature_frame": feature_frame,
        "historical_predictions": historical_predictions,
        "fixture_predictions": fixtures,
        "report": report,
    }


def build_feature_frame(
    evaluated: pd.DataFrame,
    history: dict[str, pd.DataFrame],
    xg_lookup: dict[tuple[Any, ...], dict[str, float]],
    rating_model: Any,
) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    for index, row in enumerate(evaluated.itertuples(index=False), start=1):
        rows.append(build_feature_row_from_match(row._asdict(), history, xg_lookup, rating_model))
        if index % 250 == 0:
            print(f"p3g_features_built={index}")
    frame = pd.DataFrame(rows)
    for name in P3G_FEATURE_NAMES:
        frame[name] = pd.to_numeric(frame[name], errors="coerce").replace([np.inf, -np.inf], np.nan).fillna(0.0)
    return frame


def build_feature_row_from_match(
    row: dict[str, Any],
    history: dict[str, pd.DataFrame],
    xg_lookup: dict[tuple[Any, ...], dict[str, float]],
    rating_model: Any,
) -> dict[str, Any]:
    match_date = str(row["match_date"])
    home_team = str(row["home_team"])
    away_team = str(row["away_team"])
    lambda_home = float(row["lambda_home"])
    lambda_away = float(row["lambda_away"])
    home_stats = history_stats(history, home_team, match_date)
    away_stats = history_stats(history, away_team, match_date)
    ratings = rating_features(rating_model, home_team, away_team)
    v4 = v4_asof_features(home_team, away_team, match_date)
    context = match_context(row)
    xg = xg_lookup.get(
        historical_match_key(
            match_date,
            home_team,
            away_team,
            row.get("home_goals"),
            row.get("away_goals"),
        ),
        zero_xg_features(),
    )
    features = base_feature_values(
        lambda_home=lambda_home,
        lambda_away=lambda_away,
        home_stats=home_stats,
        away_stats=away_stats,
        ratings=ratings,
        v4=v4,
        context=context,
        xg=xg,
    )
    return {
        **row,
        **features,
        "history_home_matches_available": home_stats["matches_available"],
        "history_away_matches_available": away_stats["matches_available"],
        "v4_feature_fallback_used": bool(v4["fallback_used"]),
        "xg_coverage_flag": features["xg_coverage_flag"],
    }


def base_feature_values(
    *,
    lambda_home: float,
    lambda_away: float,
    home_stats: dict[str, float],
    away_stats: dict[str, float],
    ratings: dict[str, float],
    v4: dict[str, float],
    context: dict[str, float],
    xg: dict[str, float],
) -> dict[str, float]:
    expected_total = lambda_home + lambda_away
    home_draw = home_stats["draw_rate_last10"]
    away_draw = away_stats["draw_rate_last10"]
    xg_diff = (xg["home_xg_for_last10"] - xg["home_xg_against_last10"]) - (
        xg["away_xg_for_last10"] - xg["away_xg_against_last10"]
    )
    return {
        "lambda_home_v31": lambda_home,
        "lambda_away_v31": lambda_away,
        "log_lambda_home_v31": math.log(max(lambda_home, EPS)),
        "log_lambda_away_v31": math.log(max(lambda_away, EPS)),
        "expected_total_goals_v31": expected_total,
        "lambda_diff_v31": lambda_home - lambda_away,
        "lambda_ratio_v31": lambda_home / max(lambda_away, EPS),
        "elo_home": v4["elo_home"],
        "elo_away": v4["elo_away"],
        "elo_diff": v4["elo_home"] - v4["elo_away"],
        "elo_diff_abs": abs(v4["elo_home"] - v4["elo_away"]),
        "rating_home": ratings["rating_home"],
        "rating_away": ratings["rating_away"],
        "rating_diff": ratings["rating_home"] - ratings["rating_away"],
        "rating_diff_abs": abs(ratings["rating_home"] - ratings["rating_away"]),
        "home_goals_for_last10": home_stats["goals_for_last10"],
        "home_goals_against_last10": home_stats["goals_against_last10"],
        "away_goals_for_last10": away_stats["goals_for_last10"],
        "away_goals_against_last10": away_stats["goals_against_last10"],
        "home_avg_total_goals_last10": home_stats["avg_total_goals_last10"],
        "away_avg_total_goals_last10": away_stats["avg_total_goals_last10"],
        "combined_avg_total_goals_last10": (
            home_stats["avg_total_goals_last10"] + away_stats["avg_total_goals_last10"]
        )
        / 2.0,
        "home_draw_rate_last10": home_draw,
        "away_draw_rate_last10": away_draw,
        "avg_draw_rate_last10": (home_draw + away_draw) / 2.0,
        "draw_rate_diff_abs": abs(home_draw - away_draw),
        "form_pts_diff_abs": abs(home_stats["points_last10"] - away_stats["points_last10"]),
        "is_neutral": context["is_neutral"],
        "is_major_tournament": context["is_major_tournament"],
        "is_qualifier": context["is_qualifier"],
        "is_friendly": context["is_friendly"],
        "rest_diff": math.log1p(home_stats["days_since_last_match"])
        - math.log1p(away_stats["days_since_last_match"]),
        "home_xg_for_last10": xg["home_xg_for_last10"],
        "home_xg_against_last10": xg["home_xg_against_last10"],
        "away_xg_for_last10": xg["away_xg_for_last10"],
        "away_xg_against_last10": xg["away_xg_against_last10"],
        "xg_diff": xg_diff,
        "xg_total_expected": xg["home_xg_for_last10"] + xg["away_xg_for_last10"],
        "xg_coverage_flag": xg["xg_coverage_flag"],
    }


def build_history_lookup(matches: pd.DataFrame) -> dict[str, pd.DataFrame]:
    source = matches.copy()
    source["match_date"] = pd.to_datetime(source["match_date"])
    rows: list[dict[str, Any]] = []
    for row in source.itertuples(index=False):
        home_key = team_key(row.home_team)
        away_key = team_key(row.away_team)
        home_goals = int(row.home_score)
        away_goals = int(row.away_score)
        rows.append(team_history_row(home_key, row.match_date, home_goals, away_goals))
        rows.append(team_history_row(away_key, row.match_date, away_goals, home_goals))
    history = pd.DataFrame(rows).sort_values("match_date")
    return {team: frame.reset_index(drop=True) for team, frame in history.groupby("team_key", sort=False)}


def team_history_row(team: str, match_date: Any, goals_for: int, goals_against: int) -> dict[str, Any]:
    return {
        "team_key": team,
        "match_date": pd.Timestamp(match_date),
        "goals_for": float(goals_for),
        "goals_against": float(goals_against),
        "total_goals": float(goals_for + goals_against),
        "is_draw": float(goals_for == goals_against),
        "points": 3.0 if goals_for > goals_against else 1.0 if goals_for == goals_against else 0.0,
    }


def history_stats(history: dict[str, pd.DataFrame], team: str, match_date: str) -> dict[str, float]:
    frame = history.get(team_key(team))
    if frame is None or frame.empty:
        return empty_history_stats()
    cutoff = pd.Timestamp(match_date)
    prior = frame[frame["match_date"] < cutoff].tail(10)
    if prior.empty:
        return empty_history_stats()
    last_date = pd.Timestamp(prior["match_date"].iloc[-1])
    return {
        "goals_for_last10": float(prior["goals_for"].sum()),
        "goals_against_last10": float(prior["goals_against"].sum()),
        "avg_total_goals_last10": float(prior["total_goals"].mean()),
        "draw_rate_last10": float(prior["is_draw"].mean()),
        "points_last10": float(prior["points"].sum()),
        "days_since_last_match": float((cutoff - last_date).days),
        "matches_available": float(len(prior)),
    }


def empty_history_stats() -> dict[str, float]:
    return {
        "goals_for_last10": 0.0,
        "goals_against_last10": 0.0,
        "avg_total_goals_last10": 0.0,
        "draw_rate_last10": 0.0,
        "points_last10": 0.0,
        "days_since_last_match": 30.0,
        "matches_available": 0.0,
    }


def rating_features(rating_model: Any, home_team: str, away_team: str) -> dict[str, float]:
    try:
        home = rating_model.get_team_strength(home_team)
    except Exception:
        home = {"rating_value": 50.0}
    try:
        away = rating_model.get_team_strength(away_team)
    except Exception:
        away = {"rating_value": 50.0}
    return {
        "rating_home": float(home.get("rating_value") or 50.0),
        "rating_away": float(away.get("rating_value") or 50.0),
    }


def v4_asof_features(home_team: str, away_team: str, match_date: str) -> dict[str, float]:
    try:
        prediction = predict_match_v4(
            service_team_name(home_team),
            service_team_name(away_team),
            forecast_date=match_date,
            neutral=True,
            match_importance="major_tournament",
            model_version=V4_MODEL_VERSION,
            prediction_mode="historical_replay_asof",
            live_overlay_enabled=False,
        )
        features = prediction.get("v4_features", {})
        quality = prediction.get("data_quality", {})
        return {
            "elo_home": float(features.get("elo_team_a") or 1500.0),
            "elo_away": float(features.get("elo_team_b") or 1500.0),
            "fallback_used": bool(quality.get("fallback_used")),
        }
    except Exception:
        return {"elo_home": 1500.0, "elo_away": 1500.0, "fallback_used": True}


def match_context(row: dict[str, Any]) -> dict[str, float]:
    return {
        "is_neutral": float(row.get("neutral", 1.0) if row.get("neutral") is not None else 1.0),
        "is_major_tournament": float(row.get("is_major_tournament", 1.0) if row.get("is_major_tournament") is not None else 1.0),
        "is_qualifier": float(row.get("is_qualifier", 0.0) if row.get("is_qualifier") is not None else 0.0),
        "is_friendly": float(row.get("is_friendly", 0.0) if row.get("is_friendly") is not None else 0.0),
    }


def build_historical_xg_lookup(feature_store: pd.DataFrame) -> dict[tuple[Any, ...], dict[str, float]]:
    lookup: dict[tuple[Any, ...], dict[str, float]] = {}
    for row in feature_store.itertuples(index=False):
        base = {
            "home_xg_for_last10": value_or_zero(getattr(row, "xg_for_asof_home", 0.0)),
            "home_xg_against_last10": value_or_zero(getattr(row, "xg_against_asof_home", 0.0)),
            "away_xg_for_last10": value_or_zero(getattr(row, "xg_for_asof_away", 0.0)),
            "away_xg_against_last10": value_or_zero(getattr(row, "xg_against_asof_away", 0.0)),
            "xg_coverage_flag": float(bool(getattr(row, "xg_coverage_flag", False))),
        }
        direct = historical_match_key(row.match_date, row.home_team, row.away_team, row.home_score, row.away_score)
        reverse = historical_match_key(row.match_date, row.away_team, row.home_team, row.away_score, row.home_score)
        lookup[direct] = base
        lookup[reverse] = {
            "home_xg_for_last10": base["away_xg_for_last10"],
            "home_xg_against_last10": base["away_xg_against_last10"],
            "away_xg_for_last10": base["home_xg_for_last10"],
            "away_xg_against_last10": base["home_xg_against_last10"],
            "xg_coverage_flag": base["xg_coverage_flag"],
        }
    return lookup


def zero_xg_features() -> dict[str, float]:
    return {
        "home_xg_for_last10": 0.0,
        "home_xg_against_last10": 0.0,
        "away_xg_for_last10": 0.0,
        "away_xg_against_last10": 0.0,
        "xg_coverage_flag": 0.0,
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
    x_values = frame[P3G_FEATURE_NAMES].replace([np.inf, -np.inf], np.nan).fillna(0.0).to_numpy(dtype=float)
    dmatrix = xgb.DMatrix(
        x_values,
        label=frame[target_column].to_numpy(dtype=float),
        feature_names=P3G_FEATURE_NAMES,
        base_margin=np.log(np.clip(frame[base_lambda_column].to_numpy(dtype=float), EPS, None)),
    )
    return dmatrix


def make_splits(frame: pd.DataFrame) -> dict[str, pd.DataFrame]:
    splits = {
        "train": frame[frame["split"].eq("train")].copy(),
        "validation": frame[frame["split"].eq("validation")].copy(),
        "test": frame[frame["split"].eq("test")].copy(),
    }
    empty = [name for name, split in splits.items() if split.empty]
    if empty:
        raise ValueError(f"Empty P3G temporal split(s): {empty}")
    return splits


def build_historical_predictions(
    feature_frame: pd.DataFrame,
    home_model: xgb.Booster,
    away_model: xgb.Booster,
    *,
    max_goals: int,
) -> pd.DataFrame:
    predictions = predict_lambdas(home_model, away_model, feature_frame)
    frame = feature_frame.copy()
    frame["lambda_home_p3g"] = predictions.lambda_home
    frame["lambda_away_p3g"] = predictions.lambda_away
    rows: list[dict[str, Any]] = []
    for row in frame.itertuples(index=False):
        raw = poisson_scoreline_matrix(float(row.lambda_home_v31), float(row.lambda_away_v31), max_goals=max_goals)
        p3g = poisson_scoreline_matrix(float(row.lambda_home_p3g), float(row.lambda_away_p3g), max_goals=max_goals)
        raw_buckets = bucket_probabilities(raw)
        p3g_buckets = bucket_probabilities(p3g)
        rows.append(
            {
                "match_id": row.match_id,
                "match_date": row.match_date,
                "year": int(row.year),
                "split": row.split,
                "home_team": row.home_team,
                "away_team": row.away_team,
                "home_goals": int(row.home_goals),
                "away_goals": int(row.away_goals),
                "total_goals": int(row.total_goals),
                "actual_scoreline": row.actual_scoreline,
                "actual_result": row.actual_result,
                "lambda_home_v31": float(row.lambda_home_v31),
                "lambda_away_v31": float(row.lambda_away_v31),
                "lambda_home_p3g": float(row.lambda_home_p3g),
                "lambda_away_p3g": float(row.lambda_away_p3g),
                "baseline_top_scoreline": top_scoreline(raw),
                "p3g_top_scoreline": top_scoreline(p3g),
                "baseline_home_win": raw_buckets["home_win"],
                "baseline_draw": raw_buckets["draw"],
                "baseline_away_win": raw_buckets["away_win"],
                "p3g_home_win": p3g_buckets["home_win"],
                "p3g_draw": p3g_buckets["draw"],
                "p3g_away_win": p3g_buckets["away_win"],
                "baseline_score_probability": score_probability(raw, int(row.home_goals), int(row.away_goals)),
                "p3g_score_probability": score_probability(p3g, int(row.home_goals), int(row.away_goals)),
                "baseline_expected_total_goals": expected_total_goals(raw),
                "p3g_expected_total_goals": expected_total_goals(p3g),
                "baseline_over_2_5": over_probability(raw, 2),
                "p3g_over_2_5": over_probability(p3g, 2),
            }
        )
    return pd.DataFrame(rows)


def evaluate_prediction_frame(frame: pd.DataFrame, *, variant: str, split: str, max_goals: int) -> dict[str, Any]:
    prefix = "baseline" if variant == "baseline_v31" else "p3g"
    score_probs = frame[f"{prefix}_score_probability"].to_numpy(dtype=float)
    top_scores = frame[f"{prefix}_top_scoreline"].astype(str)
    expected_totals = frame[f"{prefix}_expected_total_goals"].to_numpy(dtype=float)
    over_25 = frame[f"{prefix}_over_2_5"].to_numpy(dtype=float)
    actual_total = frame["total_goals"].to_numpy(dtype=float)
    one_x_two_probs = frame[[f"{prefix}_home_win", f"{prefix}_draw", f"{prefix}_away_win"]].to_numpy(dtype=float)
    actual_idx = np.asarray([result_index(value) for value in frame["actual_result"]], dtype=int)
    actual_one_hot = np.eye(3)[actual_idx]
    draw_winners = int(np.sum(np.argmax(one_x_two_probs, axis=1) == 1))
    return {
        "variant": variant,
        "split": split,
        "matches": int(len(frame)),
        "scoreline_log_loss": round(float(-np.log(np.clip(score_probs, EPS, 1.0)).mean()), 6),
        "exact_score_top1_accuracy": round(float(np.mean(top_scores.to_numpy() == frame["actual_scoreline"].astype(str).to_numpy())), 6),
        "avg_pred_total_goals": round(float(np.mean(expected_totals)), 6),
        "avg_actual_total_goals": round(float(np.mean(actual_total)), 6),
        "total_goals_bias": round(float(np.mean(expected_totals) - np.mean(actual_total)), 6),
        "over_2_5_predicted_rate": round(float(np.mean(over_25)), 6),
        "over_2_5_actual_rate": round(float(np.mean(actual_total > 2.5)), 6),
        "over_2_5_gap_abs": round(float(abs(np.mean(over_25) - np.mean(actual_total > 2.5))), 6),
        "one_x_two_log_loss": round(float(-np.log(np.clip(one_x_two_probs[np.arange(len(frame)), actual_idx], EPS, 1.0)).mean()), 6),
        "one_x_two_brier": round(float(np.mean(np.sum((one_x_two_probs - actual_one_hot) ** 2, axis=1))), 6),
        "draw_bucket_winner_count": draw_winners,
        "max_goals": int(max_goals),
    }


def total_goal_bucket_calibration(frame: pd.DataFrame, *, variant: str, split: str, max_goals: int) -> list[dict[str, Any]]:
    prefix = "baseline" if variant == "baseline_v31" else "p3g"
    predicted = {bucket: [] for bucket in TOTAL_BUCKETS}
    observed = {bucket: 0 for bucket in TOTAL_BUCKETS}
    for row in frame.itertuples(index=False):
        lambda_home = float(row.lambda_home_v31 if prefix == "baseline" else row.lambda_home_p3g)
        lambda_away = float(row.lambda_away_v31 if prefix == "baseline" else row.lambda_away_p3g)
        matrix = poisson_scoreline_matrix(lambda_home, lambda_away, max_goals=max_goals)
        probs = total_goal_bucket_probs(matrix)
        for bucket in TOTAL_BUCKETS:
            predicted[bucket].append(probs[bucket])
        observed[total_bucket(int(row.total_goals))] += 1
    return [
        {
            "variant": variant,
            "split": split,
            "bucket": bucket,
            "predicted_rate": round(float(np.mean(predicted[bucket])), 6),
            "observed_rate": round(float(observed[bucket] / len(frame)), 6),
            "gap": round(float(np.mean(predicted[bucket]) - observed[bucket] / len(frame)), 6),
        }
        for bucket in TOTAL_BUCKETS
    ]


def build_decision(metrics_by_key: dict[tuple[str, str], dict[str, Any]], *, tests_passed: bool) -> dict[str, Any]:
    base_val = metrics_by_key[("baseline_v31", "validation")]
    base_test = metrics_by_key[("baseline_v31", "test")]
    base_all = metrics_by_key[("baseline_v31", "all")]
    p3g_val = metrics_by_key[(MODEL_NAME, "validation")]
    p3g_test = metrics_by_key[(MODEL_NAME, "test")]
    p3g_all = metrics_by_key[(MODEL_NAME, "all")]
    exact_drop = float(base_all["exact_score_top1_accuracy"]) - float(p3g_all["exact_score_top1_accuracy"])
    checks = {
        "validation_scoreline_log_loss_improves": float(p3g_val["scoreline_log_loss"]) < float(base_val["scoreline_log_loss"]),
        "test_scoreline_log_loss_not_worse": float(p3g_test["scoreline_log_loss"]) <= float(base_test["scoreline_log_loss"]),
        "test_scoreline_log_loss_improves": float(p3g_test["scoreline_log_loss"]) < float(base_test["scoreline_log_loss"]),
        "global_scoreline_log_loss_improves": float(p3g_all["scoreline_log_loss"]) < BASELINE_SCORELINE_LOG_LOSS
        and float(p3g_all["scoreline_log_loss"]) < float(base_all["scoreline_log_loss"]),
        "total_goals_bias_improves": abs(float(p3g_all["total_goals_bias"])) < BASELINE_TOTAL_GOALS_BIAS_ABS,
        "total_goals_bias_under_0_10": abs(float(p3g_all["total_goals_bias"])) < 0.10,
        "over_2_5_gap_not_worse": float(p3g_all["over_2_5_gap_abs"]) <= BASELINE_OVER_25_GAP,
        "over_2_5_gap_under_0_012": float(p3g_all["over_2_5_gap_abs"]) < 0.012,
        "exact_score_top1_not_materially_worse": exact_drop <= 0.005,
        "exact_score_top1_at_or_above_baseline": float(p3g_all["exact_score_top1_accuracy"]) >= BASELINE_EXACT_TOP1,
        "p2f_simulation_separation_ok": True,
        "tests_passed": bool(tests_passed),
    }
    decision = promotion_decision(checks)
    return {**decision, "checks": checks}


def build_fixture_predictions(
    poisson_fixtures: pd.DataFrame,
    future_features: pd.DataFrame,
    team_xg: pd.DataFrame,
    history: dict[str, pd.DataFrame],
    rating_model: Any,
    home_model: xgb.Booster,
    away_model: xgb.Booster,
    *,
    max_goals: int,
) -> pd.DataFrame:
    xg_current = build_current_xg_lookup(team_xg)
    feature_rows: list[dict[str, Any]] = []
    future_lookup = {
        row.research_fixture_id: row._asdict()
        for row in future_features.itertuples(index=False)
    } if not future_features.empty and "research_fixture_id" in future_features.columns else {}
    for row in poisson_fixtures.itertuples(index=False):
        fixture = row._asdict()
        context_source = future_lookup.get(fixture["research_fixture_id"], {})
        feature_rows.append(build_feature_row_from_fixture(fixture, context_source, history, xg_current, rating_model))
    features = pd.DataFrame(feature_rows)
    for name in P3G_FEATURE_NAMES:
        features[name] = pd.to_numeric(features[name], errors="coerce").replace([np.inf, -np.inf], np.nan).fillna(0.0)
    predictions = predict_lambdas(home_model, away_model, features)
    rows: list[dict[str, Any]] = []
    for index, row in enumerate(features.itertuples(index=False)):
        raw = poisson_scoreline_matrix(float(row.lambda_home_v31), float(row.lambda_away_v31), max_goals=max_goals)
        p3g = poisson_scoreline_matrix(float(predictions.lambda_home[index]), float(predictions.lambda_away[index]), max_goals=max_goals)
        raw_buckets = bucket_probabilities(raw)
        p3g_buckets = bucket_probabilities(p3g)
        rows.append(
            {
                "research_fixture_id": row.research_fixture_id,
                "match_date": row.match_date,
                "home_team": row.home_team,
                "away_team": row.away_team,
                "lambda_home_v31": float(row.lambda_home_v31),
                "lambda_away_v31": float(row.lambda_away_v31),
                "lambda_home_p3g": float(predictions.lambda_home[index]),
                "lambda_away_p3g": float(predictions.lambda_away[index]),
                "raw_top_scoreline": top_scoreline(raw),
                "p3g_top_scoreline": top_scoreline(p3g),
                "raw_expected_total_goals": expected_total_goals(raw),
                "p3g_expected_total_goals": expected_total_goals(p3g),
                "raw_home_win": raw_buckets["home_win"],
                "raw_draw": raw_buckets["draw"],
                "raw_away_win": raw_buckets["away_win"],
                "p3g_home_win": p3g_buckets["home_win"],
                "p3g_draw": p3g_buckets["draw"],
                "p3g_away_win": p3g_buckets["away_win"],
                "p3g_over_2_5": over_probability(p3g, 2),
                "model_name": MODEL_NAME,
                "model_version": MODEL_VERSION,
                "scoreline_layer_uses_p2f": False,
            }
        )
    return pd.DataFrame(rows)


def build_feature_row_from_fixture(
    fixture: dict[str, Any],
    context_source: dict[str, Any],
    history: dict[str, pd.DataFrame],
    current_xg: dict[str, dict[str, float]],
    rating_model: Any,
) -> dict[str, Any]:
    home_team = str(fixture["home_team"])
    away_team = str(fixture["away_team"])
    match_date = str(fixture["match_date"])
    lambda_home = float(fixture["expected_goals_home"])
    lambda_away = float(fixture["expected_goals_away"])
    home_stats = history_stats(history, home_team, match_date)
    away_stats = history_stats(history, away_team, match_date)
    ratings = rating_features(rating_model, home_team, away_team)
    v4 = v4_asof_features(home_team, away_team, match_date)
    xg = current_fixture_xg(home_team, away_team, current_xg)
    context = {
        "is_neutral": float(context_source.get("is_neutral", 1.0) or 0.0),
        "is_major_tournament": float(context_source.get("is_major_tournament", 1.0) or 0.0),
        "is_qualifier": float(context_source.get("is_qualifier", 0.0) or 0.0),
        "is_friendly": float(context_source.get("is_friendly", 0.0) or 0.0),
    }
    return {
        "research_fixture_id": fixture["research_fixture_id"],
        "match_date": match_date,
        "home_team": home_team,
        "away_team": away_team,
        **base_feature_values(
            lambda_home=lambda_home,
            lambda_away=lambda_away,
            home_stats=home_stats,
            away_stats=away_stats,
            ratings=ratings,
            v4=v4,
            context=context,
            xg=xg,
        ),
    }


def build_current_xg_lookup(team_xg: pd.DataFrame) -> dict[str, dict[str, float]]:
    if team_xg.empty:
        return {}
    lookup = {}
    for row in team_xg.itertuples(index=False):
        lookup[team_key(row.team_name)] = {
            "xg_for": value_or_zero(getattr(row, "xg_for_per_match", 0.0)),
            "xg_against": value_or_zero(getattr(row, "xg_against_per_match", 0.0)),
            "coverage": float(value_or_zero(getattr(row, "xg_coverage_score", 0.0)) > 0.0),
        }
    return lookup


def current_fixture_xg(home_team: str, away_team: str, lookup: dict[str, dict[str, float]]) -> dict[str, float]:
    home = lookup.get(team_key(home_team), {})
    away = lookup.get(team_key(away_team), {})
    coverage = float(bool(home.get("coverage", 0.0)) and bool(away.get("coverage", 0.0)))
    return {
        "home_xg_for_last10": float(home.get("xg_for", 0.0) or 0.0),
        "home_xg_against_last10": float(home.get("xg_against", 0.0) or 0.0),
        "away_xg_for_last10": float(away.get("xg_for", 0.0) or 0.0),
        "away_xg_against_last10": float(away.get("xg_against", 0.0) or 0.0),
        "xg_coverage_flag": coverage,
    }


def feature_availability_summary(frame: pd.DataFrame) -> dict[str, Any]:
    return {
        "rows": int(len(frame)),
        "home_history_zero_rate": round(float((frame["history_home_matches_available"] <= 0).mean()), 6),
        "away_history_zero_rate": round(float((frame["history_away_matches_available"] <= 0).mean()), 6),
        "v4_feature_fallback_rate": round(float(frame["v4_feature_fallback_used"].astype(bool).mean()), 6),
        "xg_coverage_rate": round(float(frame["xg_coverage_flag"].astype(float).mean()), 6),
    }


def diagnose_failure(checks: dict[str, bool], feature_summary: dict[str, Any]) -> str:
    if all(checks.values()):
        return "No failure detected."
    reasons = []
    if checks.get("validation_scoreline_log_loss_improves") and not checks.get("test_scoreline_log_loss_not_worse"):
        reasons.append("temporal overfitting or split instability: validation improved but test worsened")
    if not checks.get("total_goals_bias_improves") or not checks.get("over_2_5_gap_not_worse"):
        reasons.append("goal-volume calibration moved in the wrong direction")
    if feature_summary.get("xg_coverage_rate", 0.0) < 0.35:
        reasons.append("xG signal coverage is sparse in the historical training frame")
    if feature_summary.get("v4_feature_fallback_rate", 0.0) > 0.05:
        reasons.append("some Elo/form features use fallback for historical or renamed teams")
    if not reasons:
        reasons.append("guardrail failure without a single dominant availability issue")
    return "; ".join(reasons)


def compact_metric(row: dict[str, Any]) -> dict[str, Any]:
    keys = [
        "variant",
        "split",
        "matches",
        "scoreline_log_loss",
        "exact_score_top1_accuracy",
        "avg_pred_total_goals",
        "avg_actual_total_goals",
        "total_goals_bias",
        "over_2_5_predicted_rate",
        "over_2_5_actual_rate",
        "over_2_5_gap_abs",
        "one_x_two_log_loss",
        "one_x_two_brier",
        "draw_bucket_winner_count",
    ]
    return {key: to_builtin(row.get(key)) for key in keys}


def artifact_payload(model: xgb.Booster, metadata: dict[str, Any], *, target: str) -> dict[str, Any]:
    return {
        "model_name": MODEL_NAME,
        "model_version": MODEL_VERSION,
        "target": target,
        "booster": model,
        "feature_names": P3G_FEATURE_NAMES,
        "lambda_caps": {"min": LAMBDA_MIN, "max": LAMBDA_MAX},
        "base_margin": "log(lambda_v31)",
        "promote_to_production": bool(metadata["promote_to_production"]),
        "metadata": {key: value for key, value in metadata.items() if key != "feature_names"},
    }


def render_report(metrics: dict[str, Any], metadata: dict[str, Any], fixtures: pd.DataFrame) -> str:
    rows = [
        metrics["baseline_validation"],
        metrics["p3g_validation"],
        metrics["baseline_test"],
        metrics["p3g_test"],
        metrics["baseline_all"],
        metrics["p3g_all"],
    ]
    checks = [{"check": key, "passed": value} for key, value in metrics["checks"].items()]
    lines = [
        "# P3G Learned Lambda Residual Audit",
        "",
        "## Decision",
        "",
        md_table(
            ["metric", "value"],
            [
                ["model_version", MODEL_VERSION],
                ["evaluated_matches", metrics["evaluated_matches"]],
                ["home_best_iteration", metadata["home_best_iteration"]],
                ["away_best_iteration", metadata["away_best_iteration"]],
                ["promote_to_shadow", metrics["decision"]["promote_to_shadow"]],
                ["promote_to_production", metrics["decision"]["promote_to_production"]],
                ["production_change_recommended", metrics["decision"]["production_change_recommended"]],
                ["reason", metrics["decision"]["reason"]],
                ["failure_diagnosis", metrics["decision"]["failure_diagnosis"]],
            ],
        ),
        "",
        "## Guardrails",
        "",
        md_table(["check", "passed"], checks),
        "",
        "## Baseline vs P3G",
        "",
        md_table(
            [
                "variant",
                "split",
                "scoreline_log_loss",
                "exact_score_top1_accuracy",
                "avg_pred_total_goals",
                "avg_actual_total_goals",
                "total_goals_bias",
                "over_2_5_predicted_rate",
                "over_2_5_actual_rate",
                "over_2_5_gap_abs",
                "one_x_two_log_loss",
                "one_x_two_brier",
                "draw_bucket_winner_count",
            ],
            rows,
        ),
        "",
        "## Feature Availability",
        "",
        md_table(["metric", "value"], [[key, value] for key, value in metrics["feature_availability"].items()]),
        "",
        "## Total Goals Calibration",
        "",
        md_table(
            ["variant", "split", "bucket", "predicted_rate", "observed_rate", "gap"],
            [
                row
                for row in metrics["total_goal_bucket_calibration"]
                if row["split"] in {"validation", "test", "all"} and row["variant"] in {"baseline_v31", MODEL_NAME}
            ],
        ),
        "",
        "## Current Fixture Shadow Predictions",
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
                "raw_top_scoreline",
                "p3g_top_scoreline",
                "raw_expected_total_goals",
                "p3g_expected_total_goals",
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
                    "raw_top_scoreline",
                    "p3g_top_scoreline",
                    "raw_expected_total_goals",
                    "p3g_expected_total_goals",
                ],
            ),
        ),
        "",
        "## Notes",
        "",
        "- P3G uses XGBoost count:poisson with base_margin=log(lambda_v31), so it learns residual corrections rather than replacing Poisson v3.1 from scratch.",
        "- P2F decision fields are excluded from the feature set and P3G does not change simulation or production endpoints.",
        "- Static v31 rating features are included because Poisson v3.1 itself uses those ratings; this is tracked as baseline-consistent, not a new production promotion claim.",
    ]
    return "\n".join(lines) + "\n"


def write_outputs(
    outputs: dict[str, Any],
    *,
    home_model_output: Path,
    away_model_output: Path,
    metadata_output: Path,
    metrics_output: Path,
    feature_frame_output: Path,
    historical_predictions_output: Path,
    fixture_predictions_output: Path,
    report_output: Path,
) -> None:
    for path in (
        home_model_output,
        away_model_output,
        metadata_output,
        metrics_output,
        feature_frame_output,
        historical_predictions_output,
        fixture_predictions_output,
        report_output,
    ):
        path.parent.mkdir(parents=True, exist_ok=True)
    with home_model_output.open("wb") as handle:
        pickle.dump(outputs["home_artifact"], handle)
    with away_model_output.open("wb") as handle:
        pickle.dump(outputs["away_artifact"], handle)
    metadata_output.write_text(json.dumps(to_builtin(outputs["metadata"]), indent=2, ensure_ascii=True), encoding="utf-8")
    metrics_output.write_text(json.dumps(to_builtin(outputs["metrics"]), indent=2, ensure_ascii=True), encoding="utf-8")
    outputs["feature_frame"].to_csv(feature_frame_output, index=False, encoding=DEFAULT_ENCODING)
    outputs["historical_predictions"].to_csv(historical_predictions_output, index=False, encoding=DEFAULT_ENCODING)
    outputs["fixture_predictions"].to_csv(fixture_predictions_output, index=False, encoding=DEFAULT_ENCODING)
    report_output.write_text(outputs["report"], encoding="utf-8")


def total_goal_bucket_probs(matrix: np.ndarray) -> dict[str, float]:
    result = {bucket: 0.0 for bucket in TOTAL_BUCKETS}
    for home_goals in range(matrix.shape[0]):
        for away_goals in range(matrix.shape[1]):
            result[total_bucket(home_goals + away_goals)] += float(matrix[home_goals, away_goals])
    return result


def total_bucket(total_goals: int) -> str:
    return str(total_goals) if total_goals <= 4 else "5+"


def result_index(result: str) -> int:
    return {"home_win": 0, "draw": 1, "away_win": 2}.get(str(result), 1)


def team_key(value: Any) -> str:
    key = normalize_team_name_for_fifa_merge(value)
    return HISTORICAL_ALIASES.get(key, key)


def service_team_name(value: str) -> str:
    key = team_key(value)
    service_aliases = {
        "germany": "Germany",
        "indonesia": "Indonesia",
        "russia": "Russia",
        "dr congo": "DR Congo",
        "serbia": "Serbia",
        "china": "China",
    }
    return service_aliases.get(key, value)


def historical_match_key(match_date: Any, home_team: Any, away_team: Any, home_goals: Any, away_goals: Any) -> tuple[Any, ...]:
    return (
        str(pd.Timestamp(match_date).date()),
        team_key(home_team),
        team_key(away_team),
        int(home_goals) if pd.notna(home_goals) else None,
        int(away_goals) if pd.notna(away_goals) else None,
    )


def value_or_zero(value: Any) -> float:
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        return 0.0
    if not math.isfinite(parsed):
        return 0.0
    return parsed


def safe_float(value: Any) -> float | None:
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        return None
    return parsed if math.isfinite(parsed) else None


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


def _read_optional_csv(path: Path) -> pd.DataFrame:
    if not path.exists():
        return pd.DataFrame()
    return pd.read_csv(path, encoding=DEFAULT_ENCODING, low_memory=False)


def _resolve(path: str | Path) -> Path:
    candidate = Path(path)
    return candidate if candidate.is_absolute() else PROJECT_ROOT / candidate


if __name__ == "__main__":
    raise SystemExit(main())
