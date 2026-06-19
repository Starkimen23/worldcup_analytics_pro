"""Train, calibrate and compare the P1A.2 goal-model candidates.

No external data is used.  Parameters are fitted on train (<2010), calibration
is selected only on validation (2010-2017), and test (>=2018) is untouched
until final evaluation.
"""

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

from common import normalize_team, probability_metrics  # noqa: E402
from train_p1a_goal_model import (  # noqa: E402
    FEATURES,
    build_dataset,
    design_matrix,
    fit_poisson_irls,
    poisson_log_pmf,
    split_temporally,
)

FEATURE_STORE_PATH = PROJECT_ROOT / "data" / "processed" / "v4_2" / "match_feature_store_p1a_asof.csv"
GROUPS_PATH = PROJECT_ROOT / "data" / "external" / "fifa" / "world_cup_2026_groups_official.csv"
OUTPUT_DIR = PROJECT_ROOT / "data" / "processed" / "p1a_2"
MODEL_DIR = PROJECT_ROOT / "models" / "p1a_2"
REPORT_DIR = PROJECT_ROOT / "reports" / "p1a_2"
MODEL_PATH = MODEL_DIR / "goal_model_candidates.json"
REPORT_JSON = REPORT_DIR / "goal_model_candidates_comparison.json"
REPORT_MD = REPORT_DIR / "goal_model_candidates_comparison.md"
METRICS_PATH = OUTPUT_DIR / "goal_model_candidate_metrics.csv"
PREDICTIONS_PATH = OUTPUT_DIR / "goal_model_candidate_predictions.csv"
SEGMENTS_PATH = OUTPUT_DIR / "goal_model_segment_metrics.csv"
LOW_SCORE_PATH = OUTPUT_DIR / "goal_model_low_score_calibration.csv"

MODEL_NAMES = (
    "poisson_independent_v1",
    "poisson_regularized_v2",
    "poisson_calibrated_v3",
    "dixon_coles_v1",
)
LOW_SCORES = ((0, 0), (1, 0), (1, 1), (2, 1))


def main() -> None:
    parser = argparse.ArgumentParser(description="Train P1A.2 goal-model candidates.")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    if args.dry_run:
        print(
            {
                "dry_run": True,
                "input": FEATURE_STORE_PATH.relative_to(PROJECT_ROOT).as_posix(),
                "models": MODEL_NAMES,
                "outputs": [
                    MODEL_PATH.relative_to(PROJECT_ROOT).as_posix(),
                    REPORT_MD.relative_to(PROJECT_ROOT).as_posix(),
                    REPORT_JSON.relative_to(PROJECT_ROOT).as_posix(),
                ],
            }
        )
        return
    store = pd.read_csv(FEATURE_STORE_PATH, low_memory=False)
    result = train_goal_candidates(store)
    write_outputs(result)


def train_goal_candidates(store: pd.DataFrame) -> dict[str, Any]:
    dataset = build_dataset(store)
    splits = split_temporally(dataset)
    train = splits["train"]
    means = train[FEATURES].mean().to_numpy(dtype=float)
    stds = train[FEATURES].std(ddof=0).replace(0, 1.0).fillna(1.0).to_numpy(dtype=float)
    x_train = design_matrix(train, means, stds)
    y_home = train["home_score"].to_numpy(dtype=float)
    y_away = train["away_score"].to_numpy(dtype=float)
    global_home = float(y_home.mean())
    global_away = float(y_away.mean())

    fitted: dict[str, dict[str, Any]] = {}
    for name, l2, shrinkage, clip in (
        ("poisson_independent_v1", 0.08, 0.0, (0.05, 7.39)),
        ("poisson_regularized_v2", 0.50, 0.08, (0.20, 4.00)),
    ):
        fitted[name] = {
            "features": FEATURES,
            "means": means,
            "stds": stds,
            "beta_home": fit_poisson_irls(x_train, y_home, l2=l2, max_iterations=80),
            "beta_away": fit_poisson_irls(x_train, y_away, l2=l2, max_iterations=80),
            "l2": l2,
            "shrinkage": shrinkage,
            "lambda_min": clip[0],
            "lambda_max": clip[1],
            "global_home_mean": global_home,
            "global_away_mean": global_away,
            "calibration": {"goal_scale": 1.0, "draw_factor": 1.0, "low_score_factor": 1.0, "rho": 0.0},
        }

    regularized = fitted["poisson_regularized_v2"]
    calibrated = clone_model(regularized)
    calibrated["calibration"] = select_scoreline_calibration(splits["validation"], calibrated)
    fitted["poisson_calibrated_v3"] = calibrated

    dixon_coles = clone_model(regularized)
    dixon_coles["calibration"] = select_dixon_coles_calibration(splits["validation"], dixon_coles)
    fitted["dixon_coles_v1"] = dixon_coles

    metrics_rows: list[dict[str, Any]] = []
    prediction_frames: list[pd.DataFrame] = []
    low_score_rows: list[dict[str, Any]] = []
    segment_rows: list[dict[str, Any]] = []
    for name in MODEL_NAMES:
        model = fitted[name]
        for split_name, split in splits.items():
            predictions = predict_frame(split, model, name, split_name)
            metrics = evaluate_goal_predictions(predictions)
            metrics_rows.append({"model": name, "split": split_name, **metrics})
            low_score_rows.extend(low_score_calibration(predictions, name, split_name))
            if split_name in {"validation", "test"}:
                prediction_frames.append(predictions)
                segment_rows.extend(segment_metrics(predictions, split, name, split_name))

    metrics_frame = pd.DataFrame(metrics_rows)
    validation = metrics_frame[metrics_frame["split"] == "validation"].set_index("model")
    best_name = min(
        MODEL_NAMES,
        key=lambda name: (
            validation.loc[name, "scoreline_log_loss"],
            validation.loc[name, "log_loss"],
            validation.loc[name, "totals_calibration_error"],
            validation.loc[name, "ece"],
        ),
    )
    return {
        "dataset": dataset,
        "splits": splits,
        "models": fitted,
        "best_model": best_name,
        "metrics": metrics_frame,
        "predictions": pd.concat(prediction_frames, ignore_index=True),
        "low_score_calibration": pd.DataFrame(low_score_rows),
        "segments": pd.DataFrame(segment_rows),
    }


def clone_model(model: dict[str, Any]) -> dict[str, Any]:
    return {
        key: value.copy() if isinstance(value, dict) else value.copy() if isinstance(value, np.ndarray) else list(value) if isinstance(value, list) else value
        for key, value in model.items()
    }


def raw_lambdas(frame: pd.DataFrame, model: dict[str, Any]) -> tuple[np.ndarray, np.ndarray]:
    x = design_matrix(frame, model["means"], model["stds"])
    home = np.exp(np.clip(x @ model["beta_home"], -5.0, 3.5))
    away = np.exp(np.clip(x @ model["beta_away"], -5.0, 3.5))
    shrinkage = float(model["shrinkage"])
    home = (1.0 - shrinkage) * home + shrinkage * float(model["global_home_mean"])
    away = (1.0 - shrinkage) * away + shrinkage * float(model["global_away_mean"])
    scale = float(model["calibration"].get("goal_scale", 1.0))
    home = np.clip(home * scale, float(model["lambda_min"]), float(model["lambda_max"]))
    away = np.clip(away * scale, float(model["lambda_min"]), float(model["lambda_max"]))
    return home, away


def scoreline_matrix(
    lambda_home: float,
    lambda_away: float,
    *,
    draw_factor: float = 1.0,
    low_score_factor: float = 1.0,
    rho: float = 0.0,
    max_goals: int = 10,
) -> np.ndarray:
    home = np.array([math.exp(-lambda_home) * lambda_home**goal / math.factorial(goal) for goal in range(max_goals + 1)])
    away = np.array([math.exp(-lambda_away) * lambda_away**goal / math.factorial(goal) for goal in range(max_goals + 1)])
    matrix = np.outer(home, away)
    if draw_factor != 1.0:
        diagonal = np.diag_indices_from(matrix)
        matrix[diagonal] *= draw_factor
    if low_score_factor != 1.0:
        for home_goal, away_goal in LOW_SCORES:
            matrix[home_goal, away_goal] *= low_score_factor
    if rho != 0.0:
        adjustments = {
            (0, 0): 1.0 - lambda_home * lambda_away * rho,
            (0, 1): 1.0 + lambda_home * rho,
            (1, 0): 1.0 + lambda_away * rho,
            (1, 1): 1.0 - rho,
        }
        for cell, factor in adjustments.items():
            matrix[cell] *= max(float(factor), 0.05)
    total = float(matrix.sum())
    if not np.isfinite(total) or total <= 0:
        raise ValueError("Invalid scoreline matrix mass.")
    return matrix / total


def predict_frame(frame: pd.DataFrame, model: dict[str, Any], model_name: str, split: str) -> pd.DataFrame:
    lambdas_home, lambdas_away = raw_lambdas(frame, model)
    calibration = model["calibration"]
    rows: list[dict[str, Any]] = []
    for idx, (_, match) in enumerate(frame.iterrows()):
        matrix = scoreline_matrix(
            float(lambdas_home[idx]),
            float(lambdas_away[idx]),
            draw_factor=float(calibration.get("draw_factor", 1.0)),
            low_score_factor=float(calibration.get("low_score_factor", 1.0)),
            rho=float(calibration.get("rho", 0.0)),
        )
        flat_order = np.argsort(matrix.ravel())[::-1]
        actual_home = min(int(match["home_score"]), 10)
        actual_away = min(int(match["away_score"]), 10)
        actual_flat = actual_home * matrix.shape[1] + actual_away
        expected_home = float(sum(goal * matrix[goal, :].sum() for goal in range(matrix.shape[0])))
        expected_away = float(sum(goal * matrix[:, goal].sum() for goal in range(matrix.shape[1])))
        rows.append(
            {
                "model": model_name,
                "split": split,
                "match_id": int(match["match_id"]),
                "match_date": str(match["match_date"]),
                "home_team": str(match["home_team"]),
                "away_team": str(match["away_team"]),
                "home_score": int(match["home_score"]),
                "away_score": int(match["away_score"]),
                "actual_result": str(match["result"]),
                "lambda_home": float(lambdas_home[idx]),
                "lambda_away": float(lambdas_away[idx]),
                "expected_goals_home": expected_home,
                "expected_goals_away": expected_away,
                "prob_home_win": float(np.tril(matrix, -1).sum()),
                "prob_draw": float(np.trace(matrix)),
                "prob_away_win": float(np.triu(matrix, 1).sum()),
                "prob_over_2_5": float(sum(matrix[h, a] for h in range(11) for a in range(11) if h + a >= 3)),
                "actual_score_probability": float(matrix[actual_home, actual_away]) if int(match["home_score"]) <= 10 and int(match["away_score"]) <= 10 else 1e-12,
                "prob_0_0": float(matrix[0, 0]),
                "prob_1_0": float(matrix[1, 0]),
                "prob_1_1": float(matrix[1, 1]),
                "prob_2_1": float(matrix[2, 1]),
                "top1_scoreline_hit": int(actual_flat in flat_order[:1]),
                "top3_scoreline_hit": int(actual_flat in flat_order[:3]),
                "top5_scoreline_hit": int(actual_flat in flat_order[:5]),
                "matrix_sum": float(matrix.sum()),
            }
        )
    return pd.DataFrame(rows)


def evaluate_goal_predictions(predictions: pd.DataFrame) -> dict[str, Any]:
    rows = predictions.to_dict("records")
    probability = probability_metrics(rows)
    home_error = predictions["expected_goals_home"] - predictions["home_score"]
    away_error = predictions["expected_goals_away"] - predictions["away_score"]
    errors = pd.concat([home_error, away_error], ignore_index=True).to_numpy(dtype=float)
    independent_ll = [
        poisson_log_pmf(int(row.home_score), float(row.lambda_home)) + poisson_log_pmf(int(row.away_score), float(row.lambda_away))
        for row in predictions.itertuples(index=False)
    ]
    actual_over = (predictions["home_score"] + predictions["away_score"] >= 3).astype(float)
    total_brier = float(np.mean((predictions["prob_over_2_5"] - actual_over) ** 2))
    total_gap = binary_calibration_error(predictions["prob_over_2_5"].to_numpy(float), actual_over.to_numpy(float))
    return {
        **probability,
        "goal_log_likelihood_per_match": round(float(np.mean(independent_ll)), 6),
        "scoreline_log_loss": round(float(-np.log(np.maximum(predictions["actual_score_probability"], 1e-12)).mean()), 6),
        "goal_rmse": round(float(np.sqrt(np.mean(errors**2))), 6),
        "goal_mae": round(float(np.mean(np.abs(errors))), 6),
        "totals_over_2_5_brier": round(total_brier, 6),
        "totals_calibration_error": round(total_gap, 6),
        "top1_scoreline_accuracy": round(float(predictions["top1_scoreline_hit"].mean()), 6),
        "top3_scoreline_accuracy": round(float(predictions["top3_scoreline_hit"].mean()), 6),
        "top5_scoreline_accuracy": round(float(predictions["top5_scoreline_hit"].mean()), 6),
        "min_lambda": round(float(min(predictions["lambda_home"].min(), predictions["lambda_away"].min())), 6),
        "max_lambda": round(float(max(predictions["lambda_home"].max(), predictions["lambda_away"].max())), 6),
        "max_matrix_sum_error": float(np.max(np.abs(predictions["matrix_sum"] - 1.0))),
    }


def binary_calibration_error(probs: np.ndarray, actual: np.ndarray, bins: int = 10) -> float:
    result = 0.0
    for idx in range(bins):
        lower, upper = idx / bins, (idx + 1) / bins
        mask = (probs >= lower) & (probs < upper if idx < bins - 1 else probs <= upper)
        if mask.any():
            result += float(mask.mean()) * abs(float(probs[mask].mean()) - float(actual[mask].mean()))
    return result


def low_score_calibration(predictions: pd.DataFrame, model: str, split: str) -> list[dict[str, Any]]:
    output = []
    for home, away in LOW_SCORES:
        column = f"prob_{home}_{away}"
        observed = ((predictions["home_score"] == home) & (predictions["away_score"] == away)).astype(float)
        predicted = float(predictions[column].mean())
        rate = float(observed.mean())
        output.append({"model": model, "split": split, "scoreline": f"{home}-{away}", "matches": len(predictions), "avg_predicted_probability": predicted, "observed_rate": rate, "calibration_gap": abs(predicted - rate)})
    return output


def select_scoreline_calibration(validation: pd.DataFrame, model: dict[str, Any]) -> dict[str, float]:
    best: tuple[tuple[float, ...], dict[str, float]] | None = None
    for scale in (0.90, 0.95, 1.00, 1.05, 1.10):
        for draw in (0.90, 1.00, 1.10, 1.20):
            for low in (0.90, 1.00, 1.10):
                candidate = clone_model(model)
                candidate["calibration"] = {"goal_scale": scale, "draw_factor": draw, "low_score_factor": low, "rho": 0.0}
                metrics = evaluate_goal_predictions(predict_frame(validation, candidate, "calibration_search", "validation"))
                key = (metrics["scoreline_log_loss"], metrics["log_loss"], metrics["totals_calibration_error"], metrics["ece"])
                if best is None or key < best[0]:
                    best = (key, candidate["calibration"])
    assert best is not None
    return best[1]


def select_dixon_coles_calibration(validation: pd.DataFrame, model: dict[str, Any]) -> dict[str, float]:
    best: tuple[tuple[float, ...], dict[str, float]] | None = None
    for scale in (0.90, 0.95, 1.00, 1.05, 1.10):
        for rho in (-0.15, -0.10, -0.05, 0.0, 0.05):
            candidate = clone_model(model)
            candidate["calibration"] = {"goal_scale": scale, "draw_factor": 1.0, "low_score_factor": 1.0, "rho": rho}
            metrics = evaluate_goal_predictions(predict_frame(validation, candidate, "dc_search", "validation"))
            key = (metrics["scoreline_log_loss"], metrics["log_loss"], metrics["totals_calibration_error"], metrics["ece"])
            if best is None or key < best[0]:
                best = (key, candidate["calibration"])
    assert best is not None
    return best[1]


def segment_metrics(predictions: pd.DataFrame, source: pd.DataFrame, model: str, split: str) -> list[dict[str, Any]]:
    meta = source[["match_id", "match_importance", "neutral", "coverage_tier", "elo_diff_pre"]].copy()
    frame = predictions.merge(meta, on="match_id", how="left")
    frame["friendly_competitive"] = frame["match_importance"].map(lambda value: "friendly" if value == "friendly" else "competitive")
    frame["favorite_strength"] = pd.cut(frame["elo_diff_pre"].abs(), [-1, 100, 200, float("inf")], labels=["even", "moderate", "strong"])
    groups = pd.read_csv(GROUPS_PATH, low_memory=False) if GROUPS_PATH.exists() else pd.DataFrame()
    mapping = {normalize_team(row["team_name"]): row["confederation"] for row in groups.to_dict("records")} if not groups.empty else {}
    mapping["south korea"] = "AFC"
    frame["home_confederation"] = frame["home_team"].map(lambda value: mapping.get(normalize_team(value), "other"))
    dimensions = {
        "friendly_vs_competitive": "friendly_competitive",
        "match_importance": "match_importance",
        "neutral": "neutral",
        "favorite_strength": "favorite_strength",
        "coverage_tier": "coverage_tier",
        "home_confederation": "home_confederation",
    }
    output = []
    for dimension, column in dimensions.items():
        for segment, group in frame.groupby(column, dropna=False):
            metrics = evaluate_goal_predictions(group)
            output.append({"model": model, "split": split, "dimension": dimension, "segment": str(segment), **metrics})
    return output


def write_outputs(result: dict[str, Any]) -> None:
    for directory in (OUTPUT_DIR, MODEL_DIR, REPORT_DIR):
        directory.mkdir(parents=True, exist_ok=True)
    result["metrics"].to_csv(METRICS_PATH, index=False, encoding="utf-8")
    result["predictions"].to_csv(PREDICTIONS_PATH, index=False, encoding="utf-8")
    result["segments"].to_csv(SEGMENTS_PATH, index=False, encoding="utf-8")
    result["low_score_calibration"].to_csv(LOW_SCORE_PATH, index=False, encoding="utf-8")
    serialized_models = {name: serialize_model(model) for name, model in result["models"].items()}
    model_payload = {
        "schema_version": "p1a_2_goal_candidates_v1",
        "feature_set_version": "p1a_asof_v1",
        "training_split": "<2010",
        "calibration_split": "2010-2017",
        "test_split": ">=2018",
        "best_model": result["best_model"],
        "models": serialized_models,
        "default": False,
    }
    MODEL_PATH.write_text(json.dumps(model_payload, indent=2, ensure_ascii=False), encoding="utf-8")
    report_payload = {
        "best_model": result["best_model"],
        "metrics": result["metrics"].to_dict("records"),
        "calibration": {name: serialized_models[name]["calibration"] for name in MODEL_NAMES},
        "low_score_calibration": result["low_score_calibration"].to_dict("records"),
        "artifacts": {
            "model": MODEL_PATH.relative_to(PROJECT_ROOT).as_posix(),
            "predictions": PREDICTIONS_PATH.relative_to(PROJECT_ROOT).as_posix(),
            "segments": SEGMENTS_PATH.relative_to(PROJECT_ROOT).as_posix(),
        },
    }
    REPORT_JSON.write_text(json.dumps(report_payload, indent=2, ensure_ascii=False), encoding="utf-8")
    REPORT_MD.write_text(render_markdown(result), encoding="utf-8")
    for path in (MODEL_PATH, REPORT_JSON, REPORT_MD, METRICS_PATH, PREDICTIONS_PATH, SEGMENTS_PATH, LOW_SCORE_PATH):
        print(f"written: {path.relative_to(PROJECT_ROOT).as_posix()}")


def serialize_model(model: dict[str, Any]) -> dict[str, Any]:
    output = {}
    for key, value in model.items():
        output[key] = value.tolist() if isinstance(value, np.ndarray) else value
    return output


def render_markdown(result: dict[str, Any]) -> str:
    metrics = result["metrics"]
    lines = [
        "# P1A.2 — comparación de candidatos de goles",
        "",
        "Todos los modelos usan train `<2010`, calibración exclusivamente en validation `2010–2017` y evaluación final en test `>=2018`. No se utilizó data externa ni market snapshots.",
        "",
        "| Modelo | Split | N | Goal LL | Scoreline LL | RMSE | MAE | 1X2 LL | Brier | ECE | Totals cal. | Top-3 | λ min/max |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for row in metrics[metrics["split"].isin(["validation", "test"])].to_dict("records"):
        lines.append(
            f"| {row['model']} | {row['split']} | {row['evaluated_matches']} | {row['goal_log_likelihood_per_match']:.4f} | {row['scoreline_log_loss']:.4f} | {row['goal_rmse']:.4f} | {row['goal_mae']:.4f} | {row['log_loss']:.4f} | {row['brier_score']:.4f} | {row['ece']:.4f} | {row['totals_calibration_error']:.4f} | {row['top3_scoreline_accuracy']:.4f} | {row['min_lambda']:.2f}/{row['max_lambda']:.2f} |"
        )
    lines.extend(
        [
            "",
            "## Selección",
            "",
            f"Mejor variante elegida solo con validation: `{result['best_model']}`.",
            "",
            "`poisson_regularized_v2` aplica L2 más fuerte, shrinkage 8% a la media global y clipping λ=[0.20, 4.00]. `poisson_calibrated_v3` añade scale/draw/low-score elegidos en validation. `dixon_coles_v1` implementa la corrección clásica de cuatro celdas de baja anotación con rho validado.",
            "",
            "Ninguna variante se promueve desde este script; la decisión corresponde al gate 1X2G.",
        ]
    )
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    main()
