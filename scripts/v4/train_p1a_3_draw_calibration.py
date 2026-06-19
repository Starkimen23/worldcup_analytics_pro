"""Diagnose and calibrate draw behaviour for the P1A.3 1X2G candidate."""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any, Callable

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
    V41_PREDICTIONS_PATH,
    merge_common_predictions,
)
from src.models.p1a2_goal import calibrated_scoreline_matrix  # noqa: E402

FEATURE_STORE_PATH = PROJECT_ROOT / "data" / "processed" / "v4_2" / "match_feature_store_p1a_asof.csv"
GOAL_CANDIDATES_PATH = PROJECT_ROOT / "models" / "p1a_2" / "goal_model_candidates.json"
OUTPUT_DIR = PROJECT_ROOT / "reports" / "p1a_3"
MODEL_DIR = PROJECT_ROOT / "models" / "p1a_3"
DIAGNOSTICS_MD = OUTPUT_DIR / "draw_failure_diagnostics.md"
COMPARISON_MD = OUTPUT_DIR / "draw_calibration_comparison.md"
COMPARISON_JSON = OUTPUT_DIR / "draw_calibration_comparison.json"
PROMOTION_MD = OUTPUT_DIR / "promotion_decision_draw_calibrated.md"
MODEL_PATH = MODEL_DIR / "draw_calibration_candidates.json"
METRICS_CSV = OUTPUT_DIR / "draw_calibration_metrics.csv"
GRID_CSV = OUTPUT_DIR / "draw_calibration_grid.csv"
BINS_CSV = OUTPUT_DIR / "draw_probability_bins.csv"
SEGMENTS_CSV = OUTPUT_DIR / "draw_segment_metrics.csv"
CONFUSION_CSV = OUTPUT_DIR / "draw_confusion_matrices.csv"
DISAGREEMENTS_CSV = OUTPUT_DIR / "draw_disagreement_matches.csv"

LABELS = ["home_win", "draw", "away_win"]
P1A2_WEIGHT = 0.4
MAX_DRAW_RATE_ABSOLUTE_DEVIATION = 0.07


def main() -> None:
    parser = argparse.ArgumentParser(description="Train P1A.3 draw calibrators.")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    if args.dry_run:
        print(
            {
                "dry_run": True,
                "inputs": [
                    V41_PREDICTIONS_PATH.relative_to(PROJECT_ROOT).as_posix(),
                    GOAL_PREDICTIONS_PATH.relative_to(PROJECT_ROOT).as_posix(),
                ],
                "families": ["draw_bias", "draw_temperature", "dynamic_floor", "scoreline_draw_boost", "dixon_coles_rho", "constrained_blend"],
                "outputs": [MODEL_PATH.relative_to(PROJECT_ROOT).as_posix(), DIAGNOSTICS_MD.relative_to(PROJECT_ROOT).as_posix(), PROMOTION_MD.relative_to(PROJECT_ROOT).as_posix()],
            }
        )
        return
    result = train_draw_calibrators()
    write_outputs(result)


def train_draw_calibrators() -> dict[str, Any]:
    goal_artifact = json.loads(GOAL_CANDIDATES_PATH.read_text(encoding="utf-8"))
    best_goal = str(goal_artifact["best_model"])
    goal_predictions = pd.read_csv(GOAL_PREDICTIONS_PATH, low_memory=False)
    goal_predictions = goal_predictions[goal_predictions["model"] == best_goal].copy()
    v41 = pd.read_csv(V41_PREDICTIONS_PATH, low_memory=False)
    common = merge_common_predictions(v41, goal_predictions)
    common = attach_metadata(common)
    frames = {split: common[common["split"] == split].reset_index(drop=True) for split in ("validation", "test")}
    arrays = {
        split: {
            "v41": frame[["v41_home", "v41_draw", "v41_away"]].to_numpy(float),
            "goal": frame[["goal_home", "goal_draw", "goal_away"]].to_numpy(float),
        }
        for split, frame in frames.items()
    }
    for split in frames:
        arrays[split]["blend"] = normalize_probs(P1A2_WEIGHT * arrays[split]["v41"] + (1.0 - P1A2_WEIGHT) * arrays[split]["goal"])

    base_matrices = {split: build_base_matrices(frame) for split, frame in frames.items()}
    validation = frames["validation"]
    baseline_val = evaluate_probs(validation, arrays["validation"]["v41"])
    actual_draw_rate = float((validation["actual_result"] == "draw").mean())

    grids: list[dict[str, Any]] = []
    family_winners: dict[str, dict[str, Any]] = {}

    def search(family: str, candidates: list[tuple[dict[str, Any], np.ndarray]]) -> None:
        rows = []
        for params, probs in candidates:
            metrics = evaluate_probs(validation, probs)
            feasible = draw_constraints_pass(metrics, baseline_val, actual_draw_rate)
            row = {"family": family, "params": json.dumps(params, sort_keys=True), "feasible": feasible, **metrics}
            rows.append(row)
            grids.append(row)
        feasible_rows = [row for row in rows if row["feasible"]]
        if feasible_rows:
            winner = min(
                feasible_rows,
                key=lambda row: (-row["draw_f1_explicit"], row["log_loss"], row["brier_score"], row["ece"]),
            )
        else:
            winner = min(
                rows,
                key=lambda row: (-row["draw_f1_explicit"], row["log_loss"], row["brier_score"], row["ece"]),
            )
        family_winners[family] = {"params": json.loads(winner["params"]), "validation": winner, "feasible": bool(winner["feasible"])}

    search(
        "draw_bias_calibration",
        [({"bias": round(float(bias), 2)}, apply_draw_bias(arrays["validation"]["blend"], float(bias))) for bias in np.arange(-0.50, 0.801, 0.05)],
    )
    search(
        "class_temperature_calibration",
        [({"draw_temperature": round(float(temp), 2)}, apply_draw_temperature(arrays["validation"]["blend"], float(temp))) for temp in np.arange(0.60, 1.81, 0.10)],
    )
    floor_candidates = []
    val_gap = validation["elo_diff_pre"].abs().to_numpy(float)
    for threshold in (75.0, 100.0, 125.0, 150.0, 200.0):
        for max_floor in (0.24, 0.26, 0.28, 0.30, 0.32):
            params = {"elo_threshold": threshold, "max_floor": max_floor, "edge_floor": 0.18}
            floor_candidates.append((params, apply_dynamic_draw_floor(arrays["validation"]["blend"], val_gap, **params)))
    search("draw_mass_floor", floor_candidates)

    boost_candidates = []
    for factor in np.arange(1.0, 2.01, 0.10):
        goal_probs, _, _ = matrix_candidate(base_matrices["validation"], draw_boost=float(factor))
        boost_candidates.append(({"draw_boost": round(float(factor), 2)}, normalize_probs(P1A2_WEIGHT * arrays["validation"]["v41"] + (1.0 - P1A2_WEIGHT) * goal_probs)))
    search("scoreline_draw_boost", boost_candidates)

    rho_candidates = []
    val_lh = validation["lambda_home"].to_numpy(float)
    val_la = validation["lambda_away"].to_numpy(float)
    for rho in np.arange(-0.20, 0.101, 0.025):
        goal_probs, _, _ = matrix_candidate(base_matrices["validation"], rho=float(rho), lambda_home=val_lh, lambda_away=val_la)
        rho_candidates.append(({"rho": round(float(rho), 3)}, normalize_probs(P1A2_WEIGHT * arrays["validation"]["v41"] + (1.0 - P1A2_WEIGHT) * goal_probs)))
    search("dixon_coles_rho", rho_candidates)

    search(
        "blend_with_draw_constraint",
        [({"v4_1_weight": round(float(weight), 2)}, normalize_probs(float(weight) * arrays["validation"]["v41"] + (1.0 - float(weight)) * arrays["validation"]["goal"])) for weight in np.arange(0.0, 1.001, 0.05)],
    )

    eligible = {family: winner for family, winner in family_winners.items() if winner["feasible"]}
    selected_family, selected = min(
        eligible.items(),
        key=lambda item: (
            -item[1]["validation"]["draw_f1_explicit"],
            item[1]["validation"]["log_loss"],
            item[1]["validation"]["brier_score"],
            item[1]["validation"]["ece"],
        ),
    ) if eligible else min(family_winners.items(), key=lambda item: -item[1]["validation"]["draw_f1"])

    variants: dict[str, dict[str, np.ndarray]] = {"validation": {}, "test": {}}
    for split in ("validation", "test"):
        variants[split] = {
            "v4_1": arrays[split]["v41"],
            "goal_model_only": arrays[split]["goal"],
            "p1a_2_blend": arrays[split]["blend"],
            "v4_1_1x2_goal_scorelines": arrays[split]["v41"],
        }
        for family, winner in family_winners.items():
            variants[split][family] = apply_family(
                family,
                winner["params"],
                frames[split],
                arrays[split],
                base_matrices[split],
            )

    metric_rows: list[dict[str, Any]] = []
    bins_rows: list[dict[str, Any]] = []
    confusion_rows: list[dict[str, Any]] = []
    segment_rows: list[dict[str, Any]] = []
    for split, split_variants in variants.items():
        for variant, probs in split_variants.items():
            metrics = evaluate_probs(frames[split], probs)
            metric_rows.append({"variant": variant, "split": split, **metrics})
            bins_rows.extend(draw_probability_bins(frames[split], probs, variant, split))
            confusion_rows.extend(confusion_matrix_rows(frames[split], probs, variant, split))
            if variant in {"v4_1", "p1a_2_blend", selected_family, "v4_1_1x2_goal_scorelines"}:
                segment_rows.extend(draw_segment_metrics(frames[split], probs, variant, split))

    metrics_frame = pd.DataFrame(metric_rows)
    selected_test = metrics_frame[(metrics_frame["variant"] == selected_family) & (metrics_frame["split"] == "test")].iloc[0].to_dict()
    selected_validation = metrics_frame[(metrics_frame["variant"] == selected_family) & (metrics_frame["split"] == "validation")].iloc[0].to_dict()
    baseline_test = metrics_frame[(metrics_frame["variant"] == "v4_1") & (metrics_frame["split"] == "test")].iloc[0].to_dict()
    promotion = evaluate_draw_promotion_gates(selected_validation, selected_test, baseline_val, baseline_test)
    recommendation = (
        "draw_calibrated_1x2g"
        if promotion["all_gates_passed"]
        else "v4_1_for_1x2_plus_poisson_calibrated_v3_for_scorelines"
    )
    if not promotion["all_gates_passed"]:
        promotion["decision"] = "SHADOW_ONLY"

    disagreements = build_disagreements(frames, variants)
    diagnostic_summary = build_diagnostic_summary(frames, arrays, base_matrices)
    return {
        "best_goal_model": best_goal,
        "selected_family": selected_family,
        "selected_params": selected["params"],
        "family_winners": family_winners,
        "metrics": metrics_frame,
        "grid": pd.DataFrame(grids),
        "bins": pd.DataFrame(bins_rows),
        "confusions": pd.DataFrame(confusion_rows),
        "segments": pd.DataFrame(segment_rows),
        "disagreements": disagreements,
        "diagnostics": diagnostic_summary,
        "promotion": promotion,
        "recommendation": recommendation,
    }


def attach_metadata(common: pd.DataFrame) -> pd.DataFrame:
    store = pd.read_csv(FEATURE_STORE_PATH, low_memory=False)
    columns = ["match_id", "match_importance", "neutral", "coverage_tier", "elo_diff_pre"]
    return common.merge(store[columns], on="match_id", how="left")


def normalize_probs(probs: np.ndarray) -> np.ndarray:
    probs = np.clip(np.asarray(probs, dtype=float), 1e-12, None)
    return probs / probs.sum(axis=1, keepdims=True)


def apply_draw_bias(probs: np.ndarray, bias: float) -> np.ndarray:
    logits = np.log(np.clip(probs, 1e-12, 1.0))
    logits[:, 1] += bias
    logits -= logits.max(axis=1, keepdims=True)
    return normalize_probs(np.exp(logits))


def apply_draw_temperature(probs: np.ndarray, draw_temperature: float) -> np.ndarray:
    if draw_temperature <= 0:
        raise ValueError("Draw temperature must be positive.")
    logits = np.log(np.clip(probs, 1e-12, 1.0))
    non_draw_center = 0.5 * (logits[:, 0] + logits[:, 2])
    logits[:, 1] = non_draw_center + (logits[:, 1] - non_draw_center) / draw_temperature
    logits -= logits.max(axis=1, keepdims=True)
    return normalize_probs(np.exp(logits))


def apply_dynamic_draw_floor(
    probs: np.ndarray,
    elo_gap: np.ndarray,
    elo_threshold: float,
    max_floor: float,
    edge_floor: float = 0.18,
) -> np.ndarray:
    output = normalize_probs(probs.copy())
    closeness = np.clip(1.0 - np.asarray(elo_gap, dtype=float) / max(float(elo_threshold), 1e-6), 0.0, 1.0)
    floor = edge_floor + closeness * (max_floor - edge_floor)
    new_draw = np.maximum(output[:, 1], floor)
    non_draw = output[:, [0, 2]]
    non_draw_total = non_draw.sum(axis=1)
    scale = np.divide(1.0 - new_draw, non_draw_total, out=np.zeros_like(new_draw), where=non_draw_total > 0)
    output[:, 0] *= scale
    output[:, 2] *= scale
    output[:, 1] = new_draw
    return normalize_probs(output)


def boost_draw_scorelines(matrices: np.ndarray, factor: float, max_draw_goal: int = 3) -> np.ndarray:
    output = matrices.copy()
    for goal in range(max_draw_goal + 1):
        output[:, goal, goal] *= factor
    output /= output.sum(axis=(1, 2), keepdims=True)
    return output


def apply_dixon_coles_rho(matrices: np.ndarray, lambda_home: np.ndarray, lambda_away: np.ndarray, rho: float) -> np.ndarray:
    output = matrices.copy()
    output[:, 0, 0] *= np.maximum(1.0 - lambda_home * lambda_away * rho, 0.05)
    output[:, 0, 1] *= np.maximum(1.0 + lambda_home * rho, 0.05)
    output[:, 1, 0] *= np.maximum(1.0 + lambda_away * rho, 0.05)
    output[:, 1, 1] *= max(1.0 - rho, 0.05)
    output /= output.sum(axis=(1, 2), keepdims=True)
    return output


def build_base_matrices(frame: pd.DataFrame) -> np.ndarray:
    return np.stack(
        [
            calibrated_scoreline_matrix(float(row.lambda_home), float(row.lambda_away), low_score_factor=1.10)
            for row in frame.itertuples(index=False)
        ]
    )


def matrix_candidate(
    base: np.ndarray,
    *,
    draw_boost: float | None = None,
    rho: float | None = None,
    lambda_home: np.ndarray | None = None,
    lambda_away: np.ndarray | None = None,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    matrices = base
    if draw_boost is not None:
        matrices = boost_draw_scorelines(matrices, draw_boost)
    if rho is not None:
        assert lambda_home is not None and lambda_away is not None
        matrices = apply_dixon_coles_rho(matrices, lambda_home, lambda_away, rho)
    lower = np.tril(np.ones((11, 11), dtype=bool), -1)
    upper = np.triu(np.ones((11, 11), dtype=bool), 1)
    probs = np.column_stack([matrices[:, lower].sum(axis=1), np.trace(matrices, axis1=1, axis2=2), matrices[:, upper].sum(axis=1)])
    goals = np.arange(11, dtype=float)
    expected_home = (matrices.sum(axis=2) * goals).sum(axis=1)
    expected_away = (matrices.sum(axis=1) * goals).sum(axis=1)
    return normalize_probs(probs), expected_home, expected_away


def apply_family(
    family: str,
    params: dict[str, Any],
    frame: pd.DataFrame,
    arrays: dict[str, np.ndarray],
    matrices: np.ndarray,
) -> np.ndarray:
    if family == "draw_bias_calibration":
        return apply_draw_bias(arrays["blend"], float(params["bias"]))
    if family == "class_temperature_calibration":
        return apply_draw_temperature(arrays["blend"], float(params["draw_temperature"]))
    if family == "draw_mass_floor":
        return apply_dynamic_draw_floor(arrays["blend"], frame["elo_diff_pre"].abs().to_numpy(float), **params)
    if family == "scoreline_draw_boost":
        goal_probs, _, _ = matrix_candidate(matrices, draw_boost=float(params["draw_boost"]))
        return normalize_probs(P1A2_WEIGHT * arrays["v41"] + (1.0 - P1A2_WEIGHT) * goal_probs)
    if family == "dixon_coles_rho":
        goal_probs, _, _ = matrix_candidate(
            matrices,
            rho=float(params["rho"]),
            lambda_home=frame["lambda_home"].to_numpy(float),
            lambda_away=frame["lambda_away"].to_numpy(float),
        )
        return normalize_probs(P1A2_WEIGHT * arrays["v41"] + (1.0 - P1A2_WEIGHT) * goal_probs)
    if family == "blend_with_draw_constraint":
        weight = float(params["v4_1_weight"])
        return normalize_probs(weight * arrays["v41"] + (1.0 - weight) * arrays["goal"])
    raise ValueError(f"Unknown draw calibration family: {family}")


def evaluate_probs(frame: pd.DataFrame, probs: np.ndarray) -> dict[str, Any]:
    rows = [
        {"actual_result": str(row.actual_result), "prob_home_win": probs[idx, 0], "prob_draw": probs[idx, 1], "prob_away_win": probs[idx, 2]}
        for idx, row in enumerate(frame.itertuples(index=False))
    ]
    return {
        **probability_metrics(rows),
        **draw_class_metrics(frame["actual_result"].to_numpy(str), probs),
        **goal_model_metrics(frame),
        "avg_prob_draw": round(float(probs[:, 1].mean()), 6),
        "actual_draw_rate": round(float((frame["actual_result"] == "draw").mean()), 6),
    }


def goal_model_metrics(frame: pd.DataFrame) -> dict[str, float]:
    """Report the unchanged P1A.2 goal-model quality beside each 1X2 calibrator."""
    home_score = frame["home_score"].to_numpy(float)
    away_score = frame["away_score"].to_numpy(float)
    lambda_home = np.clip(frame["lambda_home"].to_numpy(float), 1e-12, None)
    lambda_away = np.clip(frame["lambda_away"].to_numpy(float), 1e-12, None)
    expected_home = frame["expected_goals_home"].to_numpy(float)
    expected_away = frame["expected_goals_away"].to_numpy(float)
    log_likelihood = (
        home_score * np.log(lambda_home)
        - lambda_home
        - np.asarray([math.lgamma(value + 1.0) for value in home_score])
        + away_score * np.log(lambda_away)
        - lambda_away
        - np.asarray([math.lgamma(value + 1.0) for value in away_score])
    )
    squared_error = np.concatenate(
        [(home_score - expected_home) ** 2, (away_score - expected_away) ** 2]
    )
    return {
        "goal_log_likelihood_per_match": round(float(log_likelihood.mean()), 6),
        "goal_rmse": round(float(np.sqrt(squared_error.mean())), 6),
    }


def draw_class_metrics(actual: np.ndarray, probs: np.ndarray) -> dict[str, float]:
    predicted = np.asarray(LABELS, dtype=object)[np.argmax(probs, axis=1)]
    actual_draw = actual == "draw"
    predicted_draw = predicted == "draw"
    tp = int((actual_draw & predicted_draw).sum())
    fp = int((~actual_draw & predicted_draw).sum())
    fn = int((actual_draw & ~predicted_draw).sum())
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {"draw_precision": round(precision, 6), "draw_recall": round(recall, 6), "draw_f1_explicit": round(f1, 6), "predicted_draw_rate": round(float(predicted_draw.mean()), 6)}


def draw_constraints_pass(metrics: dict[str, Any], baseline: dict[str, Any], actual_draw_rate: float) -> bool:
    draw_rate_deviation = abs(float(metrics["avg_prob_draw"]) - actual_draw_rate)
    baseline_deviation = abs(float(baseline["avg_prob_draw"]) - actual_draw_rate)
    return bool(
        metrics["draw_f1_explicit"] >= baseline["draw_f1_explicit"] * 0.90
        and metrics["draw_recall"] >= baseline["draw_recall"] * 0.85
        and draw_rate_deviation <= MAX_DRAW_RATE_ABSOLUTE_DEVIATION
        and draw_rate_deviation <= baseline_deviation
    )


def evaluate_draw_promotion_gates(
    validation: dict[str, Any],
    test: dict[str, Any],
    baseline_validation: dict[str, Any],
    baseline_test: dict[str, Any],
) -> dict[str, Any]:
    checks = {
        "test_draw_f1_within_10pct": bool(test["draw_f1_explicit"] >= baseline_test["draw_f1_explicit"] * 0.90),
        "test_draw_recall_within_15pct": bool(test["draw_recall"] >= baseline_test["draw_recall"] * 0.85),
        "test_log_loss_not_worse": bool(test["log_loss"] <= baseline_test["log_loss"]),
        "test_brier_not_worse": bool(test["brier_score"] <= baseline_test["brier_score"]),
        "test_ece_within_10pct": bool(test["ece"] <= baseline_test["ece"] * 1.10),
        "validation_and_test_log_loss_stable": bool(validation["log_loss"] <= baseline_validation["log_loss"] and test["log_loss"] <= baseline_test["log_loss"]),
        "validation_and_test_brier_stable": bool(validation["brier_score"] <= baseline_validation["brier_score"] and test["brier_score"] <= baseline_test["brier_score"]),
    }
    all_passed = all(checks.values())
    return {"decision": "EXPERIMENTAL_ADMIN" if all_passed else "SHADOW_ONLY", "all_gates_passed": all_passed, "checks": checks}


def draw_probability_bins(frame: pd.DataFrame, probs: np.ndarray, variant: str, split: str) -> list[dict[str, Any]]:
    output = []
    actual = (frame["actual_result"] == "draw").to_numpy(float)
    for idx in range(10):
        lower, upper = idx / 10.0, (idx + 1) / 10.0
        mask = (probs[:, 1] >= lower) & (probs[:, 1] < upper if idx < 9 else probs[:, 1] <= upper)
        if mask.any():
            output.append({"variant": variant, "split": split, "bin": f"{lower:.1f}-{upper:.1f}", "matches": int(mask.sum()), "avg_prob_draw": float(probs[mask, 1].mean()), "observed_draw_rate": float(actual[mask].mean()), "calibration_gap": abs(float(probs[mask, 1].mean()) - float(actual[mask].mean()))})
    return output


def confusion_matrix_rows(frame: pd.DataFrame, probs: np.ndarray, variant: str, split: str) -> list[dict[str, Any]]:
    predicted = np.asarray(LABELS, dtype=object)[np.argmax(probs, axis=1)]
    actual = frame["actual_result"].to_numpy(str)
    return [{"variant": variant, "split": split, "actual": actual_label, "predicted": predicted_label, "matches": int(((actual == actual_label) & (predicted == predicted_label)).sum())} for actual_label in LABELS for predicted_label in LABELS]


def draw_segment_metrics(frame: pd.DataFrame, probs: np.ndarray, variant: str, split: str) -> list[dict[str, Any]]:
    work = frame.copy()
    work["_index"] = np.arange(len(work))
    work["friendly_segment"] = work["match_importance"].map(lambda value: "friendly" if value == "friendly" else "competitive")
    work["elo_gap_segment"] = pd.cut(work["elo_diff_pre"].abs(), [-1, 75, 150, float("inf")], labels=["low", "medium", "high"])
    work["favorite_segment"] = pd.cut(work["elo_diff_pre"].abs(), [-1, 100, 200, float("inf")], labels=["even", "moderate", "strong"])
    dimensions = {"friendly_competitive": "friendly_segment", "match_importance": "match_importance", "neutral": "neutral", "favorite_strength": "favorite_segment", "elo_gap": "elo_gap_segment"}
    output = []
    for dimension, column in dimensions.items():
        for segment, group in work.groupby(column, dropna=False):
            indices = group["_index"].to_numpy(int)
            output.append({"variant": variant, "split": split, "dimension": dimension, "segment": str(segment), **evaluate_probs(group, probs[indices])})
    return output


def build_disagreements(frames: dict[str, pd.DataFrame], variants: dict[str, dict[str, np.ndarray]]) -> pd.DataFrame:
    rows = []
    for split, frame in frames.items():
        v41_pred = np.argmax(variants[split]["v4_1"], axis=1)
        blend_pred = np.argmax(variants[split]["p1a_2_blend"], axis=1)
        mask = (v41_pred == 1) & (blend_pred != 1)
        selected = frame.loc[mask, ["match_id", "match_date", "home_team", "away_team", "actual_result", "elo_diff_pre"]].copy()
        selected["split"] = split
        selected["v4_1_p_draw"] = variants[split]["v4_1"][mask, 1]
        selected["p1a2_blend_p_draw"] = variants[split]["p1a_2_blend"][mask, 1]
        selected["actual_is_draw"] = selected["actual_result"] == "draw"
        rows.append(selected)
    return pd.concat(rows, ignore_index=True).sort_values(["split", "v4_1_p_draw"], ascending=[True, False]).head(500)


def build_diagnostic_summary(frames: dict[str, pd.DataFrame], arrays: dict[str, dict[str, np.ndarray]], matrices: dict[str, np.ndarray]) -> list[dict[str, Any]]:
    output = []
    for split, frame in frames.items():
        draw_mask = frame["actual_result"].to_numpy(str) == "draw"
        diag_0_2 = matrices[split][:, 0, 0] + matrices[split][:, 1, 1] + matrices[split][:, 2, 2]
        for name in ("v41", "goal", "blend"):
            output.append({"split": split, "variant": name, "actual_draws": int(draw_mask.sum()), **evaluate_probs(frame, arrays[split][name]), "avg_goal_draw_score_mass_0_0_1_1_2_2": float(diag_0_2.mean()), "avg_goal_draw_score_mass_on_actual_draws": float(diag_0_2[draw_mask].mean())})
    return output


def write_outputs(result: dict[str, Any]) -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    result["metrics"].to_csv(METRICS_CSV, index=False, encoding="utf-8")
    result["grid"].to_csv(GRID_CSV, index=False, encoding="utf-8")
    result["bins"].to_csv(BINS_CSV, index=False, encoding="utf-8")
    result["segments"].to_csv(SEGMENTS_CSV, index=False, encoding="utf-8")
    result["confusions"].to_csv(CONFUSION_CSV, index=False, encoding="utf-8")
    result["disagreements"].to_csv(DISAGREEMENTS_CSV, index=False, encoding="utf-8")
    model_payload = {
        "schema_version": "p1a_3_draw_calibration_v1",
        "base_candidate": "draft_analytica_1x2g_v1_candidate",
        "selected_family": result["selected_family"],
        "selected_params": result["selected_params"],
        "family_winners": result["family_winners"],
        "promotion": result["promotion"],
        "recommendation": result["recommendation"],
        "selection_protocol": {
            "fit_split": "validation_only",
            "objective": "maximize_validation_draw_f1_within_constraints_then_minimize_log_loss_brier_ece",
            "constraints": {
                "draw_f1_min_ratio_vs_v4_1": 0.90,
                "draw_recall_min_ratio_vs_v4_1": 0.85,
                "max_absolute_draw_rate_gap": MAX_DRAW_RATE_ABSOLUTE_DEVIATION,
                "draw_rate_gap_must_not_exceed_v4_1": True,
            },
            "test_usage": "promotion_gates_only",
        },
        "default": False,
    }
    MODEL_PATH.write_text(json.dumps(model_payload, indent=2, ensure_ascii=False), encoding="utf-8")
    report = {"selected_family": result["selected_family"], "selected_params": result["selected_params"], "recommendation": result["recommendation"], "promotion": result["promotion"], "diagnostics": result["diagnostics"], "metrics": result["metrics"].to_dict("records"), "family_winners": result["family_winners"]}
    COMPARISON_JSON.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    DIAGNOSTICS_MD.write_text(render_diagnostics(result), encoding="utf-8")
    COMPARISON_MD.write_text(render_comparison(result), encoding="utf-8")
    PROMOTION_MD.write_text(render_promotion(result), encoding="utf-8")
    for path in (MODEL_PATH, DIAGNOSTICS_MD, COMPARISON_MD, COMPARISON_JSON, PROMOTION_MD, METRICS_CSV, GRID_CSV, BINS_CSV, SEGMENTS_CSV, CONFUSION_CSV, DISAGREEMENTS_CSV):
        print(f"written: {path.relative_to(PROJECT_ROOT).as_posix()}")


def render_diagnostics(result: dict[str, Any]) -> str:
    lines = ["# P1A.3 — diagnóstico del colapso de empates", "", "El blend P1A.2 redujo P(draw) y, sobre todo, dejó de colocar draw como argmax. La pérdida proviene del goal model: su distribución puede estar bien calibrada en promedio, pero casi nunca supera simultáneamente las probabilidades home/away.", "", "| Split | Variante | N | Empates reales | Draw rate real | P(draw) media | Precision | Recall | F1 | Predicted draw rate | Masa 0-0/1-1/2-2 |", "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for row in result["diagnostics"]:
        lines.append(f"| {row['split']} | {row['variant']} | {row['evaluated_matches']} | {row['actual_draws']} | {row['actual_draw_rate']:.4f} | {row['avg_prob_draw']:.4f} | {row['draw_precision']:.4f} | {row['draw_recall']:.4f} | {row['draw_f1_explicit']:.4f} | {row['predicted_draw_rate']:.4f} | {row['avg_goal_draw_score_mass_0_0_1_1_2_2']:.4f} |")

    lines.extend(["", "## Matrices de confusión", ""])
    variant_map = {"v4_1": "v4.1", "goal_model_only": "goal", "p1a_2_blend": "blend"}
    confusions = result["confusions"]
    for split in ("validation", "test"):
        for variant, label in variant_map.items():
            subset = confusions[(confusions["split"] == split) & (confusions["variant"] == variant)]
            lines.extend([f"### {split} — {label}", "", "| Real \\ Predicho | home_win | draw | away_win |", "|---|---:|---:|---:|"])
            for actual in LABELS:
                values = subset[subset["actual"] == actual].set_index("predicted")["matches"].to_dict()
                lines.append(f"| {actual} | {values.get('home_win', 0)} | {values.get('draw', 0)} | {values.get('away_win', 0)} |")
            lines.append("")

    lines.extend(["## Histograma y calibración de P(draw)", "", "| Split | Variante | Bin | N | P(draw) media | Draw observado | Gap |", "|---|---|---|---:|---:|---:|---:|"])
    bins = result["bins"]
    for row in bins[bins["variant"].isin(variant_map)].to_dict("records"):
        lines.append(f"| {row['split']} | {variant_map[row['variant']]} | {row['bin']} | {row['matches']} | {row['avg_prob_draw']:.4f} | {row['observed_draw_rate']:.4f} | {row['calibration_gap']:.4f} |")

    lines.extend(["", "## Segmentos", "", "| Split | Variante | Dimensión | Segmento | N | P(draw) | Recall draw | F1 draw |", "|---|---|---|---|---:|---:|---:|---:|"])
    segments = result["segments"]
    for row in segments[segments["variant"].isin(variant_map)].to_dict("records"):
        lines.append(f"| {row['split']} | {variant_map[row['variant']]} | {row['dimension']} | {row['segment']} | {row['evaluated_matches']} | {row['avg_prob_draw']:.4f} | {row['draw_recall']:.4f} | {row['draw_f1_explicit']:.4f} |")

    disagreements = result["disagreements"]
    lost_draws = int(disagreements["actual_is_draw"].sum()) if not disagreements.empty else 0
    lines.extend(["", "## Desacuerdos relevantes", "", f"Se identificaron {len(disagreements)} partidos (máximo reportado: 500) donde v4.1 predijo empate y P1A.2 dejó de hacerlo; {lost_draws} terminaron realmente en empate. El detalle está en `{DISAGREEMENTS_CSV.relative_to(PROJECT_ROOT).as_posix()}`.", "", "El problema no es una masa draw media catastrófica: es un problema de ranking de clase. Mezclar 60% de un Poisson con Draw F1≈0 empuja draw por debajo del máximo incluso cuando v4.1 lo detectaba."])
    return "\n".join(lines) + "\n"


def render_comparison(result: dict[str, Any]) -> str:
    metrics = result["metrics"]
    lines = ["# P1A.3 — comparación de calibradores de empate", "", f"Familia seleccionada solo en validation: `{result['selected_family']}` con `{result['selected_params']}`. Dentro del conjunto factible se maximiza Draw F1; Log Loss, Brier y ECE resuelven empates. Test sólo se usa después para promotion gates.", "", "## Ganador por familia en validation", "", "| Familia | Parámetros | Factible | Draw F1 | Log Loss | Brier | ECE |", "|---|---|---|---:|---:|---:|---:|"]
    for family, winner in result["family_winners"].items():
        validation = winner["validation"]
        lines.append(f"| {family} | `{winner['params']}` | {'sí' if winner['feasible'] else 'no'} | {validation['draw_f1_explicit']:.4f} | {validation['log_loss']:.4f} | {validation['brier_score']:.4f} | {validation['ece']:.4f} |")
    lines.extend(["", "El CSV `draw_calibration_grid.csv` conserva todos los puntos del grid, no sólo estos representantes.", "", "## Métricas validation/test", "", "| Variante | Split | Log Loss | Brier | RPS | ECE | Accuracy | Balanced | Draw precision | Draw recall | Draw F1 | P(draw) |", "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"])
    for row in metrics.to_dict("records"):
        lines.append(f"| {row['variant']} | {row['split']} | {row['log_loss']:.4f} | {row['brier_score']:.4f} | {row['ranked_probability_score']:.4f} | {row['ece']:.4f} | {row['accuracy']:.4f} | {row['balanced_accuracy']:.4f} | {row['draw_precision']:.4f} | {row['draw_recall']:.4f} | {row['draw_f1_explicit']:.4f} | {row['avg_prob_draw']:.4f} |")
    lines.extend(["", "## Métricas del goal model", "", "Las calibraciones 1X2 no reentrenan lambdas ni scorelines; por eso Goal LL y RMSE son invariantes entre variantes.", "", "| Split | Goal LL / partido | Goal RMSE |", "|---|---:|---:|"])
    for row in metrics[metrics["variant"] == "goal_model_only"].to_dict("records"):
        lines.append(f"| {row['split']} | {row['goal_log_likelihood_per_match']:.4f} | {row['goal_rmse']:.4f} |")
    lines.extend(["", f"Recomendación arquitectónica: **{result['recommendation']}**."])
    return "\n".join(lines) + "\n"


def render_promotion(result: dict[str, Any]) -> str:
    promotion = result["promotion"]
    lines = ["# P1A.3 — promotion decision draw-calibrated", "", f"## {promotion['decision']}", "", f"Calibrador: `{result['selected_family']}` `{result['selected_params']}`.", "", "| Gate | Resultado |", "|---|---|"]
    for key, value in promotion["checks"].items():
        lines.append(f"| {key} | {'PASS' if value else 'FAIL'} |")
    lines.extend(["", f"Recomendación: `{result['recommendation']}`.", "", "Producción permanece v4.1 + Poisson v3.1. Ningún usuario queda activado desde P1A.3."])
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    main()
