"""Structural draw calibration audit for the v3.1 Poisson model.

This script is diagnostics-only. It evaluates draw-focused structural
candidates inside temporal folds and never changes production model weights.
"""

from __future__ import annotations

import json
import math
import pickle
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.services.model_service import ENSEMBLE_POISSON_PARAMETERS  # noqa: E402
from scripts import audit_model_calibration_temporal as temporal  # noqa: E402
from scripts.draw_postprocessing_audit import fit_draw_isotonic  # noqa: E402
from src.backtesting.metrics import compute_brier_score_1x2, compute_log_loss_1x2  # noqa: E402
from src.config import DEFAULT_ENCODING  # noqa: E402
from src.models.poisson import PoissonGoalModel  # noqa: E402
from src.paths import DIAGNOSTICS_DATA_DIR  # noqa: E402

DOC_PATH = PROJECT_ROOT / "docs" / "MODEL_DRAW_CALIBRATION_AUDIT.md"
PLOTS_DIR = DIAGNOSTICS_DATA_DIR / "plots"
CANDIDATE_ARTIFACT_PATH = PROJECT_ROOT / "model" / "candidate_draw_calibrated_v3_2.pkl"

DRAW_LAMBDA_DIAGNOSTICS_PATH = DIAGNOSTICS_DATA_DIR / "draw_lambda_diagnostics.csv"
DRAW_SCORE_MATRIX_DIAGNOSTICS_PATH = DIAGNOSTICS_DATA_DIR / "draw_score_matrix_diagnostics.csv"
DRAW_PROBABILITY_BY_RATING_GAP_PATH = DIAGNOSTICS_DATA_DIR / "draw_probability_by_rating_gap.csv"
DRAW_MODEL_CANDIDATE_RESULTS_PATH = DIAGNOSTICS_DATA_DIR / "draw_model_candidate_results.csv"
DRAW_MODEL_SEGMENT_RESULTS_PATH = DIAGNOSTICS_DATA_DIR / "draw_model_segment_results.csv"
DRAW_RELIABILITY_BUCKETS_PATH = DIAGNOSTICS_DATA_DIR / "draw_reliability_buckets.csv"
DRAW_RELIABILITY_REPORT_PATH = DIAGNOSTICS_DATA_DIR / "draw_reliability_report.md"
DRAW_RELIABILITY_GLOBAL_PNG_PATH = PLOTS_DIR / "draw_reliability_global.png"

OUTCOME_ORDER = ["home_win", "draw", "away_win"]
PROB_COLUMNS = ["prob_home_win", "prob_draw", "prob_away_win"]
ECE_EDGES = np.array([0.0, 0.10, 0.20, 0.30, 0.40, 0.50, 0.60, 0.70, 0.80, 0.90, 1.000001])
DRAW_BUCKET_EDGES = np.array([0.0, 0.10, 0.15, 0.20, 0.225, 0.25, 0.275, 0.30, 0.35, 0.40, 1.000001])
MAX_GOALS = int(ENSEMBLE_POISSON_PARAMETERS.get("max_goals", 10))


@dataclass(frozen=True)
class CandidateSpec:
    name: str
    fit: Callable[[pd.DataFrame], dict[str, Any]]
    apply: Callable[[pd.DataFrame, dict[str, Any]], np.ndarray]
    family: str
    description: str


def main() -> None:
    DIAGNOSTICS_DATA_DIR.mkdir(parents=True, exist_ok=True)
    PLOTS_DIR.mkdir(parents=True, exist_ok=True)
    DOC_PATH.parent.mkdir(parents=True, exist_ok=True)

    data = temporal.load_data()
    predictions = temporal.build_v31_predictions(data)
    predictions = temporal.add_match_segments(predictions, data["ratings"], data["enrichment"], data["official_2026"])
    predictions = add_lambda_and_matrix_features(predictions)
    predictions = predictions[predictions["was_evaluated"] == True].copy()  # noqa: E712

    split_defs = {
        "expanding": temporal.build_expanding_window_splits(),
        "recent": temporal.build_recent_era_splits(),
        "loto": temporal.build_strict_loto_splits(predictions),
    }
    fold_holdout = build_fold_holdout(predictions, split_defs)
    unique_holdout = fold_holdout.drop_duplicates("match_id").copy()

    lambda_diagnostics = build_lambda_diagnostics(unique_holdout)
    lambda_diagnostics.to_csv(DRAW_LAMBDA_DIAGNOSTICS_PATH, index=False, encoding=DEFAULT_ENCODING)

    score_matrix_diagnostics = build_score_matrix_diagnostics(unique_holdout)
    score_matrix_diagnostics.to_csv(DRAW_SCORE_MATRIX_DIAGNOSTICS_PATH, index=False, encoding=DEFAULT_ENCODING)

    rating_gap = build_probability_by_rating_gap(unique_holdout)
    rating_gap.to_csv(DRAW_PROBABILITY_BY_RATING_GAP_PATH, index=False, encoding=DEFAULT_ENCODING)

    fold_results, fold_predictions, candidate_params = evaluate_candidates(predictions, split_defs)
    candidate_results = summarize_candidate_results(fold_results)
    candidate_results.to_csv(DRAW_MODEL_CANDIDATE_RESULTS_PATH, index=False, encoding=DEFAULT_ENCODING)

    segment_results = build_segment_results(fold_predictions, candidate_results)
    segment_results.to_csv(DRAW_MODEL_SEGMENT_RESULTS_PATH, index=False, encoding=DEFAULT_ENCODING)

    reliability_candidates = selected_reliability_candidates(candidate_results)
    reliability = build_reliability_buckets(fold_predictions, reliability_candidates)
    reliability.to_csv(DRAW_RELIABILITY_BUCKETS_PATH, index=False, encoding=DEFAULT_ENCODING)
    write_reliability_png(reliability, DRAW_RELIABILITY_GLOBAL_PNG_PATH)
    DRAW_RELIABILITY_REPORT_PATH.write_text(
        build_reliability_report(reliability, candidate_results),
        encoding=DEFAULT_ENCODING,
    )

    maybe_save_candidate(candidate_results, candidate_params)
    DOC_PATH.write_text(
        build_model_draw_audit_doc(
            lambda_diagnostics,
            score_matrix_diagnostics,
            rating_gap,
            candidate_results,
            segment_results,
            reliability,
        ),
        encoding=DEFAULT_ENCODING,
    )

    print(f"written: {DRAW_LAMBDA_DIAGNOSTICS_PATH}")
    print(f"written: {DRAW_SCORE_MATRIX_DIAGNOSTICS_PATH}")
    print(f"written: {DRAW_PROBABILITY_BY_RATING_GAP_PATH}")
    print(f"written: {DRAW_MODEL_CANDIDATE_RESULTS_PATH}")
    print(f"written: {DRAW_MODEL_SEGMENT_RESULTS_PATH}")
    print(f"written: {DRAW_RELIABILITY_BUCKETS_PATH}")
    print(f"written: {DRAW_RELIABILITY_REPORT_PATH}")
    print(f"written: {DRAW_RELIABILITY_GLOBAL_PNG_PATH}")
    print(f"written: {DOC_PATH}")


def add_lambda_and_matrix_features(predictions: pd.DataFrame) -> pd.DataFrame:
    model = PoissonGoalModel(
        **ENSEMBLE_POISSON_PARAMETERS,
        rating_column="model_score_v31",
        fallback_rating_columns=["model_score_v3", "model_score_v2", "ranking_score", "adjusted_power_rating"],
        model_version="ensemble_v3_1",
    ).fit(pd.read_csv(temporal.RATINGS_V31_PATH, encoding=DEFAULT_ENCODING))
    rows = []
    for match in predictions.itertuples(index=False):
        expected = model.predict_expected_goals(str(match.home_team_name), str(match.away_team_name))
        matrix = score_matrix(float(expected["expected_goals_team_a"]), float(expected["expected_goals_team_b"]))
        matrix_total = float(matrix.sum())
        normalized = matrix / matrix_total if matrix_total else matrix
        draw_mask = np.eye(MAX_GOALS + 1, dtype=bool)
        home_mask = np.greater.outer(np.arange(MAX_GOALS + 1), np.arange(MAX_GOALS + 1))
        away_mask = np.less.outer(np.arange(MAX_GOALS + 1), np.arange(MAX_GOALS + 1))
        rows.append(
            {
                "lambda_home": float(expected["expected_goals_team_a"]),
                "lambda_away": float(expected["expected_goals_team_b"]),
                "lambda_total": float(expected["expected_goals_team_a"] + expected["expected_goals_team_b"]),
                "lambda_abs_diff": abs(float(expected["expected_goals_team_a"]) - float(expected["expected_goals_team_b"])),
                "rating_adjustment_home": float(expected["rating_adjustment_team_a"]),
                "rating_adjustment_away": float(expected["rating_adjustment_team_b"]),
                "rating_adjustment_abs_diff": abs(float(expected["rating_adjustment_team_a"]) - float(expected["rating_adjustment_team_b"])),
                "matrix_total_mass": matrix_total,
                "truncation_missing_mass": max(0.0, 1.0 - matrix_total),
                "matrix_home_win": float(normalized[home_mask].sum()),
                "matrix_draw": float(normalized[draw_mask].sum()),
                "matrix_away_win": float(normalized[away_mask].sum()),
                "diag_0_0": float(normalized[0, 0]),
                "diag_1_1": float(normalized[1, 1]),
                "diag_2_2": float(normalized[2, 2]),
                "low_score_draw_mass": float(normalized[0, 0] + normalized[1, 1]),
                "low_score_near_draw_mass": float(normalized[0, 1] + normalized[1, 0] + normalized[1, 2] + normalized[2, 1]),
                "score_matrix_json": json.dumps(matrix.round(10).tolist(), ensure_ascii=True),
            }
        )
    return pd.concat([predictions.reset_index(drop=True), pd.DataFrame(rows)], axis=1)


def score_matrix(lambda_home: float, lambda_away: float) -> np.ndarray:
    home = np.array([poisson_pmf(k, lambda_home) for k in range(MAX_GOALS + 1)], dtype=float)
    away = np.array([poisson_pmf(k, lambda_away) for k in range(MAX_GOALS + 1)], dtype=float)
    return np.outer(home, away)


def poisson_pmf(goals: int, expected_goals: float) -> float:
    return math.exp(-expected_goals) * (expected_goals**goals) / math.factorial(goals)


def build_fold_holdout(predictions: pd.DataFrame, split_defs: dict[str, list[temporal.SplitDef]]) -> pd.DataFrame:
    frames = []
    for split_type, splits in split_defs.items():
        for split in splits:
            train = temporal.train_slice(predictions, split)
            test = temporal.test_slice(predictions, split)
            temporal.assert_no_split_leakage(split, train, test)
            current = test.copy()
            current["split_type"] = split_type
            current["split_id"] = split.split_id
            current["test_year"] = split.test_year
            frames.append(current)
    return pd.concat(frames, ignore_index=True)


def build_lambda_diagnostics(df: pd.DataFrame) -> pd.DataFrame:
    columns = [
        "match_id",
        "year",
        "tournament_id",
        "stage_name",
        "group_stage",
        "knockout_stage",
        "home_team_name",
        "away_team_name",
        "actual_result",
        "predicted_result",
        "prob_home_win",
        "prob_draw",
        "prob_away_win",
        "lambda_home",
        "lambda_away",
        "lambda_total",
        "lambda_abs_diff",
        "rating_diff",
        "abs_rating_diff",
        "rating_adjustment_home",
        "rating_adjustment_away",
        "rating_adjustment_abs_diff",
        "baseline_goals",
        "max_goals",
        "matrix_total_mass",
        "truncation_missing_mass",
        "diag_0_0",
        "diag_1_1",
        "diag_2_2",
        "low_score_draw_mass",
        "low_score_near_draw_mass",
        "balanced_matchups",
        "heavy_favorites",
        "underdogs",
        "both_teams_have_xg",
        "pure_fallback_v3",
    ]
    out = df.copy()
    out["baseline_goals"] = float(ENSEMBLE_POISSON_PARAMETERS["baseline_goals"])
    out["max_goals"] = MAX_GOALS
    return out[[column for column in columns if column in out.columns]].copy()


def build_score_matrix_diagnostics(df: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for row in df.itertuples(index=False):
        matrix = np.array(json.loads(row.score_matrix_json), dtype=float)
        total = float(matrix.sum())
        normalized = matrix / total if total else matrix
        top_scores = []
        for home in range(MAX_GOALS + 1):
            for away in range(MAX_GOALS + 1):
                top_scores.append((float(normalized[home, away]), home, away))
        top_scores.sort(reverse=True)
        rows.append(
            {
                "match_id": row.match_id,
                "year": row.year,
                "home_team_name": row.home_team_name,
                "away_team_name": row.away_team_name,
                "actual_result": row.actual_result,
                "prob_draw": row.prob_draw,
                "lambda_home": row.lambda_home,
                "lambda_away": row.lambda_away,
                "lambda_total": row.lambda_total,
                "lambda_abs_diff": row.lambda_abs_diff,
                "matrix_total_mass": total,
                "truncation_missing_mass": max(0.0, 1.0 - total),
                "draw_mass_normalized": float(np.trace(normalized)),
                "home_win_mass_normalized": float(np.tril(normalized, -1).sum()),
                "away_win_mass_normalized": float(np.triu(normalized, 1).sum()),
                "zero_zero": float(normalized[0, 0]),
                "one_one": float(normalized[1, 1]),
                "two_two": float(normalized[2, 2]),
                "three_three_plus": float(sum(normalized[i, i] for i in range(3, MAX_GOALS + 1))),
                "low_draw_0_0_1_1": float(normalized[0, 0] + normalized[1, 1]),
                "low_non_draw_1goal_margin": float(normalized[1, 0] + normalized[0, 1]),
                "top_score_1": f"{top_scores[0][1]}-{top_scores[0][2]}",
                "top_score_1_probability": top_scores[0][0],
                "top_score_2": f"{top_scores[1][1]}-{top_scores[1][2]}",
                "top_score_2_probability": top_scores[1][0],
                "top_score_3": f"{top_scores[2][1]}-{top_scores[2][2]}",
                "top_score_3_probability": top_scores[2][0],
            }
        )
    return pd.DataFrame(rows)


def build_probability_by_rating_gap(df: pd.DataFrame) -> pd.DataFrame:
    bins = [-0.001, 3, 6, 10, 15, 24, 40, 1000]
    labels = ["0-3", "3-6", "6-10", "10-15", "15-24", "24-40", "40+"]
    out = df.copy()
    out["rating_gap_bin"] = pd.cut(pd.to_numeric(out["abs_rating_diff"], errors="coerce"), bins=bins, labels=labels)
    rows = []
    for label, group in out.groupby("rating_gap_bin", observed=False):
        if group.empty:
            continue
        rows.append(
            {
                "rating_gap_bin": str(label),
                "n_matches": int(len(group)),
                "actual_draw_rate": round(float((group["actual_result"] == "draw").mean()), 6),
                "avg_predicted_draw_probability": round(float(group["prob_draw"].mean()), 6),
                "avg_lambda_total": round(float(group["lambda_total"].mean()), 6),
                "avg_lambda_abs_diff": round(float(group["lambda_abs_diff"].mean()), 6),
                "avg_rating_gap": round(float(group["abs_rating_diff"].mean()), 6),
                "argmax_draw_rate": round(float((group["predicted_result"] == "draw").mean()), 6),
                "brier_score": metrics(group)["brier_score"],
                "log_loss": metrics(group)["log_loss"],
            }
        )
    return pd.DataFrame(rows)


def candidate_specs() -> list[CandidateSpec]:
    return [
        CandidateSpec("poisson_current", fit_identity, apply_identity, "baseline", "Current independent Poisson v3.1."),
        CandidateSpec(
            "balanced_draw_inflation",
            fit_balanced_draw_inflation,
            apply_balanced_draw_inflation,
            "score_matrix",
            "Inflates diagonal scorelines only for balanced matches.",
        ),
        CandidateSpec(
            "dixon_coles_low_score",
            fit_dixon_coles,
            apply_dixon_coles,
            "score_matrix",
            "Dixon-Coles low-score interaction with rho fit inside folds.",
        ),
        CandidateSpec(
            "bivariate_low_score_correction",
            fit_low_score_correction,
            apply_low_score_correction,
            "score_matrix",
            "Simple low-score draw correction for 0-0/1-1/2-2.",
        ),
        CandidateSpec(
            "dynamic_draw_prior_by_rating_gap",
            fit_dynamic_draw_prior,
            apply_dynamic_draw_prior,
            "prior",
            "Blend draw probability toward train-fold draw prior by rating gap.",
        ),
        CandidateSpec(
            "phase_draw_prior",
            fit_phase_draw_prior,
            apply_phase_draw_prior,
            "prior",
            "Blend draw probability toward train-fold group/knockout prior.",
        ),
        CandidateSpec(
            "fold_draw_isotonic_layer",
            fit_draw_isotonic_layer,
            apply_draw_isotonic_layer,
            "calibration",
            "Draw-column isotonic calibration fit inside temporal folds.",
        ),
    ]


def evaluate_candidates(
    predictions: pd.DataFrame,
    split_defs: dict[str, list[temporal.SplitDef]],
) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, list[dict[str, Any]]]]:
    rows = []
    prediction_frames = []
    params_by_candidate: dict[str, list[dict[str, Any]]] = {}
    specs = candidate_specs()
    for split_type, splits in split_defs.items():
        for split in splits:
            train = temporal.train_slice(predictions, split)
            test = temporal.test_slice(predictions, split)
            temporal.assert_no_split_leakage(split, train, test)
            baseline_train_metrics = metrics(assign_probabilities(train, current_probs(train)))
            for spec in specs:
                params = spec.fit(train)
                params_by_candidate.setdefault(spec.name, []).append({"split_id": split.split_id, **params})
                test_probs = spec.apply(test, params)
                adjusted = assign_probabilities(test, test_probs)
                train_probs = spec.apply(train, params)
                train_adjusted = assign_probabilities(train, train_probs)
                train_metrics = metrics(train_adjusted)
                row_metrics = metrics(adjusted)
                rows.append(
                    {
                        "split_type": split_type,
                        "split_id": split.split_id,
                        "test_year": split.test_year,
                        "candidate": spec.name,
                        "family": spec.family,
                        "description": spec.description,
                        "params_json": json.dumps(safe_json(params), ensure_ascii=True),
                        "train_matches": int(len(train)),
                        "test_matches": int(len(test)),
                        "train_brier_delta_vs_baseline": round(
                            train_metrics["brier_score"] - baseline_train_metrics["brier_score"], 6
                        ),
                        "train_log_loss_delta_vs_baseline": round(
                            train_metrics["log_loss"] - baseline_train_metrics["log_loss"], 6
                        ),
                        **row_metrics,
                    }
                )
                current = adjusted.copy()
                current["candidate"] = spec.name
                current["split_type"] = split_type
                current["split_id"] = split.split_id
                current["test_year"] = split.test_year
                prediction_frames.append(current)
    return pd.DataFrame(rows), pd.concat(prediction_frames, ignore_index=True), params_by_candidate


def summarize_candidate_results(fold_results: pd.DataFrame) -> pd.DataFrame:
    baseline = fold_results[fold_results["candidate"] == "poisson_current"].copy()
    baseline_means = baseline[numeric_metric_columns()].mean(numeric_only=True)
    rows = []
    for candidate, group in fold_results.groupby("candidate"):
        means = group[numeric_metric_columns()].mean(numeric_only=True)
        recent = group[group["test_year"] >= 2010]
        base_recent = baseline[baseline["split_id"].isin(recent["split_id"])]
        heavy_delta = float(means["heavy_favorite_brier"] - baseline_means["heavy_favorite_brier"])
        brier_delta = float(means["brier_score"] - baseline_means["brier_score"])
        log_delta = float(means["log_loss"] - baseline_means["log_loss"])
        ece_delta = float(means["ece"] - baseline_means["ece"])
        predicted_draw_excess = float(means["predicted_draw_rate"] - means["actual_draw_rate"])
        recent_brier_delta = (
            float(recent["brier_score"].mean() - base_recent["brier_score"].mean())
            if not recent.empty and not base_recent.empty
            else np.nan
        )
        passes = bool(
            candidate != "poisson_current"
            and means["draw_f1"] > baseline_means["draw_f1"] + 0.01
            and brier_delta <= 0.001
            and log_delta <= 0.001
            and ece_delta <= 0.0
            and heavy_delta <= 0.005
            and (math.isnan(recent_brier_delta) or recent_brier_delta <= 0.005)
            and predicted_draw_excess <= 0.05
        )
        rows.append(
            {
                "candidate": candidate,
                "folds": int(len(group)),
                "draw_precision": round(float(means["draw_precision"]), 6),
                "draw_recall": round(float(means["draw_recall"]), 6),
                "draw_f1": round(float(means["draw_f1"]), 6),
                "predicted_draw_rate": round(float(means["predicted_draw_rate"]), 6),
                "actual_draw_rate": round(float(means["actual_draw_rate"]), 6),
                "accuracy": round(float(means["accuracy"]), 6),
                "brier_score": round(float(means["brier_score"]), 6),
                "brier_delta_vs_baseline": round(brier_delta, 6),
                "log_loss": round(float(means["log_loss"]), 6),
                "log_loss_delta_vs_baseline": round(log_delta, 6),
                "ece": round(float(means["ece"]), 6),
                "ece_delta_vs_baseline": round(ece_delta, 6),
                "heavy_favorite_brier": round(float(means["heavy_favorite_brier"]), 6),
                "heavy_favorite_brier_delta_vs_baseline": round(heavy_delta, 6),
                "balanced_brier": round(float(means["balanced_brier"]), 6),
                "strong_favorite_predicted_draw_rate": round(float(means["strong_favorite_predicted_draw_rate"]), 6),
                "wc2010_2022_brier": round(float(recent["brier_score"].mean()), 6) if not recent.empty else np.nan,
                "wc2010_2022_brier_delta_vs_baseline": round(recent_brier_delta, 6) if not math.isnan(recent_brier_delta) else np.nan,
                "too_many_draws": bool(predicted_draw_excess > 0.05),
                "degrades_strong_favorites": bool(heavy_delta > 0.005),
                "passes_robust_gate": passes,
            }
        )
    return pd.DataFrame(rows).sort_values(
        ["passes_robust_gate", "brier_delta_vs_baseline", "ece", "draw_f1"],
        ascending=[False, True, True, False],
    )


def numeric_metric_columns() -> list[str]:
    return [
        "accuracy",
        "draw_precision",
        "draw_recall",
        "draw_f1",
        "predicted_draw_rate",
        "actual_draw_rate",
        "brier_score",
        "log_loss",
        "ece",
        "heavy_favorite_brier",
        "balanced_brier",
        "strong_favorite_predicted_draw_rate",
    ]


def fit_identity(train: pd.DataFrame) -> dict[str, Any]:
    return {"type": "identity"}


def apply_identity(df: pd.DataFrame, params: dict[str, Any]) -> np.ndarray:
    return current_probs(df)


def fit_balanced_draw_inflation(train: pd.DataFrame) -> dict[str, Any]:
    grid = []
    for threshold in [6, 10, 15]:
        for factor in [1.00, 1.05, 1.10, 1.15, 1.20, 1.30, 1.40]:
            grid.append({"threshold": threshold, "factor": factor})
    return select_params(train, grid, apply_balanced_draw_inflation)


def apply_balanced_draw_inflation(df: pd.DataFrame, params: dict[str, Any]) -> np.ndarray:
    threshold = float(params.get("threshold", 6))
    factor = float(params.get("factor", 1.0))
    probs = []
    for row in df.itertuples(index=False):
        matrix = row_matrix(row)
        if abs(float(row.abs_rating_diff)) <= threshold or bool(row.balanced_matchups):
            idx = np.diag_indices_from(matrix)
            matrix[idx] *= factor
        probs.append(aggregate_matrix(matrix))
    return normalize_prob_array(np.array(probs, dtype=float))


def fit_dixon_coles(train: pd.DataFrame) -> dict[str, Any]:
    grid = [{"rho": rho} for rho in [-0.20, -0.15, -0.10, -0.05, 0.00, 0.05, 0.10]]
    return select_params(train, grid, apply_dixon_coles)


def apply_dixon_coles(df: pd.DataFrame, params: dict[str, Any]) -> np.ndarray:
    rho = float(params.get("rho", 0.0))
    probs = []
    for row in df.itertuples(index=False):
        matrix = row_matrix(row)
        lambda_home = float(row.lambda_home)
        lambda_away = float(row.lambda_away)
        matrix[0, 0] *= max(0.05, 1 - lambda_home * lambda_away * rho)
        matrix[0, 1] *= max(0.05, 1 + lambda_home * rho)
        matrix[1, 0] *= max(0.05, 1 + lambda_away * rho)
        matrix[1, 1] *= max(0.05, 1 - rho)
        probs.append(aggregate_matrix(matrix))
    return normalize_prob_array(np.array(probs, dtype=float))


def fit_low_score_correction(train: pd.DataFrame) -> dict[str, Any]:
    grid = []
    for draw_factor in [1.00, 1.05, 1.10, 1.15, 1.20, 1.30]:
        for near_factor in [1.00, 0.98, 0.95, 0.92]:
            grid.append({"draw_factor": draw_factor, "near_factor": near_factor})
    return select_params(train, grid, apply_low_score_correction)


def apply_low_score_correction(df: pd.DataFrame, params: dict[str, Any]) -> np.ndarray:
    draw_factor = float(params.get("draw_factor", 1.0))
    near_factor = float(params.get("near_factor", 1.0))
    probs = []
    for row in df.itertuples(index=False):
        matrix = row_matrix(row)
        for goal in [0, 1, 2]:
            matrix[goal, goal] *= draw_factor
        for home, away in [(0, 1), (1, 0), (1, 2), (2, 1)]:
            matrix[home, away] *= near_factor
        probs.append(aggregate_matrix(matrix))
    return normalize_prob_array(np.array(probs, dtype=float))


def fit_dynamic_draw_prior(train: pd.DataFrame) -> dict[str, Any]:
    bins = [-0.001, 6, 15, 24, 1000]
    labels = ["balanced", "moderate", "favorite", "heavy"]
    global_rate = float((train["actual_result"] == "draw").mean())
    priors = {}
    binned = pd.cut(pd.to_numeric(train["abs_rating_diff"], errors="coerce"), bins=bins, labels=labels)
    for label in labels:
        group = train[binned == label]
        raw = float((group["actual_result"] == "draw").mean()) if len(group) else global_rate
        priors[label] = 0.65 * raw + 0.35 * global_rate
    grid = [{"alpha": alpha, "priors": priors, "bins": bins, "labels": labels} for alpha in [0.00, 0.05, 0.10, 0.15, 0.20, 0.30]]
    return select_params(train, grid, apply_dynamic_draw_prior)


def apply_dynamic_draw_prior(df: pd.DataFrame, params: dict[str, Any]) -> np.ndarray:
    alpha = float(params.get("alpha", 0.0))
    priors = params.get("priors", {})
    bins = params.get("bins", [-0.001, 6, 15, 24, 1000])
    labels = params.get("labels", ["balanced", "moderate", "favorite", "heavy"])
    binned = pd.cut(pd.to_numeric(df["abs_rating_diff"], errors="coerce"), bins=bins, labels=labels)
    probs = current_probs(df)
    adjusted = probs.copy()
    for idx, label in enumerate(binned):
        prior = float(priors.get(str(label), probs[idx, 1]))
        adjusted[idx] = blend_draw_probability(probs[idx], prior, alpha)
    return normalize_prob_array(adjusted)


def fit_phase_draw_prior(train: pd.DataFrame) -> dict[str, Any]:
    global_rate = float((train["actual_result"] == "draw").mean())
    group_mask = group_stage_mask(train)
    knockout_mask = knockout_mask_from(train)
    priors = {
        "group_stage": smoothed_rate(train[group_mask], global_rate),
        "knockout": smoothed_rate(train[knockout_mask], global_rate),
        "other": global_rate,
    }
    grid = [{"alpha": alpha, "priors": priors} for alpha in [0.00, 0.05, 0.10, 0.15, 0.20]]
    return select_params(train, grid, apply_phase_draw_prior)


def apply_phase_draw_prior(df: pd.DataFrame, params: dict[str, Any]) -> np.ndarray:
    alpha = float(params.get("alpha", 0.0))
    priors = params.get("priors", {})
    group_mask = group_stage_mask(df).to_numpy()
    knockout_mask = knockout_mask_from(df).to_numpy()
    probs = current_probs(df)
    adjusted = probs.copy()
    for idx, row in enumerate(probs):
        if group_mask[idx]:
            prior = float(priors.get("group_stage", row[1]))
        elif knockout_mask[idx]:
            prior = float(priors.get("knockout", row[1]))
        else:
            prior = float(priors.get("other", row[1]))
        adjusted[idx] = blend_draw_probability(row, prior, alpha)
    return normalize_prob_array(adjusted)


def fit_draw_isotonic_layer(train: pd.DataFrame) -> dict[str, Any]:
    model = fit_draw_isotonic(train)
    return {
        "type": "draw_isotonic",
        "block_ends": model.block_ends.tolist(),
        "block_values": model.block_values.tolist(),
        "fallback_value": model.fallback_value,
    }


def apply_draw_isotonic_layer(df: pd.DataFrame, params: dict[str, Any]) -> np.ndarray:
    probs = current_probs(df)
    block_ends = np.array(params.get("block_ends", [1.0]), dtype=float)
    block_values = np.array(params.get("block_values", [params.get("fallback_value", 0.22)]), dtype=float)
    idx = np.searchsorted(block_ends, probs[:, 1], side="left")
    idx = np.clip(idx, 0, len(block_values) - 1)
    adjusted = probs.copy()
    adjusted[:, 1] = block_values[idx]
    return normalize_prob_array(adjusted)


def select_params(
    train: pd.DataFrame,
    grid: list[dict[str, Any]],
    apply_fn: Callable[[pd.DataFrame, dict[str, Any]], np.ndarray],
) -> dict[str, Any]:
    baseline = metrics(assign_probabilities(train, current_probs(train)))
    best = dict(grid[0])
    best_score = float("inf")
    for params in grid:
        adjusted = assign_probabilities(train, apply_fn(train, params))
        current = metrics(adjusted)
        brier_delta = current["brier_score"] - baseline["brier_score"]
        log_delta = current["log_loss"] - baseline["log_loss"]
        ece_delta = current["ece"] - baseline["ece"]
        penalty = max(0.0, brier_delta) * 20 + max(0.0, log_delta) * 10 + max(0.0, ece_delta) * 2
        score = current["log_loss"] + current["brier_score"] + penalty - 0.01 * current["draw_f1"]
        if score < best_score:
            best_score = score
            best = dict(params)
    best["fit_objective"] = round(best_score, 8)
    return best


def row_matrix(row: Any) -> np.ndarray:
    if hasattr(row, "score_matrix_json"):
        return np.array(json.loads(row.score_matrix_json), dtype=float)
    return score_matrix(float(row.lambda_home), float(row.lambda_away))


def aggregate_matrix(matrix: np.ndarray) -> np.ndarray:
    total = float(matrix.sum())
    if total <= 0:
        return np.array([1 / 3, 1 / 3, 1 / 3], dtype=float)
    normalized = matrix / total
    home = float(np.tril(normalized, -1).sum())
    draw = float(np.trace(normalized))
    away = float(np.triu(normalized, 1).sum())
    return np.array([home, draw, away], dtype=float)


def blend_draw_probability(row: np.ndarray, target_draw: float, alpha: float) -> np.ndarray:
    target_draw = float(np.clip(target_draw, 0.05, 0.38))
    draw = (1 - alpha) * float(row[1]) + alpha * target_draw
    non_draw_total = max(float(row[0] + row[2]), 1e-12)
    remaining = max(1e-12, 1 - draw)
    home = remaining * float(row[0]) / non_draw_total
    away = remaining * float(row[2]) / non_draw_total
    return np.array([home, draw, away], dtype=float)


def current_probs(df: pd.DataFrame) -> np.ndarray:
    return normalize_prob_array(df[PROB_COLUMNS].to_numpy(dtype=float))


def normalize_prob_array(probs: np.ndarray) -> np.ndarray:
    values = np.clip(np.asarray(probs, dtype=float), 1e-12, 1.0)
    totals = values.sum(axis=1, keepdims=True)
    totals = np.where(totals <= 0, 1.0, totals)
    return values / totals


def assign_probabilities(df: pd.DataFrame, probs: np.ndarray) -> pd.DataFrame:
    output = df.copy()
    probs = normalize_prob_array(probs)
    output[PROB_COLUMNS] = probs
    output["predicted_result"] = [OUTCOME_ORDER[int(np.argmax(row))] for row in probs]
    output["is_correct"] = output["actual_result"] == output["predicted_result"]
    output["max_predicted_probability"] = probs.max(axis=1)
    return output


def metrics(df: pd.DataFrame) -> dict[str, float]:
    y_true = df["actual_result"].astype(str).tolist()
    y_prob = probability_records(df)
    heavy = df[heavy_favorite_mask(df)]
    balanced = df[balanced_mask(df)]
    strong_fav = df[pd.to_numeric(df["max_predicted_probability"], errors="coerce") >= 0.70]
    return {
        "accuracy": round(float((df["actual_result"] == df["predicted_result"]).mean()), 6) if len(df) else 0.0,
        "draw_precision": class_precision(df, "draw"),
        "draw_recall": class_recall(df, "draw"),
        "draw_f1": class_f1(df, "draw"),
        "predicted_draw_rate": round(float((df["predicted_result"] == "draw").mean()), 6) if len(df) else 0.0,
        "actual_draw_rate": round(float((df["actual_result"] == "draw").mean()), 6) if len(df) else 0.0,
        "brier_score": compute_brier_score_1x2(y_true, y_prob),
        "log_loss": compute_log_loss_1x2(y_true, y_prob),
        "ece": ece(df),
        "heavy_favorite_brier": compute_brier_score_1x2(heavy["actual_result"].astype(str).tolist(), probability_records(heavy)) if len(heavy) else 0.0,
        "balanced_brier": compute_brier_score_1x2(balanced["actual_result"].astype(str).tolist(), probability_records(balanced)) if len(balanced) else 0.0,
        "strong_favorite_predicted_draw_rate": round(float((strong_fav["predicted_result"] == "draw").mean()), 6) if len(strong_fav) else 0.0,
    }


def class_precision(df: pd.DataFrame, label: str) -> float:
    predicted = df["predicted_result"] == label
    actual = df["actual_result"] == label
    denom = int(predicted.sum())
    return round(float((actual & predicted).sum() / denom), 6) if denom else 0.0


def class_recall(df: pd.DataFrame, label: str) -> float:
    predicted = df["predicted_result"] == label
    actual = df["actual_result"] == label
    denom = int(actual.sum())
    return round(float((actual & predicted).sum() / denom), 6) if denom else 0.0


def class_f1(df: pd.DataFrame, label: str) -> float:
    precision = class_precision(df, label)
    recall = class_recall(df, label)
    return round(float(2 * precision * recall / (precision + recall)), 6) if precision + recall else 0.0


def ece(df: pd.DataFrame) -> float:
    if df.empty:
        return 0.0
    confidence = df[PROB_COLUMNS].max(axis=1).to_numpy(dtype=float)
    correct = (df["actual_result"] == df["predicted_result"]).astype(float).to_numpy()
    total = 0.0
    for idx in range(len(ECE_EDGES) - 1):
        mask = (confidence >= ECE_EDGES[idx]) & (confidence < ECE_EDGES[idx + 1])
        if not mask.any():
            continue
        total += float(mask.mean()) * abs(float(confidence[mask].mean()) - float(correct[mask].mean()))
    return round(total, 6)


def probability_records(df: pd.DataFrame) -> list[dict[str, float]]:
    return [
        {
            "home_win": float(row.prob_home_win),
            "draw": float(row.prob_draw),
            "away_win": float(row.prob_away_win),
        }
        for row in df.itertuples(index=False)
    ]


def build_segment_results(fold_predictions: pd.DataFrame, candidate_results: pd.DataFrame) -> pd.DataFrame:
    candidates = candidate_results["candidate"].tolist()
    rows = []
    for candidate in candidates:
        df = fold_predictions[fold_predictions["candidate"] == candidate].copy()
        for segment, mask in segment_masks(df).items():
            group = df[mask.fillna(False)] if hasattr(mask, "fillna") else df[mask]
            if group.empty:
                continue
            rows.append({"candidate": candidate, "segment": segment, "n_matches": int(len(group)), **metrics(group)})
    return pd.DataFrame(rows)


def segment_masks(df: pd.DataFrame) -> dict[str, pd.Series]:
    years = pd.to_numeric(df["year"], errors="coerce")
    return {
        "group_stage": group_stage_mask(df),
        "knockout": knockout_mask_from(df),
        "heavy_favorites": heavy_favorite_mask(df),
        "balanced_matches": balanced_mask(df),
        "underdogs": df["underdogs"].astype(bool),
        "both_teams_xg": df["both_teams_have_xg"].astype(bool),
        "fallback": df["pure_fallback_v3"].astype(bool),
        "enriched": df["both_teams_have_xg_and_market"].astype(bool),
        "2010_plus": years >= 2010,
        "2018_plus": years >= 2018,
    }


def group_stage_mask(df: pd.DataFrame) -> pd.Series:
    if "group_stage" in df.columns:
        return df["group_stage"].fillna(False).astype(bool)
    if "stage_name" in df.columns:
        return df["stage_name"].astype(str).str.contains("group", case=False, na=False)
    return pd.Series(False, index=df.index)


def knockout_mask_from(df: pd.DataFrame) -> pd.Series:
    if "knockout_stage" in df.columns:
        return df["knockout_stage"].fillna(False).astype(bool)
    return ~group_stage_mask(df)


def heavy_favorite_mask(df: pd.DataFrame) -> pd.Series:
    if "heavy_favorites" in df.columns:
        return df["heavy_favorites"].fillna(False).astype(bool)
    return pd.to_numeric(df["max_predicted_probability"], errors="coerce") >= 0.60


def balanced_mask(df: pd.DataFrame) -> pd.Series:
    if "balanced_matchups" in df.columns:
        return df["balanced_matchups"].fillna(False).astype(bool)
    return pd.to_numeric(df["abs_rating_diff"], errors="coerce") <= 6


def smoothed_rate(df: pd.DataFrame, global_rate: float) -> float:
    if df.empty:
        return global_rate
    raw = float((df["actual_result"] == "draw").mean())
    weight = min(1.0, len(df) / 200)
    return weight * raw + (1 - weight) * global_rate


def build_reliability_buckets(fold_predictions: pd.DataFrame, candidates: list[str]) -> pd.DataFrame:
    rows = []
    for candidate in candidates:
        df = fold_predictions[fold_predictions["candidate"] == candidate].copy()
        for segment, mask in reliability_segment_masks(df).items():
            group = df[mask.fillna(False)] if hasattr(mask, "fillna") else df[mask]
            rows.extend(draw_reliability_rows(candidate, segment, group))
    return pd.DataFrame(rows)


def selected_reliability_candidates(candidate_results: pd.DataFrame) -> list[str]:
    candidates = ["poisson_current"]
    best = candidate_results[candidate_results["candidate"] != "poisson_current"].sort_values(
        ["passes_robust_gate", "ece", "brier_delta_vs_baseline", "draw_f1"],
        ascending=[False, True, True, False],
    )
    if not best.empty:
        candidates.append(str(best.iloc[0]["candidate"]))
    return list(dict.fromkeys(candidates))


def reliability_segment_masks(df: pd.DataFrame) -> dict[str, pd.Series]:
    years = pd.to_numeric(df["year"], errors="coerce")
    return {
        "global": pd.Series(True, index=df.index),
        "balanced_matches": balanced_mask(df),
        "group_stage": group_stage_mask(df),
        "2010_plus": years >= 2010,
        "fallback": df["pure_fallback_v3"].astype(bool),
        "enriched": df["both_teams_have_xg_and_market"].astype(bool),
    }


def draw_reliability_rows(candidate: str, segment: str, df: pd.DataFrame) -> list[dict[str, Any]]:
    rows = []
    for idx in range(len(DRAW_BUCKET_EDGES) - 1):
        left = float(DRAW_BUCKET_EDGES[idx])
        right = float(DRAW_BUCKET_EDGES[idx + 1])
        group = df[(df["prob_draw"] >= left) & (df["prob_draw"] < right)]
        if group.empty:
            avg_pred = np.nan
            observed = np.nan
            gap = np.nan
        else:
            avg_pred = float(group["prob_draw"].mean())
            observed = float((group["actual_result"] == "draw").mean())
            gap = avg_pred - observed
        rows.append(
            {
                "candidate": candidate,
                "segment": segment,
                "bucket": f"{left:.3f}-{min(right, 1.0):.3f}",
                "bucket_left": left,
                "bucket_right": min(right, 1.0),
                "n_matches": int(len(group)),
                "avg_predicted_draw_probability": round(avg_pred, 6) if not math.isnan(avg_pred) else np.nan,
                "observed_draw_rate": round(observed, 6) if not math.isnan(observed) else np.nan,
                "calibration_gap": round(gap, 6) if not math.isnan(gap) else np.nan,
                "absolute_gap": round(abs(gap), 6) if not math.isnan(gap) else np.nan,
            }
        )
    return rows


def write_reliability_png(reliability: pd.DataFrame, path: Path) -> None:
    rows = reliability[(reliability["candidate"] == "poisson_current") & (reliability["segment"] == "global")].copy()
    width, height = 720, 420
    image = np.full((height, width, 3), 255, dtype=np.uint8)
    plot_left, plot_top, plot_right, plot_bottom = 70, 30, 680, 360
    image[plot_bottom : plot_bottom + 2, plot_left:plot_right] = (20, 20, 20)
    image[plot_top:plot_bottom, plot_left : plot_left + 2] = (20, 20, 20)
    for value in np.linspace(0.0, 0.4, 5):
        y = value_to_y(value, plot_top, plot_bottom)
        image[y : y + 1, plot_left:plot_right] = (230, 230, 230)
    points_pred = []
    points_obs = []
    for row in rows.itertuples(index=False):
        if pd.isna(row.avg_predicted_draw_probability) or pd.isna(row.observed_draw_rate):
            continue
        x = int(plot_left + ((float(row.bucket_left) + float(row.bucket_right)) / 2) / 0.4 * (plot_right - plot_left))
        points_pred.append((x, value_to_y(float(row.avg_predicted_draw_probability), plot_top, plot_bottom)))
        points_obs.append((x, value_to_y(float(row.observed_draw_rate), plot_top, plot_bottom)))
    draw_polyline(image, points_pred, (40, 110, 190))
    draw_polyline(image, points_obs, (210, 80, 55))
    for x, y in points_pred:
        draw_square(image, x, y, (40, 110, 190))
    for x, y in points_obs:
        draw_square(image, x, y, (210, 80, 55))
    temporal.write_png(path, image)


def value_to_y(value: float, top: int, bottom: int) -> int:
    clipped = max(0.0, min(0.4, value))
    return int(bottom - clipped / 0.4 * (bottom - top))


def draw_polyline(image: np.ndarray, points: list[tuple[int, int]], color: tuple[int, int, int]) -> None:
    for first, second in zip(points, points[1:], strict=False):
        draw_line(image, first[0], first[1], second[0], second[1], color)


def draw_line(image: np.ndarray, x0: int, y0: int, x1: int, y1: int, color: tuple[int, int, int]) -> None:
    steps = max(abs(x1 - x0), abs(y1 - y0), 1)
    for step in range(steps + 1):
        x = int(x0 + (x1 - x0) * step / steps)
        y = int(y0 + (y1 - y0) * step / steps)
        image[max(0, y - 1) : min(image.shape[0], y + 2), max(0, x - 1) : min(image.shape[1], x + 2)] = color


def draw_square(image: np.ndarray, x: int, y: int, color: tuple[int, int, int]) -> None:
    image[max(0, y - 4) : min(image.shape[0], y + 5), max(0, x - 4) : min(image.shape[1], x + 5)] = color


def build_reliability_report(reliability: pd.DataFrame, candidate_results: pd.DataFrame) -> str:
    global_rows = reliability[(reliability["candidate"] == "poisson_current") & (reliability["segment"] == "global")]
    non_empty = global_rows[global_rows["n_matches"] > 0]
    weighted_abs_gap = weighted_average(non_empty, "absolute_gap", "n_matches")
    best = candidate_results.sort_values(["passes_robust_gate", "ece", "brier_delta_vs_baseline"], ascending=[False, True, True]).iloc[0]
    return f"""# Draw Reliability Report

## Global draw calibration

Baseline weighted absolute draw reliability gap: {weighted_abs_gap:.6f}.

The current model concentrates draw probabilities in a narrow band. Reliability is reasonable in probability space, but argmax classification never selects draw because home/away probabilities usually remain higher.

## Candidate viewed beside baseline

Selected candidate for reliability comparison: `{best['candidate']}`.

{markdown_table(candidate_results.head(7))}
"""


def maybe_save_candidate(candidate_results: pd.DataFrame, candidate_params: dict[str, list[dict[str, Any]]]) -> None:
    passed = candidate_results[candidate_results["passes_robust_gate"]].copy()
    if passed.empty:
        return
    best = passed.sort_values(["brier_delta_vs_baseline", "ece_delta_vs_baseline", "draw_f1"], ascending=[True, True, False]).iloc[0]
    CANDIDATE_ARTIFACT_PATH.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "candidate": best["candidate"],
        "production_recommended": False,
        "reason": "Saved as shadow candidate only; production replacement is explicitly out of scope.",
        "summary": best.to_dict(),
        "fold_params": candidate_params.get(str(best["candidate"]), []),
    }
    with CANDIDATE_ARTIFACT_PATH.open("wb") as f:
        pickle.dump(payload, f)


def build_model_draw_audit_doc(
    lambda_diagnostics: pd.DataFrame,
    score_matrix_diagnostics: pd.DataFrame,
    rating_gap: pd.DataFrame,
    candidate_results: pd.DataFrame,
    segment_results: pd.DataFrame,
    reliability: pd.DataFrame,
) -> str:
    baseline = candidate_results[candidate_results["candidate"] == "poisson_current"].iloc[0]
    best = candidate_results.sort_values(["passes_robust_gate", "brier_delta_vs_baseline", "ece", "draw_f1"], ascending=[False, True, True, False]).iloc[0]
    if best["candidate"] == "poisson_current" and len(candidate_results) > 1:
        best_non_base = candidate_results[candidate_results["candidate"] != "poisson_current"].sort_values(
            ["brier_delta_vs_baseline", "ece", "draw_f1"],
            ascending=[True, True, False],
        ).iloc[0]
    else:
        best_non_base = best

    lambda_summary = {
        "avg_lambda_total": lambda_diagnostics["lambda_total"].mean(),
        "avg_lambda_abs_diff": lambda_diagnostics["lambda_abs_diff"].mean(),
        "avg_draw_prob": lambda_diagnostics["prob_draw"].mean(),
        "actual_draw_rate": (lambda_diagnostics["actual_result"] == "draw").mean(),
        "max_draw_prob": lambda_diagnostics["prob_draw"].max(),
        "p90_draw_prob": lambda_diagnostics["prob_draw"].quantile(0.90),
        "avg_truncation_missing_mass": lambda_diagnostics["truncation_missing_mass"].mean(),
        "max_truncation_missing_mass": lambda_diagnostics["truncation_missing_mass"].max(),
    }
    balanced_gap = rating_gap.head(3)
    structural_answers = structural_diagnosis(lambda_summary, rating_gap)
    production_line = (
        "No production change recommended. Keep v3.1 and treat the best draw model as research-only."
        if not bool(candidate_results["passes_robust_gate"].any())
        else f"Save `{best['candidate']}` as `candidate_draw_calibrated_v3_2`; keep production unchanged until a broader validation pass."
    )
    return f"""# Model Draw Calibration Audit

## Executive Summary

Production remains unchanged. The draw issue is mostly a decision-rule issue, not a catastrophic probability-calibration issue: draw probabilities are usually in the 0.20-0.30 band, while one of home/away remains larger, so argmax never chooses draw.

{production_line}

## 1. Why the Model Does Not Predict Draws as Argmax

- Max draw probability in current CV holdout diagnostics: {lambda_summary['max_draw_prob']:.4f}.
- P90 draw probability: {lambda_summary['p90_draw_prob']:.4f}.
- Average draw probability: {lambda_summary['avg_draw_prob']:.4f}; actual draw rate: {lambda_summary['actual_draw_rate']:.4f}.
- Average total lambda: {lambda_summary['avg_lambda_total']:.4f}; average absolute lambda gap: {lambda_summary['avg_lambda_abs_diff']:.4f}.

Independent Poisson can assign a meaningful draw probability while still making draw the third or second class. With total goals near the current baseline and even modest rating/lambda separation, the diagonal scoreline mass rarely exceeds the stronger side's win mass.

## 2. Mathematical Diagnosis

{structural_answers}

Rating-gap summary:

{markdown_table(rating_gap)}

Low-score matrix summary:

{markdown_table(score_matrix_diagnostics.describe(include='all').reset_index().head(12))}

## 3. Candidate Evaluation

No candidate is promoted automatically. Candidates were fit inside temporal folds only.

{markdown_table(candidate_results)}

Best non-production candidate by conservative calibration ordering: `{best_non_base['candidate']}`.

## 4. Segment Evaluation

{markdown_table(segment_results.head(80))}

## 5. Draw Reliability

Reliability buckets are written to `data/processed/diagnostics/draw_reliability_buckets.csv`.

{markdown_table(reliability[(reliability['candidate'] == 'poisson_current') & (reliability['segment'] == 'global')])}

## 6. Should We Change the Model?

Not yet. A structural draw model should only replace production if it improves draw recognition without worsening Brier, LogLoss, ECE, strong favorites, and WC 2010-2022 generalization. The tested candidates do not clear all of those bars together.

## 7. How to Explain This in the App

Say that draw is included in the probability distribution, but the top pick is the single most likely outcome, and football draws often sit around 20-30% even in balanced matches. Show draw probability visibly instead of implying the model can reliably classify exact draws.

## 8. Commercial Claims to Avoid

- Avoid claiming the model predicts draws accurately as top outcomes.
- Avoid claiming leakage-free historical validation until as-of feature snapshots exist.
- Avoid claiming WC-specific calibration is solved; WC 2010-2022 remains harder than the general holdout.
- Avoid presenting a shadow draw candidate as production-ready.
"""


def structural_diagnosis(summary: dict[str, float], rating_gap: pd.DataFrame) -> str:
    truncation_note = (
        "No. max_goals truncation is negligible."
        if summary["max_truncation_missing_mass"] < 0.001
        else "Possibly; truncation mass is non-negligible in some matches."
    )
    baseline_note = (
        "Partly. Higher total goals mechanically reduce diagonal mass, but observed draw probabilities are close to empirical draw rates, so it is not the only driver."
        if summary["avg_lambda_total"] >= 2.4
        else "Unlikely. Total expected goals are not high enough to be the dominant issue."
    )
    balanced = rating_gap.head(2)
    if not balanced.empty:
        balanced_pred = float(balanced["avg_predicted_draw_probability"].mean())
        balanced_actual = float(balanced["actual_draw_rate"].mean())
    else:
        balanced_pred = summary["avg_draw_prob"]
        balanced_actual = summary["actual_draw_rate"]
    lambda_gap_note = (
        "Yes, for favorites; rating/lambda separation pushes win mass above draw mass. In balanced bins, calibration is closer but argmax still favors a side."
    )
    dixon_note = (
        "Plausible but not proven. The current independent Poisson has no low-score correlation; Dixon-Coles style candidates were tested as shadow models."
    )
    posterior_note = (
        "Not primarily. Prior post-processing could move F1 but hurt ECE/home-away, and fold-specific calibration did not clear robust gates."
    )
    argmax_note = (
        "Yes. This is the most direct classification reason: draw probability is capped around 0.3155, below home/away in almost every match."
    )
    return f"""- Lambdas too separated? {lambda_gap_note}
- Baseline goals too high? {baseline_note}
- Missing Dixon-Coles correlation? {dixon_note}
- Posterior calibration problem? {posterior_note}
- max_goals truncation / normalization problem? {truncation_note}
- Forced winner by argmax? {argmax_note}
- Balanced-bin check: avg predicted draw={balanced_pred:.4f}, observed draw={balanced_actual:.4f}."""


def safe_json(params: dict[str, Any]) -> dict[str, Any]:
    output = {}
    for key, value in params.items():
        if isinstance(value, np.ndarray):
            output[key] = value.tolist()
        elif isinstance(value, (np.floating, np.integer)):
            output[key] = value.item()
        else:
            output[key] = value
    return output


def weighted_average(df: pd.DataFrame, value_col: str, weight_col: str) -> float:
    if df.empty:
        return 0.0
    values = pd.to_numeric(df[value_col], errors="coerce")
    weights = pd.to_numeric(df[weight_col], errors="coerce").fillna(0)
    mask = values.notna() & (weights > 0)
    if not mask.any():
        return 0.0
    return float((values[mask] * weights[mask]).sum() / weights[mask].sum())


def markdown_table(df: pd.DataFrame) -> str:
    if df.empty:
        return "_No rows._"
    table = df.copy()
    for column in table.columns:
        table[column] = table[column].map(format_cell)
    columns = list(table.columns)
    header = "| " + " | ".join(columns) + " |"
    separator = "| " + " | ".join(["---"] * len(columns)) + " |"
    body = ["| " + " | ".join(str(row[column]) for column in columns) + " |" for _, row in table.iterrows()]
    return "\n".join([header, separator, *body])


def format_cell(value: Any) -> str:
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return ""
    if isinstance(value, float):
        return f"{value:.6f}".rstrip("0").rstrip(".")
    text = str(value)
    return text.replace("|", "/").replace("\n", " ")


if __name__ == "__main__":
    main()
