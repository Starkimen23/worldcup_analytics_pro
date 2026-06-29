"""Train an offline XGBoost 1X2 shadow challenger for v4.1.

This script is diagnostic-only research. It does not touch production
endpoints, does not call /predict/match, does not use odds as features, and
does not automate betting decisions.
"""

from __future__ import annotations

import argparse
import json
import math
import pickle
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import xgboost as xgb

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from scripts.v4.common import md_table  # noqa: E402
from scripts.v4.train_v4_candidate_model import (  # noqa: E402
    FEATURE_STORE_PATH as V4_FEATURE_STORE_PATH,
    LABELS,
    build_dataset,
)

MODEL_NAME = "xgboost_1x2_challenger"
MODEL_PATH = PROJECT_ROOT / "models" / "xgboost" / "xgb_1x2_challenger.pkl"
METADATA_PATH = PROJECT_ROOT / "models" / "xgboost" / "xgb_1x2_challenger_metadata.json"
REPORT_PATH = PROJECT_ROOT / "reports" / "xgboost_1x2_challenger_report.md"
METRICS_PATH = PROJECT_ROOT / "data" / "processed" / "backtests" / "xgboost_1x2_challenger_metrics.csv"
PREDICTIONS_PATH = (
    PROJECT_ROOT / "data" / "processed" / "backtests" / "xgboost_1x2_challenger_predictions.csv"
)
V4_1_PREDICTIONS_PATH = (
    PROJECT_ROOT / "data" / "processed" / "v4" / "diagnostics" / "v4_1_weighted_softmax_predictions.csv"
)
V4_1_METRICS_PATH = (
    PROJECT_ROOT / "data" / "processed" / "v4" / "diagnostics" / "v4_1_weighted_softmax_metrics.csv"
)

FEATURE_NAMES = [
    "elo_diff",
    "form_points_diff",
    "form_goal_diff",
    "opponent_elo_diff",
    "rest_diff",
    "is_neutral",
    "is_friendly",
    "is_qualifier",
    "is_major_tournament",
]
FORBIDDEN_FEATURE_TOKENS = (
    "odds",
    "bookmaker",
    "market_prob",
    "market_price",
    "price",
    "opening",
    "closing",
    "result",
    "score",
    "y_true",
)
PROBABILITY_COLUMNS = ["prob_home_win", "prob_draw", "prob_away_win"]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Train XGBoost 1X2 shadow challenger.")
    parser.add_argument("--feature-store", default=str(V4_FEATURE_STORE_PATH))
    parser.add_argument("--model-output", default=str(MODEL_PATH))
    parser.add_argument("--metadata-output", default=str(METADATA_PATH))
    parser.add_argument("--metrics-output", default=str(METRICS_PATH))
    parser.add_argument("--report-output", default=str(REPORT_PATH))
    parser.add_argument("--predictions-output", default=str(PREDICTIONS_PATH))
    parser.add_argument("--num-boost-round", type=int, default=240)
    parser.add_argument("--early-stopping-rounds", type=int, default=30)
    parser.add_argument("--seed", type=int, default=20260628)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    outputs = train_challenger(
        feature_store_path=_resolve(args.feature_store),
        num_boost_round=args.num_boost_round,
        early_stopping_rounds=args.early_stopping_rounds,
        seed=args.seed,
    )
    write_outputs(
        outputs,
        model_output=_resolve(args.model_output),
        metadata_output=_resolve(args.metadata_output),
        metrics_output=_resolve(args.metrics_output),
        report_output=_resolve(args.report_output),
        predictions_output=_resolve(args.predictions_output),
    )
    conclusion = outputs["conclusion"]
    print(f"written: {_resolve(args.model_output)}")
    print(f"written: {_resolve(args.metadata_output)}")
    print(f"written: {_resolve(args.metrics_output)}")
    print(f"written: {_resolve(args.report_output)}")
    print(f"xgb_better_than_v4_1={conclusion['xgb_better_than_v4_1']}")
    print(f"xgb_shadow_approved={conclusion['xgb_shadow_approved']}")
    print("promote_to_production=false")
    print("diagnostic_only=true")
    return 0


def train_challenger(
    *,
    feature_store_path: Path,
    num_boost_round: int = 240,
    early_stopping_rounds: int = 30,
    seed: int = 20260628,
) -> dict[str, Any]:
    source = pd.read_csv(feature_store_path, low_memory=False)
    dataset = build_dataset(source)
    feature_names = list(dataset["feature_names"])
    assert_no_forbidden_features(feature_names)
    if feature_names != FEATURE_NAMES:
        raise ValueError(f"Unexpected v4.1 feature set: {feature_names}")

    splits = make_temporal_splits(dataset["frame"], feature_names)
    class_weights = compute_class_weights(splits["train"]["y"])
    sample_weights = np.asarray(
        [class_weights[LABELS[int(label)]] for label in splits["train"]["y"]],
        dtype=float,
    )
    params = {
        "objective": "multi:softprob",
        "num_class": len(LABELS),
        "eval_metric": "mlogloss",
        "eta": 0.045,
        "max_depth": 3,
        "min_child_weight": 8,
        "subsample": 0.82,
        "colsample_bytree": 0.90,
        "lambda": 2.0,
        "alpha": 0.12,
        "tree_method": "hist",
        "seed": int(seed),
        "verbosity": 0,
    }
    dtrain = make_dmatrix(splits["train"], feature_names, weight=sample_weights)
    dval = make_dmatrix(splits["validation"], feature_names)
    booster = xgb.train(
        params,
        dtrain,
        num_boost_round=int(num_boost_round),
        evals=[(dtrain, "train"), (dval, "validation")],
        early_stopping_rounds=int(early_stopping_rounds),
        verbose_eval=False,
    )

    raw_validation_probs = predict_raw(booster, splits["validation"], feature_names)
    temperature, temperature_grid = select_temperature(
        splits["validation"]["y"],
        raw_validation_probs,
    )

    xgb_prediction_rows: list[dict[str, Any]] = []
    xgb_metric_rows: list[dict[str, Any]] = []
    for split_name, split in splits.items():
        raw_probs = predict_raw(booster, split, feature_names)
        calibrated_probs = apply_temperature(raw_probs, temperature if split_name != "train" else 1.0)
        rows = prediction_rows(split_name, split, calibrated_probs)
        xgb_prediction_rows.extend(rows)
        metrics = evaluate_probabilities(split["y"], calibrated_probs)
        xgb_metric_rows.append(
            {
                "model": MODEL_NAME,
                "split": split_name,
                "temperature": temperature if split_name != "train" else 1.0,
                **flat_metric_row(metrics),
                "leakage_safe_backtest": True,
                "diagnostic_only": True,
                "promote_to_production": False,
                "confusion_matrix_json": json.dumps(metrics["confusion_matrix"], sort_keys=True),
                "class_metrics_json": json.dumps(metrics["class_metrics"], sort_keys=True),
            }
        )

    v4_rows = load_v4_1_metric_rows()
    conclusion = build_conclusion(xgb_metric_rows, v4_rows)
    comparison = build_comparison_metrics_frame(xgb_metric_rows, v4_rows, conclusion)
    split_summary = split_summary_rows(splits)
    metadata = {
        "model_name": MODEL_NAME,
        "generated_at": now_utc(),
        "xgboost_version": xgb.__version__,
        "feature_store": rel(feature_store_path),
        "feature_names": feature_names,
        "forbidden_feature_tokens": FORBIDDEN_FEATURE_TOKENS,
        "split_policy": {
            "train": "year < 2010",
            "validation": "2010 <= year < 2018",
            "test": "year >= 2018",
        },
        "split_summary": split_summary,
        "class_weights": class_weights,
        "temperature_scaling": {
            "method": "temperature_scaling_grid_search_on_validation_log_loss",
            "temperature": temperature,
            "grid": temperature_grid,
        },
        "params": params,
        "best_iteration": int(getattr(booster, "best_iteration", num_boost_round - 1)),
        "best_score": float(getattr(booster, "best_score", math.nan)),
        "diagnostic_only": True,
        "promote_to_production": False,
        **conclusion,
    }
    report = render_report(comparison, split_summary, metadata, conclusion)
    artifact = {
        "model_name": MODEL_NAME,
        "booster": booster,
        "feature_names": feature_names,
        "labels": LABELS,
        "temperature": temperature,
        "class_weights": class_weights,
        "params": params,
        "split_policy": metadata["split_policy"],
        "diagnostic_only": True,
        "promote_to_production": False,
    }
    return {
        "artifact": artifact,
        "metadata": metadata,
        "metrics": comparison,
        "predictions": pd.DataFrame(xgb_prediction_rows),
        "report": report,
        "conclusion": conclusion,
    }


def make_temporal_splits(frame: pd.DataFrame, feature_names: list[str]) -> dict[str, dict[str, Any]]:
    clean = frame.copy()
    train = clean[clean["year"] < 2010].copy()
    validation = clean[(clean["year"] >= 2010) & (clean["year"] < 2018)].copy()
    test = clean[clean["year"] >= 2018].copy()
    splits = {"train": train, "validation": validation, "test": test}
    empty = [name for name, split in splits.items() if split.empty]
    if empty:
        raise ValueError(f"Temporal split produced empty split(s): {empty}")
    output: dict[str, dict[str, Any]] = {}
    for name, split in splits.items():
        x_values = split[feature_names].fillna(0.0).to_numpy(dtype=float)
        output[name] = {
            "x": x_values,
            "y": split["label"].to_numpy(dtype=int),
            "frame": split,
            "meta": split[["match_date", "home_team", "away_team", "actual_result"]].to_dict("records"),
            "min_year": int(split["year"].min()),
            "max_year": int(split["year"].max()),
        }
    return output


def assert_no_forbidden_features(feature_names: list[str]) -> None:
    offenders = []
    for feature in feature_names:
        lowered = feature.casefold()
        if any(token in lowered for token in FORBIDDEN_FEATURE_TOKENS):
            offenders.append(feature)
    if offenders:
        raise ValueError(f"Forbidden market/result feature(s) in XGBoost feature list: {offenders}")


def compute_class_weights(y: np.ndarray) -> dict[str, float]:
    counts = np.bincount(y.astype(int), minlength=len(LABELS))
    total = float(counts.sum())
    weights: dict[str, float] = {}
    for idx, label in enumerate(LABELS):
        weights[label] = round(total / (len(LABELS) * max(float(counts[idx]), 1.0)), 6)
    return weights


def make_dmatrix(
    split: dict[str, Any],
    feature_names: list[str],
    weight: np.ndarray | None = None,
) -> xgb.DMatrix:
    return xgb.DMatrix(
        split["x"],
        label=split["y"],
        weight=weight,
        feature_names=feature_names,
    )


def predict_raw(booster: xgb.Booster, split: dict[str, Any], feature_names: list[str]) -> np.ndarray:
    probs = booster.predict(make_dmatrix(split, feature_names))
    return normalize_probabilities(np.asarray(probs, dtype=float))


def normalize_probabilities(probs: np.ndarray) -> np.ndarray:
    clipped = np.clip(probs, 1e-12, 1.0)
    return clipped / clipped.sum(axis=1, keepdims=True)


def apply_temperature(probs: np.ndarray, temperature: float) -> np.ndarray:
    clipped = np.clip(probs, 1e-12, 1.0)
    logits = np.log(clipped)
    return softmax(logits / max(float(temperature), 1e-6))


def softmax(logits: np.ndarray) -> np.ndarray:
    shifted = logits - logits.max(axis=1, keepdims=True)
    exps = np.exp(shifted)
    return exps / exps.sum(axis=1, keepdims=True)


def select_temperature(y: np.ndarray, raw_probs: np.ndarray) -> tuple[float, list[dict[str, float]]]:
    candidates = [
        0.60,
        0.70,
        0.80,
        0.90,
        1.00,
        1.10,
        1.20,
        1.35,
        1.50,
        1.75,
        2.00,
        2.25,
        2.50,
        2.75,
        3.00,
    ]
    grid: list[dict[str, float]] = []
    for temperature in candidates:
        probs = apply_temperature(raw_probs, temperature)
        metrics = evaluate_probabilities(y, probs)
        grid.append(
            {
                "temperature": float(temperature),
                "log_loss": float(metrics["log_loss"]),
                "ece": float(metrics["ece"]),
                "abs_draw_calibration_gap": float(metrics["abs_draw_calibration_gap"]),
            }
        )
    best = min(grid, key=lambda row: (row["log_loss"], row["ece"], row["abs_draw_calibration_gap"]))
    return float(best["temperature"]), grid


def prediction_rows(split_name: str, split: dict[str, Any], probs: np.ndarray) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for idx, item in enumerate(split["meta"]):
        rows.append(
            {
                "model": MODEL_NAME,
                "split": split_name,
                "match_date": item["match_date"],
                "home_team": item["home_team"],
                "away_team": item["away_team"],
                "actual_result": LABELS[int(split["y"][idx])],
                "prob_home_win": round(float(probs[idx, 0]), 8),
                "prob_draw": round(float(probs[idx, 1]), 8),
                "prob_away_win": round(float(probs[idx, 2]), 8),
            }
        )
    return rows


def evaluate_probabilities(y: np.ndarray, probs: np.ndarray) -> dict[str, Any]:
    y = y.astype(int)
    probs = normalize_probabilities(probs)
    pred = probs.argmax(axis=1)
    eps = 1e-12
    actual_probs = probs[np.arange(len(y)), y]
    accuracy = float((pred == y).mean())
    recalls = []
    class_metrics: dict[str, dict[str, float | int]] = {}
    confusion = {
        actual: {predicted: 0 for predicted in LABELS}
        for actual in LABELS
    }
    for actual_idx, predicted_idx in zip(y, pred, strict=False):
        confusion[LABELS[int(actual_idx)]][LABELS[int(predicted_idx)]] += 1
    for idx, label in enumerate(LABELS):
        actual_positive = y == idx
        predicted_positive = pred == idx
        tp = int((actual_positive & predicted_positive).sum())
        fp = int((~actual_positive & predicted_positive).sum())
        fn = int((actual_positive & ~predicted_positive).sum())
        support = int(actual_positive.sum())
        precision = tp / (tp + fp) if tp + fp else 0.0
        recall = tp / (tp + fn) if tp + fn else 0.0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        if support:
            recalls.append(recall)
        class_metrics[label] = {
            "support": support,
            "predicted_count": int(predicted_positive.sum()),
            "precision": round(float(precision), 6),
            "recall": round(float(recall), 6),
            "f1": round(float(f1), 6),
        }
    y_onehot = np.eye(len(LABELS))[y]
    brier = float(np.mean(np.sum((probs - y_onehot) ** 2, axis=1)))
    draw_actual = (y == LABELS.index("draw")).astype(float)
    draw_brier = float(np.mean((probs[:, 1] - draw_actual) ** 2))
    draw_gap = float(probs[:, 1].mean() - draw_actual.mean())
    rps_values = []
    for idx in range(len(y)):
        rps = 0.0
        for class_idx in range(len(LABELS) - 1):
            predicted_cdf = float(probs[idx, : class_idx + 1].sum())
            actual_cdf = 1.0 if y[idx] <= class_idx else 0.0
            rps += (predicted_cdf - actual_cdf) ** 2
        rps_values.append(rps / (len(LABELS) - 1))
    return {
        "evaluated_matches": int(len(y)),
        "accuracy": round(accuracy, 6),
        "balanced_accuracy": round(float(np.mean(recalls)) if recalls else 0.0, 6),
        "log_loss": round(float(-np.log(np.maximum(actual_probs, eps)).mean()), 6),
        "brier_score": round(brier, 6),
        "ranked_probability_score": round(float(np.mean(rps_values)), 6),
        "ece": round(expected_calibration_error(y, probs), 6),
        "draw_f1": class_metrics["draw"]["f1"],
        "draw_brier": round(draw_brier, 6),
        "draw_calibration_gap": round(draw_gap, 6),
        "abs_draw_calibration_gap": round(abs(draw_gap), 6),
        "confusion_matrix": confusion,
        "class_metrics": class_metrics,
    }


def expected_calibration_error(y: np.ndarray, probs: np.ndarray, bins: int = 10) -> float:
    pred = probs.argmax(axis=1)
    confidence = probs[np.arange(len(y)), pred]
    correct = (pred == y).astype(float)
    ece = 0.0
    for bucket in range(bins):
        lower = bucket / bins
        upper = (bucket + 1) / bins
        if bucket == bins - 1:
            mask = (confidence >= lower) & (confidence <= upper)
        else:
            mask = (confidence >= lower) & (confidence < upper)
        if not mask.any():
            continue
        ece += float(mask.mean()) * abs(float(confidence[mask].mean()) - float(correct[mask].mean()))
    return ece


def flat_metric_row(metrics: dict[str, Any]) -> dict[str, Any]:
    return {
        key: value
        for key, value in metrics.items()
        if key not in {"confusion_matrix", "class_metrics"}
    }


def load_v4_1_metric_rows() -> list[dict[str, Any]]:
    if not V4_1_PREDICTIONS_PATH.exists():
        return []
    predictions = pd.read_csv(V4_1_PREDICTIONS_PATH, low_memory=False)
    temperature_by_split: dict[str, float] = {}
    if V4_1_METRICS_PATH.exists():
        metrics = pd.read_csv(V4_1_METRICS_PATH)
        for row in metrics.to_dict("records"):
            temperature_by_split[str(row.get("split"))] = float(row.get("temperature", 1.0))
    rows: list[dict[str, Any]] = []
    for split_name, group in predictions.groupby("split", sort=False):
        if split_name not in {"validation", "test"}:
            continue
        y = group["actual_result"].map({label: idx for idx, label in enumerate(LABELS)}).to_numpy(dtype=int)
        probs = group[PROBABILITY_COLUMNS].to_numpy(dtype=float)
        metrics = evaluate_probabilities(y, probs)
        rows.append(
            {
                "model": "v4_1_weighted_softmax_elo_form",
                "split": split_name,
                "temperature": temperature_by_split.get(str(split_name), math.nan),
                **flat_metric_row(metrics),
                "leakage_safe_backtest": True,
                "diagnostic_only": True,
                "promote_to_production": False,
                "confusion_matrix_json": json.dumps(metrics["confusion_matrix"], sort_keys=True),
                "class_metrics_json": json.dumps(metrics["class_metrics"], sort_keys=True),
            }
        )
    return rows


def build_conclusion(
    xgb_rows: list[dict[str, Any]],
    v4_rows: list[dict[str, Any]],
) -> dict[str, Any]:
    xgb_test = _metric_row(xgb_rows, MODEL_NAME, "test")
    v4_test = _metric_row(v4_rows, "v4_1_weighted_softmax_elo_form", "test")
    if not xgb_test or not v4_test:
        return {
            "xgb_better_than_v4_1": False,
            "xgb_shadow_approved": False,
            "promote_to_shadow": False,
            "promote_to_production": False,
            "reason": "Missing validation/test comparison rows.",
        }
    better_log_loss = xgb_test["log_loss"] < v4_test["log_loss"]
    similar_ece = xgb_test["ece"] <= v4_test["ece"] + 0.005
    lower_draw_gap = xgb_test["abs_draw_calibration_gap"] < v4_test["abs_draw_calibration_gap"]
    draw_f1_ok = xgb_test["draw_f1"] >= v4_test["draw_f1"] - 0.03
    approved = bool(better_log_loss and similar_ece and lower_draw_gap and draw_f1_ok)
    checks = {
        "better_log_loss_test": better_log_loss,
        "better_or_similar_ece_test": similar_ece,
        "lower_draw_calibration_gap_test": lower_draw_gap,
        "draw_f1_not_strongly_worse_test": draw_f1_ok,
    }
    if approved:
        reason = "XGBoost improves test log loss, keeps ECE similar, lowers draw gap, and preserves draw F1."
    else:
        failed = ", ".join(name for name, passed in checks.items() if not passed)
        reason = f"XGBoost is not clearly better than v4.1; failed checks: {failed}."
    return {
        "xgb_better_than_v4_1": approved,
        "xgb_shadow_approved": approved,
        "promote_to_shadow": approved,
        "promote_to_production": False,
        "reason": reason,
        **checks,
    }


def build_comparison_metrics_frame(
    xgb_rows: list[dict[str, Any]],
    v4_rows: list[dict[str, Any]],
    conclusion: dict[str, Any],
) -> pd.DataFrame:
    comparison_rows = []
    for row in [*v4_rows, *xgb_rows]:
        if row["split"] not in {"validation", "test"}:
            continue
        enriched = dict(row)
        enriched["xgb_better_than_v4_1"] = bool(conclusion["xgb_better_than_v4_1"])
        enriched["reason"] = conclusion["reason"]
        enriched["promote_to_shadow"] = bool(conclusion["promote_to_shadow"])
        enriched["promote_to_production"] = False
        comparison_rows.append(enriched)
    preferred = [
        "model",
        "split",
        "temperature",
        "evaluated_matches",
        "accuracy",
        "balanced_accuracy",
        "log_loss",
        "brier_score",
        "ranked_probability_score",
        "ece",
        "draw_f1",
        "draw_brier",
        "draw_calibration_gap",
        "abs_draw_calibration_gap",
        "xgb_better_than_v4_1",
        "reason",
        "promote_to_shadow",
        "promote_to_production",
        "diagnostic_only",
        "leakage_safe_backtest",
        "confusion_matrix_json",
        "class_metrics_json",
    ]
    frame = pd.DataFrame(comparison_rows)
    for column in preferred:
        if column not in frame.columns:
            frame[column] = pd.NA
    return frame[preferred]


def split_summary_rows(splits: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    rows = []
    for name, split in splits.items():
        rows.append(
            {
                "split": name,
                "rows": int(len(split["y"])),
                "min_year": int(split["min_year"]),
                "max_year": int(split["max_year"]),
                "class_counts": {
                    label: int((split["y"] == idx).sum())
                    for idx, label in enumerate(LABELS)
                },
            }
        )
    return rows


def render_report(
    metrics: pd.DataFrame,
    split_summary: list[dict[str, Any]],
    metadata: dict[str, Any],
    conclusion: dict[str, Any],
) -> str:
    metric_columns = [
        "model",
        "split",
        "accuracy",
        "balanced_accuracy",
        "log_loss",
        "brier_score",
        "ranked_probability_score",
        "ece",
        "draw_f1",
        "draw_brier",
        "draw_calibration_gap",
    ]
    metric_rows = [
        [row.get(column) for column in metric_columns]
        for row in _round_frame(metrics[metric_columns]).to_dict("records")
    ]
    split_rows = [
        [
            row["split"],
            row["rows"],
            row["min_year"],
            row["max_year"],
            json.dumps(row["class_counts"], sort_keys=True),
        ]
        for row in split_summary
    ]
    lines = [
        "# XGBoost 1X2 Shadow Challenger Report",
        "",
        f"generated_at: `{metadata['generated_at']}`",
        "",
        "## Decision",
        "",
        md_table(
            ["metric", "value"],
            [
                ["xgb_better_than_v4_1", conclusion["xgb_better_than_v4_1"]],
                ["xgb_shadow_approved", conclusion["xgb_shadow_approved"]],
                ["promote_to_shadow", conclusion["promote_to_shadow"]],
                ["promote_to_production", False],
                ["reason", conclusion["reason"]],
            ],
        ),
        "",
        "## Temporal Split",
        "",
        md_table(["split", "rows", "min_year", "max_year", "class_counts"], split_rows),
        "",
        "## Comparative Metrics",
        "",
        md_table(metric_columns, metric_rows),
        "",
        "## Guardrails",
        "",
        "- diagnostic_only: `true`",
        "- production endpoint touched: `false`",
        "- odds used as features: `false`",
        "- betting automation: `false`",
        "- calibration: validation temperature scaling",
        "",
        "## Artifacts",
        "",
        f"- model: `{rel(MODEL_PATH)}`",
        f"- metadata: `{rel(METADATA_PATH)}`",
        f"- metrics: `{rel(METRICS_PATH)}`",
        f"- validation/test predictions: `{rel(PREDICTIONS_PATH)}`",
    ]
    return "\n".join(lines) + "\n"


def write_outputs(
    outputs: dict[str, Any],
    *,
    model_output: Path,
    metadata_output: Path,
    metrics_output: Path,
    report_output: Path,
    predictions_output: Path,
) -> None:
    for path in (model_output, metadata_output, metrics_output, report_output, predictions_output):
        path.parent.mkdir(parents=True, exist_ok=True)
    with model_output.open("wb") as handle:
        pickle.dump(outputs["artifact"], handle)
    metadata_output.write_text(json.dumps(outputs["metadata"], indent=2, ensure_ascii=True), encoding="utf-8")
    outputs["metrics"].to_csv(metrics_output, index=False, encoding="utf-8")
    outputs["predictions"].to_csv(predictions_output, index=False, encoding="utf-8")
    report_output.write_text(outputs["report"], encoding="utf-8")


def _metric_row(rows: list[dict[str, Any]], model: str, split: str) -> dict[str, Any]:
    for row in rows:
        if row.get("model") == model and row.get("split") == split:
            return row
    return {}


def _round_frame(frame: pd.DataFrame) -> pd.DataFrame:
    output = frame.copy()
    for column in output.columns:
        if pd.api.types.is_numeric_dtype(output[column]):
            output[column] = output[column].round(6)
    return output


def now_utc() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def rel(path: Path) -> str:
    try:
        return path.relative_to(PROJECT_ROOT).as_posix()
    except ValueError:
        return path.as_posix()


def _resolve(path: str | Path) -> Path:
    candidate = Path(path)
    return candidate if candidate.is_absolute() else PROJECT_ROOT / candidate


if __name__ == "__main__":
    raise SystemExit(main())
