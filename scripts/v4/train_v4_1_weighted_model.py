"""Train the v4.1 weighted softmax candidate.

V4.1 keeps the v4 feature set intact and changes only the optimization
objective: class-weighted cross entropy followed by validation temperature
scaling. The goal is to reduce home-win argmax bias and restore draw recall
without accepting a material calibration regression.
"""

from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from common import DIAGNOSTICS_V4_DIR, probability_metrics, rel, write_csv, write_metadata  # noqa: E402
from train_v4_candidate_model import (  # noqa: E402
    FEATURE_STORE_PATH,
    LABELS,
    build_dataset,
    predict_proba,
    softmax,
    split_temporally,
    standardization_stats,
    weights_frame,
)

MODEL_NAME = "v4_1_weighted_softmax_elo_form"
METRICS_PATH = DIAGNOSTICS_V4_DIR / "v4_1_weighted_softmax_metrics.csv"
WEIGHTS_PATH = DIAGNOSTICS_V4_DIR / "v4_1_weighted_softmax_weights.csv"
PREDICTIONS_PATH = DIAGNOSTICS_V4_DIR / "v4_1_weighted_softmax_predictions.csv"
CLASS_METRICS_PATH = DIAGNOSTICS_V4_DIR / "v4_1_weighted_softmax_class_metrics.csv"
VENUE_AUDIT_PATH = DIAGNOSTICS_V4_DIR / "v4_1_weighted_softmax_venue_audit.csv"
ACCEPTANCE_PATH = DIAGNOSTICS_V4_DIR / "v4_1_weighted_softmax_acceptance.csv"

DEFAULT_CLASS_WEIGHTS = {
    "home_win": 0.82,
    "draw": 1.55,
    "away_win": 1.10,
}

ACCEPTANCE_TARGETS = {
    "validation_non_neutral_hw_argmax_max": 0.58,
    "validation_draw_f1_min": 0.22,
    "validation_ece_max": 0.030,
}


def main() -> None:
    parser = argparse.ArgumentParser(description="Train v4.1 weighted softmax model candidate.")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--epochs", type=int, default=700)
    parser.add_argument("--learning-rate", type=float, default=0.08)
    parser.add_argument("--l2", type=float, default=0.01)
    parser.add_argument("--home-win-weight", type=float, default=DEFAULT_CLASS_WEIGHTS["home_win"])
    parser.add_argument("--draw-weight", type=float, default=DEFAULT_CLASS_WEIGHTS["draw"])
    parser.add_argument("--away-win-weight", type=float, default=DEFAULT_CLASS_WEIGHTS["away_win"])
    args = parser.parse_args()

    class_weights = {
        "home_win": float(args.home_win_weight),
        "draw": float(args.draw_weight),
        "away_win": float(args.away_win_weight),
    }

    if args.dry_run:
        print(
            {
                "dry_run": True,
                "input": rel(FEATURE_STORE_PATH),
                "outputs": [
                    rel(METRICS_PATH),
                    rel(WEIGHTS_PATH),
                    rel(PREDICTIONS_PATH),
                    rel(CLASS_METRICS_PATH),
                    rel(VENUE_AUDIT_PATH),
                    rel(ACCEPTANCE_PATH),
                ],
                "class_weights": class_weights,
            }
        )
        return

    df = pd.read_csv(FEATURE_STORE_PATH, low_memory=False)
    dataset = build_dataset(df)
    splits = split_temporally(dataset)
    model = train_weighted_softmax(
        splits["train"]["x"],
        splits["train"]["y"],
        epochs=args.epochs,
        learning_rate=args.learning_rate,
        l2=args.l2,
        class_weights=class_weights,
    )
    train_stats = standardization_stats(splits["train"]["raw_x"])
    best_temp = select_acceptance_temperature(model, splits["validation"])

    metrics_rows: list[dict[str, Any]] = []
    prediction_rows: list[dict[str, Any]] = []
    class_rows: list[dict[str, Any]] = []
    venue_rows: list[dict[str, Any]] = []

    for split_name, split in splits.items():
        temperature = best_temp if split_name != "train" else 1.0
        probs = predict_proba(model, split["x"], temperature=temperature)
        rows = prediction_rows_for_split(split_name, split, probs)
        metrics = probability_metrics(rows)
        metrics_rows.append(
            {
                "model": MODEL_NAME,
                "split": split_name,
                "temperature": temperature,
                **metrics,
                "class_weight_home_win": class_weights["home_win"],
                "class_weight_draw": class_weights["draw"],
                "class_weight_away_win": class_weights["away_win"],
                "leakage_safe_backtest": True,
                "production_candidate": False,
                "decision": "research_only_pending_acceptance",
            }
        )
        class_rows.extend(class_metric_rows(split_name, split["y"], probs))
        venue_rows.extend(venue_audit_rows(split_name, split, probs))
        if split_name in {"validation", "test"}:
            prediction_rows.extend(rows)

    acceptance_rows = acceptance_report(metrics_rows, venue_rows)
    accepted = all(row["passed"] for row in acceptance_rows)
    for row in metrics_rows:
        if row["split"] == "validation":
            row["production_candidate"] = accepted
            row["decision"] = "promotable" if accepted else "blocked_by_acceptance_thresholds"

    write_csv(pd.DataFrame(metrics_rows), METRICS_PATH, dry_run=args.dry_run)
    write_csv(weights_frame(model, dataset["feature_names"], train_stats), WEIGHTS_PATH, dry_run=args.dry_run)
    write_csv(pd.DataFrame(prediction_rows), PREDICTIONS_PATH, dry_run=args.dry_run)
    write_csv(pd.DataFrame(class_rows), CLASS_METRICS_PATH, dry_run=args.dry_run)
    write_csv(pd.DataFrame(venue_rows), VENUE_AUDIT_PATH, dry_run=args.dry_run)
    write_csv(pd.DataFrame(acceptance_rows), ACCEPTANCE_PATH, dry_run=args.dry_run)
    write_metadata(
        MODEL_NAME,
        METRICS_PATH,
        "match_feature_store_asof",
        rel(FEATURE_STORE_PATH),
        args.dry_run,
        len(metrics_rows),
        (
            "Class-weighted multinomial logistic candidate trained on the v4 temporal split "
            "and recalibrated with validation temperature scaling."
        ),
        extra={
            "epochs": args.epochs,
            "learning_rate": args.learning_rate,
            "l2": args.l2,
            "best_temperature": best_temp,
            "class_weights": class_weights,
            "acceptance_targets": ACCEPTANCE_TARGETS,
            "accepted": accepted,
        },
    )


def train_weighted_softmax(
    x: np.ndarray,
    y: np.ndarray,
    *,
    epochs: int,
    learning_rate: float,
    l2: float,
    class_weights: dict[str, float],
) -> np.ndarray:
    """Train a multinomial logistic model with weighted cross entropy."""
    weights = np.zeros((x.shape[1], len(LABELS)))
    y_onehot = np.eye(len(LABELS))[y]
    sample_weights = np.asarray([class_weights[LABELS[int(label)]] for label in y], dtype=float)
    normalizer = max(float(sample_weights.sum()), 1e-12)

    for _ in range(epochs):
        probs = softmax(x @ weights)
        residual = (probs - y_onehot) * sample_weights[:, None]
        grad = (x.T @ residual) / normalizer
        grad[1:] += l2 * weights[1:]
        weights -= learning_rate * grad
    return weights


def select_acceptance_temperature(weights: np.ndarray, validation_split: dict[str, Any]) -> float:
    """Select validation temperature with calibration guardrails.

    Classic temperature scaling minimizes validation log loss. For this model,
    the weighted objective makes that choice slightly overconfident in the
    argmax buckets. We first enforce the V4.1 ECE target, then pick the lowest
    validation log loss among calibrated candidates.
    """
    candidates = [0.60, 0.65, 0.70, 0.75, 0.80, 0.85, 0.90, 1.00, 1.10, 1.20, 1.35, 1.50, 1.75, 2.00]
    scored: list[dict[str, float]] = []
    for temperature in candidates:
        probs = predict_proba(weights, validation_split["x"], temperature=temperature)
        rows = prediction_rows_for_split("validation", validation_split, probs)
        metrics = probability_metrics(rows)
        scored.append(
            {
                "temperature": float(temperature),
                "log_loss": float(metrics["log_loss"]),
                "ece": float(metrics["ece"]),
            }
        )

    calibrated = [
        item
        for item in scored
        if item["ece"] <= ACCEPTANCE_TARGETS["validation_ece_max"]
    ]
    if calibrated:
        return min(calibrated, key=lambda item: (item["log_loss"], item["ece"]))["temperature"]
    return min(scored, key=lambda item: (item["ece"], item["log_loss"]))["temperature"]


def prediction_rows_for_split(
    split_name: str,
    split: dict[str, Any],
    probs: np.ndarray,
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    is_neutral_values = split["raw_x"][:, 5]
    for idx, item in enumerate(split["meta"]):
        rows.append(
            {
                "split": split_name,
                "match_date": item["match_date"],
                "home_team": item["home_team"],
                "away_team": item["away_team"],
                "actual_result": LABELS[int(split["y"][idx])],
                "is_neutral": bool(round(float(is_neutral_values[idx]))),
                "prob_home_win": round(float(probs[idx, 0]), 6),
                "prob_draw": round(float(probs[idx, 1]), 6),
                "prob_away_win": round(float(probs[idx, 2]), 6),
            }
        )
    return rows


def class_metric_rows(split_name: str, y: np.ndarray, probs: np.ndarray) -> list[dict[str, Any]]:
    predicted = probs.argmax(axis=1)
    rows: list[dict[str, Any]] = []
    for idx, label in enumerate(LABELS):
        actual_positive = y == idx
        predicted_positive = predicted == idx
        tp = int((actual_positive & predicted_positive).sum())
        fp = int((~actual_positive & predicted_positive).sum())
        fn = int((actual_positive & ~predicted_positive).sum())
        support = int(actual_positive.sum())
        precision = tp / (tp + fp) if tp + fp else 0.0
        recall = tp / (tp + fn) if tp + fn else 0.0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        rows.append(
            {
                "model": MODEL_NAME,
                "split": split_name,
                "class": label,
                "support": support,
                "predicted_count": int(predicted_positive.sum()),
                "precision": round(precision, 6),
                "recall": round(recall, 6),
                "f1": round(f1, 6),
            }
        )
    return rows


def venue_audit_rows(split_name: str, split: dict[str, Any], probs: np.ndarray) -> list[dict[str, Any]]:
    predicted = probs.argmax(axis=1)
    is_neutral = np.rint(split["raw_x"][:, 5]).astype(int) == 1
    rows: list[dict[str, Any]] = []
    for venue_group, mask in (
        ("neutral", is_neutral),
        ("non_neutral", ~is_neutral),
    ):
        n = int(mask.sum())
        if n == 0:
            continue
        y = split["y"][mask]
        pred = predicted[mask]
        venue_probs = probs[mask]
        rows.append(
            {
                "model": MODEL_NAME,
                "split": split_name,
                "venue_group": venue_group,
                "evaluated_matches": n,
                "actual_home_win_rate": round(float((y == 0).mean()), 6),
                "actual_draw_rate": round(float((y == 1).mean()), 6),
                "actual_away_win_rate": round(float((y == 2).mean()), 6),
                "predicted_home_win_argmax_rate": round(float((pred == 0).mean()), 6),
                "predicted_draw_argmax_rate": round(float((pred == 1).mean()), 6),
                "predicted_away_win_argmax_rate": round(float((pred == 2).mean()), 6),
                "avg_prob_home_win": round(float(venue_probs[:, 0].mean()), 6),
                "avg_prob_draw": round(float(venue_probs[:, 1].mean()), 6),
                "avg_prob_away_win": round(float(venue_probs[:, 2].mean()), 6),
            }
        )
    return rows


def acceptance_report(
    metrics_rows: list[dict[str, Any]],
    venue_rows: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    validation_metrics = next(row for row in metrics_rows if row["split"] == "validation")
    validation_non_neutral = next(
        row
        for row in venue_rows
        if row["split"] == "validation" and row["venue_group"] == "non_neutral"
    )
    checks = [
        (
            "validation_non_neutral_hw_argmax",
            validation_non_neutral["predicted_home_win_argmax_rate"],
            "<=",
            ACCEPTANCE_TARGETS["validation_non_neutral_hw_argmax_max"],
        ),
        (
            "validation_draw_f1",
            validation_metrics["draw_f1"],
            ">=",
            ACCEPTANCE_TARGETS["validation_draw_f1_min"],
        ),
        (
            "validation_ece",
            validation_metrics["ece"],
            "<=",
            ACCEPTANCE_TARGETS["validation_ece_max"],
        ),
    ]
    rows = []
    for name, value, operator, target in checks:
        if operator == "<=":
            passed = value <= target
        elif operator == ">=":
            passed = value >= target
        else:
            raise ValueError(f"Unsupported operator: {operator}")
        rows.append(
            {
                "model": MODEL_NAME,
                "check": name,
                "value": round(float(value), 6),
                "operator": operator,
                "target": target,
                "passed": bool(passed),
            }
        )
    return rows


if __name__ == "__main__":
    main()
