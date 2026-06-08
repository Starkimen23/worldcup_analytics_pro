"""Train a v4 multinomial logistic research candidate with temporal splits."""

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

from common import DIAGNOSTICS_V4_DIR, PROCESSED_V4_DIR, probability_metrics, rel, safe_float, write_csv, write_metadata  # noqa: E402

FEATURE_STORE_PATH = PROCESSED_V4_DIR / "match_feature_store_asof.csv"
METRICS_PATH = DIAGNOSTICS_V4_DIR / "v4_trained_softmax_metrics.csv"
WEIGHTS_PATH = DIAGNOSTICS_V4_DIR / "v4_trained_softmax_weights.csv"
PREDICTIONS_PATH = DIAGNOSTICS_V4_DIR / "v4_trained_softmax_predictions.csv"
LABELS = ["home_win", "draw", "away_win"]


def main() -> None:
    parser = argparse.ArgumentParser(description="Train v4 softmax model candidate.")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--source", default="match_feature_store_asof", choices=["match_feature_store_asof"])
    parser.add_argument("--epochs", type=int, default=700)
    parser.add_argument("--learning-rate", type=float, default=0.08)
    parser.add_argument("--l2", type=float, default=0.01)
    args = parser.parse_args()

    if args.dry_run:
        print({"dry_run": True, "input": rel(FEATURE_STORE_PATH), "outputs": [rel(METRICS_PATH), rel(WEIGHTS_PATH), rel(PREDICTIONS_PATH)]})
        return
    df = pd.read_csv(FEATURE_STORE_PATH, low_memory=False)
    dataset = build_dataset(df)
    splits = split_temporally(dataset)
    model = train_softmax(splits["train"]["x"], splits["train"]["y"], args.epochs, args.learning_rate, args.l2)
    train_stats = standardization_stats(splits["train"]["raw_x"])
    metrics_rows = []
    prediction_rows = []
    best_temp = select_temperature(model, splits["validation"]["x"], splits["validation"]["y"])
    for name, split in splits.items():
        probs = predict_proba(model, split["x"], temperature=best_temp if name != "train" else 1.0)
        rows = prediction_metric_rows(split["meta"], split["y"], probs)
        metrics = probability_metrics(rows)
        metrics_rows.append(
            {
                "model": "v4_trained_softmax_elo_form",
                "split": name,
                "temperature": best_temp if name != "train" else 1.0,
                **metrics,
                "leakage_safe_backtest": True,
                "production_candidate": False,
                "decision": "research_only_not_promoted",
            }
        )
        if name in {"validation", "test"}:
            prediction_rows.extend(rows)
    weights = weights_frame(model, dataset["feature_names"], train_stats)
    write_csv(pd.DataFrame(metrics_rows), METRICS_PATH)
    write_csv(weights, WEIGHTS_PATH)
    write_csv(pd.DataFrame(prediction_rows), PREDICTIONS_PATH)
    write_metadata(
        "v4_trained_softmax_elo_form",
        METRICS_PATH,
        args.source,
        rel(FEATURE_STORE_PATH),
        False,
        len(metrics_rows),
        "Regularized multinomial logistic model trained on temporal split; calibrated by validation temperature only.",
        extra={"epochs": args.epochs, "learning_rate": args.learning_rate, "l2": args.l2, "best_temperature": best_temp},
    )


def build_dataset(df: pd.DataFrame) -> dict[str, Any]:
    frame = df.copy()
    frame["match_date_parsed"] = pd.to_datetime(frame["match_date"], errors="coerce")
    frame = frame.dropna(subset=["match_date_parsed"])
    rows = []
    for row in frame.to_dict("records"):
        result = str(row.get("result"))
        if result not in LABELS:
            continue
        days_home = safe_float(row.get("days_since_last_match_home"), 30.0)
        days_away = safe_float(row.get("days_since_last_match_away"), 30.0)
        importance = str(row.get("match_importance", "other"))
        rows.append(
            {
                "match_date": row["match_date"],
                "home_team": row["home_team"],
                "away_team": row["away_team"],
                "year": int(row["match_date_parsed"].year),
                "label": LABELS.index(result),
                "actual_result": result,
                "elo_diff": safe_float(row.get("elo_diff_pre")) / 400.0,
                "form_points_diff": (safe_float(row.get("last_10_points_home")) - safe_float(row.get("last_10_points_away"))) / 30.0,
                "form_goal_diff": (safe_float(row.get("goal_diff_last_10_home")) - safe_float(row.get("goal_diff_last_10_away"))) / 30.0,
                "opponent_elo_diff": (safe_float(row.get("average_opponent_elo_last_10_home"), 1500.0) - safe_float(row.get("average_opponent_elo_last_10_away"), 1500.0)) / 400.0,
                "rest_diff": (math.log1p(max(days_home, 0.0)) - math.log1p(max(days_away, 0.0))) / 4.0,
                "is_neutral": 1.0 if str(row.get("neutral")).casefold() == "true" else 0.0,
                "is_friendly": 1.0 if importance == "friendly" else 0.0,
                "is_qualifier": 1.0 if importance == "qualifier" else 0.0,
                "is_major_tournament": 1.0 if importance == "major_tournament" else 0.0,
            }
        )
    clean = pd.DataFrame(rows).sort_values("match_date").reset_index(drop=True)
    feature_names = [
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
    return {"frame": clean, "feature_names": feature_names}


def split_temporally(dataset: dict[str, Any]) -> dict[str, dict[str, Any]]:
    frame = dataset["frame"]
    feature_names = dataset["feature_names"]
    train = frame[frame["year"] < 2010].copy()
    validation = frame[(frame["year"] >= 2010) & (frame["year"] < 2018)].copy()
    test = frame[frame["year"] >= 2018].copy()
    if train.empty or validation.empty or test.empty:
        n = len(frame)
        train = frame.iloc[: int(n * 0.70)].copy()
        validation = frame.iloc[int(n * 0.70) : int(n * 0.85)].copy()
        test = frame.iloc[int(n * 0.85) :].copy()
    mean = train[feature_names].mean()
    std = train[feature_names].std().replace(0, 1.0).fillna(1.0)
    output = {}
    for name, split in (("train", train), ("validation", validation), ("test", test)):
        raw_x = split[feature_names].fillna(0.0).to_numpy(dtype=float)
        x = ((split[feature_names].fillna(0.0) - mean) / std).to_numpy(dtype=float)
        x = np.concatenate([np.ones((len(x), 1)), x], axis=1)
        output[name] = {
            "x": x,
            "raw_x": raw_x,
            "y": split["label"].to_numpy(dtype=int),
            "meta": split[["match_date", "home_team", "away_team", "actual_result"]].to_dict("records"),
        }
    return output


def train_softmax(x: np.ndarray, y: np.ndarray, epochs: int, learning_rate: float, l2: float) -> np.ndarray:
    weights = np.zeros((x.shape[1], len(LABELS)))
    y_onehot = np.eye(len(LABELS))[y]
    for _ in range(epochs):
        probs = softmax(x @ weights)
        grad = (x.T @ (probs - y_onehot)) / len(x)
        grad[1:] += l2 * weights[1:]
        weights -= learning_rate * grad
    return weights


def select_temperature(weights: np.ndarray, x: np.ndarray, y: np.ndarray) -> float:
    candidates = [0.70, 0.80, 0.90, 1.00, 1.10, 1.20, 1.35, 1.50, 1.75, 2.00]
    best = min(candidates, key=lambda temp: log_loss(y, predict_proba(weights, x, temperature=temp)))
    return float(best)


def predict_proba(weights: np.ndarray, x: np.ndarray, temperature: float = 1.0) -> np.ndarray:
    return softmax((x @ weights) / max(temperature, 1e-6))


def softmax(logits: np.ndarray) -> np.ndarray:
    shifted = logits - logits.max(axis=1, keepdims=True)
    exps = np.exp(shifted)
    return exps / exps.sum(axis=1, keepdims=True)


def log_loss(y: np.ndarray, probs: np.ndarray) -> float:
    return float(-np.log(np.maximum(probs[np.arange(len(y)), y], 1e-12)).mean())


def prediction_metric_rows(meta: list[dict[str, Any]], y: np.ndarray, probs: np.ndarray) -> list[dict[str, Any]]:
    rows = []
    for idx, item in enumerate(meta):
        rows.append(
            {
                "match_date": item["match_date"],
                "home_team": item["home_team"],
                "away_team": item["away_team"],
                "actual_result": LABELS[int(y[idx])],
                "prob_home_win": round(float(probs[idx, 0]), 6),
                "prob_draw": round(float(probs[idx, 1]), 6),
                "prob_away_win": round(float(probs[idx, 2]), 6),
            }
        )
    return rows


def standardization_stats(raw_x: np.ndarray) -> dict[str, Any]:
    return {"mean": raw_x.mean(axis=0).tolist(), "std": raw_x.std(axis=0).tolist()}


def weights_frame(weights: np.ndarray, feature_names: list[str], stats: dict[str, Any]) -> pd.DataFrame:
    rows = [{"feature": "intercept", **{label: weights[0, idx] for idx, label in enumerate(LABELS)}, "train_mean": "", "train_std": ""}]
    for idx, feature in enumerate(feature_names, start=1):
        rows.append(
            {
                "feature": feature,
                **{label: weights[idx, label_idx] for label_idx, label in enumerate(LABELS)},
                "train_mean": stats["mean"][idx - 1],
                "train_std": stats["std"][idx - 1],
            }
        )
    return pd.DataFrame(rows)


if __name__ == "__main__":
    main()
