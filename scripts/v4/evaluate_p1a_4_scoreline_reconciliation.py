"""Evaluate P1A.4 scoreline reconciliation without changing production defaults."""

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
SCRIPT_DIR = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from common import probability_metrics  # noqa: E402
from train_p1a_2_1x2g_candidate import (  # noqa: E402
    GOAL_PREDICTIONS_PATH,
    V31_PREDICTIONS_PATH,
    V41_PREDICTIONS_PATH,
    merge_common_predictions,
)
from src.models.p1a2_goal import calibrated_scoreline_matrix  # noqa: E402
from src.models.p1a4_reconciliation import (  # noqa: E402
    reconcile_scoreline_matrix_to_1x2,
    scoreline_bucket_probabilities,
    scoreline_expected_goals,
)
from src.prediction_modes import (  # noqa: E402
    CANONICAL_MATCH_1X2_MODEL_VERSION,
    CANONICAL_SCORELINE_MODEL_VERSION,
)

GOAL_ARTIFACT_PATH = PROJECT_ROOT / "models" / "p1a_2" / "goal_model_candidates.json"
OUTPUT_DIR = PROJECT_ROOT / "reports" / "p1a_4"
MODEL_DIR = PROJECT_ROOT / "models" / "p1a_4"
MODEL_PATH = MODEL_DIR / "scoreline_reconciliation_candidate.json"
COMPARISON_MD = OUTPUT_DIR / "scoreline_reconciliation_comparison.md"
COMPARISON_JSON = OUTPUT_DIR / "scoreline_reconciliation_comparison.json"
PROMOTION_MD = OUTPUT_DIR / "promotion_decision_scoreline_reconciliation.md"
METRICS_CSV = OUTPUT_DIR / "scoreline_reconciliation_metrics.csv"
TOTALS_CSV = OUTPUT_DIR / "total_goals_calibration.csv"
SCORELINES_CSV = OUTPUT_DIR / "scoreline_distribution.csv"
SANITY_CSV = OUTPUT_DIR / "scoreline_sanity_checks.csv"

SCORELINE_MODEL_VERSION = "goal_model_p1a_2_reconciled_v1"
VARIANT_PRODUCTION = "production_v4_1_poisson_v3_1"
VARIANT_CANDIDATE = "v4_1_goal_model_p1a_2_reconciled_v1"
VARIANT_GOAL = "goal_model_p1a_2_unreconciled"
VARIANT_V31 = "poisson_v3_1_pure"
BUCKET_TOLERANCE = 1e-10
MAX_GOALS = 10
DISPLAY_SCORELINES = ((0, 0), (1, 1), (2, 1), (1, 0), (0, 1))


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate P1A.4 scoreline reconciliation.")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    if args.dry_run:
        print(
            {
                "dry_run": True,
                "candidate": SCORELINE_MODEL_VERSION,
                "inputs": [
                    V41_PREDICTIONS_PATH.relative_to(PROJECT_ROOT).as_posix(),
                    GOAL_PREDICTIONS_PATH.relative_to(PROJECT_ROOT).as_posix(),
                    V31_PREDICTIONS_PATH.relative_to(PROJECT_ROOT).as_posix(),
                ],
                "outputs": [
                    MODEL_PATH.relative_to(PROJECT_ROOT).as_posix(),
                    COMPARISON_MD.relative_to(PROJECT_ROOT).as_posix(),
                    PROMOTION_MD.relative_to(PROJECT_ROOT).as_posix(),
                ],
            }
        )
        return
    result = evaluate_reconciliation()
    write_outputs(result)


def evaluate_reconciliation() -> dict[str, Any]:
    goal_artifact = json.loads(GOAL_ARTIFACT_PATH.read_text(encoding="utf-8"))
    best_goal = str(goal_artifact["best_model"])
    goal_config = goal_artifact["models"][best_goal]
    goal_predictions = pd.read_csv(GOAL_PREDICTIONS_PATH, low_memory=False)
    goal_predictions = goal_predictions[goal_predictions["model"] == best_goal].copy()
    v41 = pd.read_csv(V41_PREDICTIONS_PATH, low_memory=False)
    common = merge_common_predictions(v41, goal_predictions)

    v31 = pd.read_csv(V31_PREDICTIONS_PATH, low_memory=False)
    v31 = v31[v31["model"] == "poisson_v3_1_current_snapshot"].copy()
    v31 = v31[
        [
            "split",
            "match_id",
            "expected_goals_home",
            "expected_goals_away",
            "prob_home_win",
            "prob_draw",
            "prob_away_win",
        ]
    ].rename(
        columns={
            "expected_goals_home": "v31_expected_goals_home",
            "expected_goals_away": "v31_expected_goals_away",
            "prob_home_win": "v31_home",
            "prob_draw": "v31_draw",
            "prob_away_win": "v31_away",
        }
    )
    common = common.merge(v31, on=["split", "match_id"], how="inner", validate="one_to_one")
    frames = {
        split: common[common["split"] == split].reset_index(drop=True)
        for split in ("validation", "test")
    }

    metric_rows: list[dict[str, Any]] = []
    total_rows: list[dict[str, Any]] = []
    scoreline_rows: list[dict[str, Any]] = []
    sanity_rows: list[dict[str, Any]] = []
    split_payloads: dict[str, dict[str, Any]] = {}
    for split, frame in frames.items():
        payload = build_split_payload(frame, goal_config)
        split_payloads[split] = payload
        for variant, variant_payload in payload["variants"].items():
            metrics = evaluate_variant(
                frame,
                variant_payload["probabilities"],
                variant_payload["matrices"],
                payload["v41_probabilities"],
            )
            metric_rows.append({"variant": variant, "split": split, **metrics})
            total_rows.extend(
                total_goals_calibration_rows(
                    frame,
                    variant_payload["matrices"],
                    variant,
                    split,
                )
            )
            scoreline_rows.extend(
                scoreline_distribution_rows(variant_payload["matrices"], variant, split)
            )
            sanity_rows.append(
                scoreline_sanity_row(
                    variant_payload["matrices"],
                    variant,
                    split,
                    variant_payload.get("lambda_home"),
                    variant_payload.get("lambda_away"),
                )
            )

    metrics_frame = pd.DataFrame(metric_rows)
    totals_frame = pd.DataFrame(total_rows)
    scorelines_frame = pd.DataFrame(scoreline_rows)
    sanity_frame = pd.DataFrame(sanity_rows)
    metrics_frame = add_total_calibration_metric(metrics_frame, totals_frame)
    promotion = evaluate_promotion_gates(metrics_frame, sanity_frame, goal_config)
    return {
        "best_goal_model": best_goal,
        "goal_config": goal_config,
        "metrics": metrics_frame,
        "total_goals": totals_frame,
        "scorelines": scorelines_frame,
        "sanity": sanity_frame,
        "promotion": promotion,
        "evaluated_matches": {split: len(frame) for split, frame in frames.items()},
        "split_payloads": split_payloads,
    }


def build_split_payload(frame: pd.DataFrame, goal_config: dict[str, Any]) -> dict[str, Any]:
    calibration = goal_config["calibration"]
    goal_matrices = np.stack(
        [
            calibrated_scoreline_matrix(
                float(row.lambda_home),
                float(row.lambda_away),
                draw_factor=float(calibration.get("draw_factor", 1.0)),
                low_score_factor=float(calibration.get("low_score_factor", 1.0)),
                rho=float(calibration.get("rho", 0.0)),
                max_goals=MAX_GOALS,
            )
            for row in frame.itertuples(index=False)
        ]
    )
    v31_matrices = np.stack(
        [
            calibrated_scoreline_matrix(
                float(row.v31_expected_goals_home),
                float(row.v31_expected_goals_away),
                max_goals=MAX_GOALS,
            )
            for row in frame.itertuples(index=False)
        ]
    )
    v41_probs = normalize_rows(frame[["v41_home", "v41_draw", "v41_away"]].to_numpy(float))
    reconciled = np.stack(
        [
            reconcile_scoreline_matrix_to_1x2(matrix, *target)
            for matrix, target in zip(goal_matrices, v41_probs)
        ]
    )
    goal_probs = np.stack([scoreline_bucket_probabilities(matrix) for matrix in goal_matrices])
    v31_probs = np.stack([scoreline_bucket_probabilities(matrix) for matrix in v31_matrices])
    reconciled_probs = np.stack([scoreline_bucket_probabilities(matrix) for matrix in reconciled])
    goal_lambdas_home = frame["lambda_home"].to_numpy(float)
    goal_lambdas_away = frame["lambda_away"].to_numpy(float)
    v31_lambdas_home = frame["v31_expected_goals_home"].to_numpy(float)
    v31_lambdas_away = frame["v31_expected_goals_away"].to_numpy(float)
    return {
        "v41_probabilities": v41_probs,
        "variants": {
            VARIANT_PRODUCTION: {
                "probabilities": v41_probs,
                "matrices": v31_matrices,
                "lambda_home": v31_lambdas_home,
                "lambda_away": v31_lambdas_away,
            },
            VARIANT_CANDIDATE: {
                "probabilities": reconciled_probs,
                "matrices": reconciled,
                "lambda_home": goal_lambdas_home,
                "lambda_away": goal_lambdas_away,
            },
            VARIANT_GOAL: {
                "probabilities": goal_probs,
                "matrices": goal_matrices,
                "lambda_home": goal_lambdas_home,
                "lambda_away": goal_lambdas_away,
            },
            VARIANT_V31: {
                "probabilities": v31_probs,
                "matrices": v31_matrices,
                "lambda_home": v31_lambdas_home,
                "lambda_away": v31_lambdas_away,
            },
        },
    }


def evaluate_variant(
    frame: pd.DataFrame,
    probabilities: np.ndarray,
    matrices: np.ndarray,
    v41_probabilities: np.ndarray,
) -> dict[str, Any]:
    metric_input = [
        {
            "actual_result": str(row.actual_result),
            "prob_home_win": float(probabilities[index, 0]),
            "prob_draw": float(probabilities[index, 1]),
            "prob_away_win": float(probabilities[index, 2]),
        }
        for index, row in enumerate(frame.itertuples(index=False))
    ]
    home_scores = frame["home_score"].to_numpy(int)
    away_scores = frame["away_score"].to_numpy(int)
    expected = np.asarray([scoreline_expected_goals(matrix) for matrix in matrices])
    errors = np.concatenate(
        [home_scores - expected[:, 0], away_scores - expected[:, 1]]
    )
    actual_probabilities = np.asarray(
        [
            matrix[home, away] if home < matrix.shape[0] and away < matrix.shape[1] else 1e-15
            for matrix, home, away in zip(matrices, home_scores, away_scores)
        ],
        dtype=float,
    )
    top1_hits = []
    top3_hits = []
    for matrix, home, away in zip(matrices, home_scores, away_scores):
        actual_index = home * matrix.shape[1] + away if home < matrix.shape[0] and away < matrix.shape[1] else -1
        order = np.argsort(matrix.ravel())[::-1]
        top1_hits.append(actual_index == int(order[0]))
        top3_hits.append(actual_index in set(order[:3].tolist()))
    probability_result = probability_metrics(metric_input)
    draw = draw_metrics(frame["actual_result"].to_numpy(str), probabilities)
    return {
        **probability_result,
        **draw,
        "goal_log_likelihood": round(float(np.log(np.clip(actual_probabilities, 1e-15, 1.0)).mean()), 6),
        "goal_rmse": round(float(np.sqrt(np.mean(errors**2))), 6),
        "goal_mae": round(float(np.mean(np.abs(errors))), 6),
        "scoreline_top1_accuracy": round(float(np.mean(top1_hits)), 6),
        "scoreline_top3_accuracy": round(float(np.mean(top3_hits)), 6),
        "avg_expected_total_goals": round(float(expected.sum(axis=1).mean()), 6),
        "matrix_sum_max_abs_error": float(np.max(np.abs(matrices.sum(axis=(1, 2)) - 1.0))),
        "one_x_two_max_abs_diff_vs_v4_1": float(np.max(np.abs(probabilities - v41_probabilities))),
        "draw_max_abs_diff_vs_v4_1": float(np.max(np.abs(probabilities[:, 1] - v41_probabilities[:, 1]))),
    }


def draw_metrics(actual: np.ndarray, probabilities: np.ndarray) -> dict[str, float]:
    labels = np.asarray(["home_win", "draw", "away_win"], dtype=object)
    predicted = labels[np.argmax(probabilities, axis=1)]
    actual_draw = actual == "draw"
    predicted_draw = predicted == "draw"
    true_positive = int((actual_draw & predicted_draw).sum())
    false_positive = int((~actual_draw & predicted_draw).sum())
    false_negative = int((actual_draw & ~predicted_draw).sum())
    precision = true_positive / (true_positive + false_positive) if true_positive + false_positive else 0.0
    recall = true_positive / (true_positive + false_negative) if true_positive + false_negative else 0.0
    f1 = 2.0 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {
        "draw_precision_explicit": round(precision, 6),
        "draw_recall_explicit": round(recall, 6),
        "draw_f1_explicit": round(f1, 6),
    }


def total_goals_calibration_rows(
    frame: pd.DataFrame,
    matrices: np.ndarray,
    variant: str,
    split: str,
) -> list[dict[str, Any]]:
    predicted = np.asarray([sum(scoreline_expected_goals(matrix)) for matrix in matrices])
    observed = frame["home_score"].to_numpy(float) + frame["away_score"].to_numpy(float)
    bins = [-np.inf, 1.5, 2.0, 2.5, 3.0, 3.5, 4.0, np.inf]
    labels = ["<1.5", "1.5-2.0", "2.0-2.5", "2.5-3.0", "3.0-3.5", "3.5-4.0", ">=4.0"]
    categories = pd.cut(predicted, bins=bins, labels=labels, include_lowest=True, right=False)
    output = []
    for label in labels:
        mask = np.asarray(categories == label)
        if mask.any():
            avg_predicted = float(predicted[mask].mean())
            avg_observed = float(observed[mask].mean())
            output.append(
                {
                    "variant": variant,
                    "split": split,
                    "bin": label,
                    "matches": int(mask.sum()),
                    "avg_predicted_total_goals": avg_predicted,
                    "avg_observed_total_goals": avg_observed,
                    "absolute_calibration_gap": abs(avg_predicted - avg_observed),
                }
            )
    return output


def add_total_calibration_metric(metrics: pd.DataFrame, totals: pd.DataFrame) -> pd.DataFrame:
    weighted = totals.assign(
        weighted_gap=totals["matches"] * totals["absolute_calibration_gap"]
    ).groupby(["variant", "split"], as_index=False).agg(
        weighted_gap=("weighted_gap", "sum"),
        matches=("matches", "sum"),
    )
    weighted["total_goals_calibration_mae"] = weighted["weighted_gap"] / weighted["matches"]
    return metrics.merge(
        weighted[["variant", "split", "total_goals_calibration_mae"]],
        on=["variant", "split"],
        how="left",
        validate="one_to_one",
    )


def scoreline_distribution_rows(
    matrices: np.ndarray,
    variant: str,
    split: str,
) -> list[dict[str, Any]]:
    return [
        {
            "variant": variant,
            "split": split,
            "scoreline": f"{home}-{away}",
            "avg_probability": float(matrices[:, home, away].mean()),
            "min_probability": float(matrices[:, home, away].min()),
            "max_probability": float(matrices[:, home, away].max()),
        }
        for home, away in DISPLAY_SCORELINES
    ]


def scoreline_sanity_row(
    matrices: np.ndarray,
    variant: str,
    split: str,
    lambda_home: np.ndarray | None,
    lambda_away: np.ndarray | None,
) -> dict[str, Any]:
    expected = np.asarray([scoreline_expected_goals(matrix) for matrix in matrices])
    home_goals, away_goals = np.indices(matrices.shape[1:])
    extreme_mask = home_goals + away_goals >= 7
    extreme_mass = matrices[:, extreme_mask].sum(axis=1)
    return {
        "variant": variant,
        "split": split,
        "matrix_sum_max_abs_error": float(np.max(np.abs(matrices.sum(axis=(1, 2)) - 1.0))),
        "minimum_cell_probability": float(matrices.min()),
        "maximum_cell_probability": float(matrices.max()),
        "max_expected_goals_home": float(expected[:, 0].max()),
        "max_expected_goals_away": float(expected[:, 1].max()),
        "max_expected_total_goals": float(expected.sum(axis=1).max()),
        "avg_probability_total_goals_ge_7": float(extreme_mass.mean()),
        "max_probability_total_goals_ge_7": float(extreme_mass.max()),
        "min_lambda_home": float(np.min(lambda_home)) if lambda_home is not None else None,
        "max_lambda_home": float(np.max(lambda_home)) if lambda_home is not None else None,
        "min_lambda_away": float(np.min(lambda_away)) if lambda_away is not None else None,
        "max_lambda_away": float(np.max(lambda_away)) if lambda_away is not None else None,
    }


def evaluate_promotion_gates(
    metrics: pd.DataFrame,
    sanity: pd.DataFrame,
    goal_config: dict[str, Any],
) -> dict[str, Any]:
    indexed = metrics.set_index(["split", "variant"])
    sanity_indexed = sanity.set_index(["split", "variant"])
    checks: dict[str, bool] = {}
    for split in ("validation", "test"):
        candidate = indexed.loc[(split, VARIANT_CANDIDATE)]
        candidate_sanity = sanity_indexed.loc[(split, VARIANT_CANDIDATE)]
        checks[f"{split}_1x2_exact_vs_v4_1"] = bool(
            candidate["one_x_two_max_abs_diff_vs_v4_1"] <= BUCKET_TOLERANCE
        )
        checks[f"{split}_draw_exact_vs_v4_1"] = bool(
            candidate["draw_max_abs_diff_vs_v4_1"] <= BUCKET_TOLERANCE
        )
        checks[f"{split}_matrix_sum_is_one"] = bool(
            candidate_sanity["matrix_sum_max_abs_error"] <= BUCKET_TOLERANCE
        )
        checks[f"{split}_goal_metric_improves_v31"] = bool(
            candidate["goal_rmse"] < indexed.loc[(split, VARIANT_PRODUCTION), "goal_rmse"]
            or candidate["goal_log_likelihood"] > indexed.loc[(split, VARIANT_PRODUCTION), "goal_log_likelihood"]
        )
    candidate_sanity = sanity[sanity["variant"] == VARIANT_CANDIDATE]
    checks["candidate_lambdas_within_trained_bounds"] = bool(
        candidate_sanity[["min_lambda_home", "min_lambda_away"]].min().min()
        >= float(goal_config["lambda_min"]) - BUCKET_TOLERANCE
        and candidate_sanity[["max_lambda_home", "max_lambda_away"]].max().max()
        <= float(goal_config["lambda_max"]) + BUCKET_TOLERANCE
    )
    experimental_checks = list(checks.values())
    experimental_ready = all(experimental_checks)

    canary_topk = all(
        (
            indexed.loc[(split, VARIANT_CANDIDATE), "scoreline_top1_accuracy"]
            > indexed.loc[(split, VARIANT_PRODUCTION), "scoreline_top1_accuracy"]
        )
        or (
            indexed.loc[(split, VARIANT_CANDIDATE), "scoreline_top3_accuracy"]
            > indexed.loc[(split, VARIANT_PRODUCTION), "scoreline_top3_accuracy"]
        )
        for split in ("validation", "test")
    )
    canary_totals = all(
        indexed.loc[(split, VARIANT_CANDIDATE), "total_goals_calibration_mae"]
        < indexed.loc[(split, VARIANT_PRODUCTION), "total_goals_calibration_mae"]
        for split in ("validation", "test")
    )
    checks["canary_top_k_improves_validation_and_test"] = bool(canary_topk)
    checks["canary_total_goals_calibration_improves_validation_and_test"] = bool(canary_totals)
    if not experimental_ready:
        decision = "SHADOW_ONLY"
    elif canary_topk or canary_totals:
        decision = "CANARY_USER_OPTION"
    else:
        decision = "EXPERIMENTAL_ADMIN"
    return {
        "decision": decision,
        "experimental_ready": experimental_ready,
        "canary_ready": bool(experimental_ready and (canary_topk or canary_totals)),
        "default_scoreline_ready": False,
        "manual_review_required_for_default": True,
        "checks": checks,
    }


def normalize_rows(values: np.ndarray) -> np.ndarray:
    array = np.asarray(values, dtype=float)
    totals = array.sum(axis=1, keepdims=True)
    if not np.isfinite(array).all() or (array < 0).any() or (totals <= 0).any():
        raise ValueError("Invalid probability rows.")
    return array / totals


def write_outputs(result: dict[str, Any]) -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    result["metrics"].to_csv(METRICS_CSV, index=False, encoding="utf-8")
    result["total_goals"].to_csv(TOTALS_CSV, index=False, encoding="utf-8")
    result["scorelines"].to_csv(SCORELINES_CSV, index=False, encoding="utf-8")
    result["sanity"].to_csv(SANITY_CSV, index=False, encoding="utf-8")
    model_payload = {
        "schema_version": "p1a_4_scoreline_reconciliation_v1",
        "scoreline_model_version": SCORELINE_MODEL_VERSION,
        "one_x_two_model_version": CANONICAL_MATCH_1X2_MODEL_VERSION,
        "goal_shape_model_version": result["best_goal_model"],
        "reconciliation": {
            "method": "outcome_bucket_proportional_rescaling",
            "zero_bucket_fallback": "uniform_within_outcome_bucket",
            "bucket_tolerance": BUCKET_TOLERANCE,
            "max_goals": MAX_GOALS,
        },
        "promotion": result["promotion"],
        "is_experimental": True,
        "default": False,
        "feature_flag": "ENABLE_RECONCILED_GOAL_MODEL",
        "feature_flag_default": False,
        "serving_integration": {
            "entrypoint": "backend.services.prediction_pipeline.predict_match_distribution_p1a4_reconciled",
            "requires_explicit_internal_authorization": True,
            "public_frontend_exposed": False,
            "fallback": "canonical_v4_1_plus_poisson_v3_1",
        },
    }
    MODEL_PATH.write_text(json.dumps(model_payload, indent=2, ensure_ascii=False), encoding="utf-8")
    comparison_payload = {
        "candidate": SCORELINE_MODEL_VERSION,
        "evaluated_matches": result["evaluated_matches"],
        "promotion": result["promotion"],
        "metrics": result["metrics"].to_dict("records"),
        "sanity": result["sanity"].to_dict("records"),
        "scoreline_distribution": result["scorelines"].to_dict("records"),
    }
    COMPARISON_JSON.write_text(json.dumps(comparison_payload, indent=2, ensure_ascii=False), encoding="utf-8")
    COMPARISON_MD.write_text(render_comparison(result), encoding="utf-8")
    PROMOTION_MD.write_text(render_promotion(result), encoding="utf-8")
    for path in (
        MODEL_PATH,
        COMPARISON_MD,
        COMPARISON_JSON,
        PROMOTION_MD,
        METRICS_CSV,
        TOTALS_CSV,
        SCORELINES_CSV,
        SANITY_CSV,
    ):
        print(f"written: {path.relative_to(PROJECT_ROOT).as_posix()}")


def render_comparison(result: dict[str, Any]) -> str:
    lines = [
        "# P1A.4 — scoreline reconciliation evaluation",
        "",
        f"Common v4.1/P1A.2/v3.1 evaluation: validation={result['evaluated_matches']['validation']}, test={result['evaluated_matches']['test']}.",
        "",
        "The reconciled candidate takes 1X2 only from v4.1 and preserves the P1A.2 goal-model scoreline shape conditionally inside home/draw/away buckets.",
        "",
        "| Variant | Split | 1X2 LL | Brier | ECE | Draw F1 | Goal LL | Goal RMSE | Goal MAE | Top-1 | Top-3 | Total calibration MAE | Max 1X2 diff |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for row in result["metrics"].to_dict("records"):
        lines.append(
            f"| {row['variant']} | {row['split']} | {row['log_loss']:.6f} | {row['brier_score']:.6f} | {row['ece']:.6f} | {row['draw_f1_explicit']:.6f} | {row['goal_log_likelihood']:.6f} | {row['goal_rmse']:.6f} | {row['goal_mae']:.6f} | {row['scoreline_top1_accuracy']:.6f} | {row['scoreline_top3_accuracy']:.6f} | {row['total_goals_calibration_mae']:.6f} | {row['one_x_two_max_abs_diff_vs_v4_1']:.3e} |"
        )
    lines.extend(
        [
            "",
            "## Selected scoreline probabilities",
            "",
            "| Variant | Split | Scoreline | Mean probability | Min | Max |",
            "|---|---|---|---:|---:|---:|",
        ]
    )
    for row in result["scorelines"].to_dict("records"):
        lines.append(
            f"| {row['variant']} | {row['split']} | {row['scoreline']} | {row['avg_probability']:.6f} | {row['min_probability']:.6f} | {row['max_probability']:.6f} |"
        )
    lines.extend(
        [
            "",
            "Full total-goals calibration bins and extreme-score sanity checks are stored in the adjacent CSV artifacts.",
        ]
    )
    return "\n".join(lines) + "\n"


def render_promotion(result: dict[str, Any]) -> str:
    promotion = result["promotion"]
    lines = [
        "# P1A.4 — promotion decision scoreline reconciliation",
        "",
        f"## {promotion['decision']}",
        "",
        f"Candidate: `{SCORELINE_MODEL_VERSION}`.",
        "",
        "| Gate | Result |",
        "|---|---|",
    ]
    for key, value in promotion["checks"].items():
        lines.append(f"| {key} | {'PASS' if value else 'FAIL'} |")
    lines.extend(
        [
            "",
            f"`default_scoreline_ready={str(promotion['default_scoreline_ready']).lower()}`. Manual review and robust served backtesting remain mandatory for default promotion.",
            "",
            "Public production remains v4.1 1X2 + Poisson v3.1 scorelines. No user is activated by this decision.",
        ]
    )
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    main()
