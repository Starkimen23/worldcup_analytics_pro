"""P1B.1 audit: XGBoost calibration and v4.1 blend.

This is an offline diagnostic audit. Calibrators are fit on the validation
split only, blends are selected by validation log loss only, and production is
never touched.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from pandas.errors import EmptyDataError
from scipy.optimize import minimize

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from scripts.models.train_xgboost_1x2_challenger import (  # noqa: E402
    LABELS,
    PROBABILITY_COLUMNS,
    apply_temperature,
    evaluate_probabilities,
    normalize_probabilities,
)
from scripts.reports.compare_v4_1_xgboost_worldcup_candidates import (  # noqa: E402
    build_market_index,
    lookup_market,
    normalize_outcome,
)
from scripts.v4.common import md_table  # noqa: E402

MODEL_NAME = "p1b_1_xgboost_calibration_blend_audit"
XGB_PREDICTIONS_PATH = (
    PROJECT_ROOT / "data" / "processed" / "backtests" / "xgboost_1x2_challenger_predictions.csv"
)
V4_PREDICTIONS_PATH = (
    PROJECT_ROOT / "data" / "processed" / "v4" / "diagnostics" / "v4_1_weighted_softmax_predictions.csv"
)
FUTURE_XGB_PREDICTIONS_PATH = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "predictions"
    / "xgboost_predictions_worldcup_odds_fixtures_asof.csv"
)
FUTURE_V4_PREDICTIONS_PATH = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "predictions"
    / "v4_1_predictions_worldcup_odds_fixtures_asof.csv"
)
STABILITY_PATH = (
    PROJECT_ROOT / "data" / "processed" / "backtests" / "worldcup_2026_candidate_stability_matrix.csv"
)
ODDS_PATH = PROJECT_ROOT / "data" / "processed" / "odds" / "worldcup_odds_feature_store_asof.csv"
METRICS_PATH = (
    PROJECT_ROOT / "data" / "processed" / "backtests" / "xgboost_calibration_blend_audit_metrics.csv"
)
BLEND_GRID_PATH = (
    PROJECT_ROOT / "data" / "processed" / "backtests" / "xgboost_calibration_blend_grid.csv"
)
CANDIDATE_AUDIT_PATH = (
    PROJECT_ROOT / "data" / "processed" / "backtests" / "xgboost_calibration_blend_candidate_audit.csv"
)
REPORT_PATH = PROJECT_ROOT / "reports" / "xgboost_calibration_blend_audit.md"
METADATA_PATH = PROJECT_ROOT / "models" / "xgboost" / "xgb_calibration_blend_audit_metadata.json"

APPROVAL_TARGETS = {
    "test_log_loss_max": 0.880950,
    "test_ece_max": 0.020000,
    "test_abs_draw_gap_max": 0.058000,
    "test_draw_f1_min": 0.226667,
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Audit XGBoost calibration and v4.1 blend.")
    parser.add_argument("--xgb-predictions", default=str(XGB_PREDICTIONS_PATH))
    parser.add_argument("--v4-predictions", default=str(V4_PREDICTIONS_PATH))
    parser.add_argument("--future-xgb-predictions", default=str(FUTURE_XGB_PREDICTIONS_PATH))
    parser.add_argument("--future-v4-predictions", default=str(FUTURE_V4_PREDICTIONS_PATH))
    parser.add_argument("--stability", default=str(STABILITY_PATH))
    parser.add_argument("--odds", default=str(ODDS_PATH))
    parser.add_argument("--metrics-output", default=str(METRICS_PATH))
    parser.add_argument("--blend-grid-output", default=str(BLEND_GRID_PATH))
    parser.add_argument("--candidate-audit-output", default=str(CANDIDATE_AUDIT_PATH))
    parser.add_argument("--report-output", default=str(REPORT_PATH))
    parser.add_argument("--metadata-output", default=str(METADATA_PATH))
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    outputs = run_audit(
        xgb_predictions=_read_csv(_resolve(args.xgb_predictions)),
        v4_predictions=_read_csv(_resolve(args.v4_predictions)),
        future_xgb_predictions=_read_csv(_resolve(args.future_xgb_predictions)),
        future_v4_predictions=_read_csv(_resolve(args.future_v4_predictions)),
        stability=_read_csv(_resolve(args.stability)),
        odds=_read_csv(_resolve(args.odds)),
    )
    write_outputs(
        outputs,
        metrics_output=_resolve(args.metrics_output),
        blend_grid_output=_resolve(args.blend_grid_output),
        candidate_audit_output=_resolve(args.candidate_audit_output),
        report_output=_resolve(args.report_output),
        metadata_output=_resolve(args.metadata_output),
    )
    decision = outputs["decision"]
    print(f"written: {_resolve(args.metrics_output)}")
    print(f"written: {_resolve(args.blend_grid_output)}")
    print(f"written: {_resolve(args.candidate_audit_output)}")
    print(f"written: {_resolve(args.report_output)}")
    print(f"xgb_calibrated_approved={decision['xgb_calibrated_approved']}")
    print(f"blend_approved={decision['blend_approved']}")
    print("promote_to_production=false")
    print("diagnostic_only=true")
    return 0


def run_audit(
    *,
    xgb_predictions: pd.DataFrame,
    v4_predictions: pd.DataFrame,
    future_xgb_predictions: pd.DataFrame,
    future_v4_predictions: pd.DataFrame,
    stability: pd.DataFrame,
    odds: pd.DataFrame,
) -> dict[str, Any]:
    data = prepare_historical_arrays(xgb_predictions, v4_predictions)
    calibrators = fit_calibrators(data["validation"]["xgb_probs"], data["validation"]["y"])
    calibration_metrics = evaluate_calibrators(data, calibrators)
    selected_calibrator_name = select_calibrator(calibration_metrics)
    selected_calibrator = calibrators[selected_calibrator_name]
    blend_grid = build_blend_grid(data, selected_calibrator_name, selected_calibrator)
    selected_alpha = select_alpha(blend_grid)
    blend_metrics = evaluate_selected_blend(data, selected_calibrator, selected_alpha)
    metrics = build_metrics_frame(calibration_metrics, blend_metrics)
    candidate_audit = audit_current_candidates(
        future_xgb_predictions,
        future_v4_predictions,
        stability,
        odds,
        selected_calibrator,
        selected_alpha,
    )
    decision = make_decision(metrics, candidate_audit, selected_calibrator_name, selected_alpha)
    metadata = {
        "model_name": MODEL_NAME,
        "generated_at": now_utc(),
        "calibration_fit_split": "validation",
        "blend_selection_split": "validation",
        "selected_calibrator": selected_calibrator_name,
        "selected_alpha_v4_1_weight": selected_alpha,
        "approval_targets": APPROVAL_TARGETS,
        "diagnostic_only": True,
        "promote_to_production": False,
        **decision,
    }
    report = render_report(metrics, blend_grid, candidate_audit, metadata, decision)
    return {
        "metrics": metrics,
        "blend_grid": blend_grid,
        "candidate_audit": candidate_audit,
        "metadata": metadata,
        "report": report,
        "decision": decision,
        "calibrators": calibrators,
    }


def prepare_historical_arrays(
    xgb_predictions: pd.DataFrame,
    v4_predictions: pd.DataFrame,
) -> dict[str, dict[str, Any]]:
    output: dict[str, dict[str, Any]] = {}
    for split in ("validation", "test"):
        xgb = xgb_predictions[xgb_predictions["split"].astype(str).eq(split)].copy()
        v4 = v4_predictions[v4_predictions["split"].astype(str).eq(split)].copy()
        if xgb.empty or v4.empty:
            raise ValueError(f"Missing {split} predictions for P1B.1 audit.")
        key_cols = ["match_date", "home_team", "away_team", "actual_result"]
        merged = xgb[key_cols + PROBABILITY_COLUMNS].merge(
            v4[key_cols + PROBABILITY_COLUMNS],
            on=key_cols,
            how="inner",
            suffixes=("_xgb", "_v4"),
        )
        merged = merged.sort_values(["match_date", "home_team", "away_team"]).reset_index(drop=True)
        if merged.empty:
            raise ValueError(f"{split} prediction keys do not overlap.")
        y = merged["actual_result"].map({label: idx for idx, label in enumerate(LABELS)}).to_numpy(dtype=int)
        xgb_columns = [f"{column}_xgb" for column in PROBABILITY_COLUMNS]
        v4_columns = [f"{column}_v4" for column in PROBABILITY_COLUMNS]
        output[split] = {
            "y": y,
            "xgb_probs": merged[xgb_columns].to_numpy(dtype=float),
            "v4_probs": merged[v4_columns].to_numpy(dtype=float),
            "xgb_source_rows": len(xgb),
            "v4_source_rows": len(v4),
            "common_rows": len(merged),
        }
    return output


def fit_calibrators(xgb_validation_probs: np.ndarray, y_validation: np.ndarray) -> dict[str, dict[str, Any]]:
    return {
        "xgb_raw": {"type": "identity"},
        "xgb_temperature": fit_temperature(xgb_validation_probs, y_validation),
        "xgb_vector_scaling": fit_vector_scaling(xgb_validation_probs, y_validation),
        "xgb_isotonic_ovr": fit_isotonic_ovr(xgb_validation_probs, y_validation),
        "xgb_draw_platt": fit_draw_platt(xgb_validation_probs, y_validation),
        "xgb_draw_mean_shift": fit_draw_mean_shift(xgb_validation_probs, y_validation),
    }


def fit_temperature(probs: np.ndarray, y: np.ndarray) -> dict[str, Any]:
    grid = [0.45, 0.50, 0.55, 0.60, 0.65, 0.70, 0.75, 0.80, 0.85, 0.90, 1.00, 1.10, 1.20, 1.35, 1.50]
    rows = []
    for temperature in grid:
        calibrated = apply_temperature(probs, temperature)
        rows.append(
            {
                "temperature": temperature,
                "log_loss": evaluate_probabilities(y, calibrated)["log_loss"],
            }
        )
    best = min(rows, key=lambda row: row["log_loss"])
    return {"type": "temperature", "temperature": float(best["temperature"]), "grid": rows}


def fit_vector_scaling(probs: np.ndarray, y: np.ndarray) -> dict[str, Any]:
    logits = np.log(np.clip(probs, 1e-12, 1.0))
    y = y.astype(int)
    y_onehot = np.eye(len(LABELS))[y]

    def objective(params: np.ndarray) -> float:
        scales = params[: len(LABELS)]
        biases = params[len(LABELS) :]
        calibrated = softmax(logits * scales[None, :] + biases[None, :])
        log_loss = -np.log(np.maximum(calibrated[np.arange(len(y)), y], 1e-12)).mean()
        ridge = 1e-3 * float(np.sum((scales - 1.0) ** 2) + np.sum(biases**2))
        _ = y_onehot
        return float(log_loss + ridge)

    initial = np.asarray([1.0, 1.0, 1.0, 0.0, 0.0, 0.0], dtype=float)
    bounds = [(0.05, 5.0)] * len(LABELS) + [(-3.0, 3.0)] * len(LABELS)
    result = minimize(objective, initial, method="L-BFGS-B", bounds=bounds, options={"maxiter": 300})
    params = result.x if result.success else initial
    return {
        "type": "vector_scaling",
        "scales": params[: len(LABELS)].astype(float).tolist(),
        "biases": params[len(LABELS) :].astype(float).tolist(),
        "optimizer_success": bool(result.success),
        "optimizer_message": str(result.message),
    }


def fit_isotonic_ovr(probs: np.ndarray, y: np.ndarray) -> dict[str, Any]:
    models = []
    for class_idx in range(len(LABELS)):
        target = (y == class_idx).astype(float)
        models.append(fit_isotonic_1d(probs[:, class_idx], target))
    return {"type": "isotonic_ovr", "models": models}


def fit_isotonic_1d(x: np.ndarray, y: np.ndarray) -> dict[str, list[float]]:
    order = np.argsort(x)
    sorted_x = x[order].astype(float)
    sorted_y = y[order].astype(float)
    blocks: list[dict[str, float]] = []
    for value_x, value_y in zip(sorted_x, sorted_y, strict=False):
        blocks.append({"sum_y": float(value_y), "weight": 1.0, "x_sum": float(value_x)})
        while len(blocks) >= 2:
            left = blocks[-2]
            right = blocks[-1]
            if left["sum_y"] / left["weight"] <= right["sum_y"] / right["weight"]:
                break
            merged = {
                "sum_y": left["sum_y"] + right["sum_y"],
                "weight": left["weight"] + right["weight"],
                "x_sum": left["x_sum"] + right["x_sum"],
            }
            blocks[-2:] = [merged]
    xs = [block["x_sum"] / block["weight"] for block in blocks]
    ys = [block["sum_y"] / block["weight"] for block in blocks]
    return {"x": xs, "y": ys}


def fit_draw_platt(probs: np.ndarray, y: np.ndarray) -> dict[str, Any]:
    p_draw = np.clip(probs[:, 1], 1e-6, 1.0 - 1e-6)
    x = np.log(p_draw / (1.0 - p_draw))
    target = (y == 1).astype(float)
    design = np.column_stack([np.ones(len(x)), x])

    def objective(params: np.ndarray) -> float:
        eta = np.clip(design @ params, -30.0, 30.0)
        mu = 1.0 / (1.0 + np.exp(-eta))
        log_loss = -np.mean(target * np.log(np.maximum(mu, 1e-12)) + (1.0 - target) * np.log(np.maximum(1.0 - mu, 1e-12)))
        return float(log_loss + 1e-4 * np.sum(params[1:] ** 2))

    result = minimize(objective, np.asarray([0.0, 1.0]), method="BFGS", options={"maxiter": 200})
    params = result.x if result.success else np.asarray([0.0, 1.0])
    return {
        "type": "draw_platt",
        "intercept": float(params[0]),
        "coef": float(params[1]),
        "optimizer_success": bool(result.success),
        "optimizer_message": str(result.message),
    }


def fit_draw_mean_shift(probs: np.ndarray, y: np.ndarray) -> dict[str, Any]:
    predicted_draw_rate = float(np.mean(probs[:, 1]))
    observed_draw_rate = float(np.mean(y == 1))
    return {
        "type": "draw_mean_shift",
        "draw_shift": predicted_draw_rate - observed_draw_rate,
        "predicted_draw_rate": predicted_draw_rate,
        "observed_draw_rate": observed_draw_rate,
    }


def apply_calibrator(probs: np.ndarray, calibrator: dict[str, Any]) -> np.ndarray:
    kind = calibrator["type"]
    probs = normalize_probabilities(probs)
    if kind == "identity":
        return probs
    if kind == "temperature":
        return apply_temperature(probs, float(calibrator["temperature"]))
    if kind == "vector_scaling":
        logits = np.log(np.clip(probs, 1e-12, 1.0))
        scales = np.asarray(calibrator["scales"], dtype=float)
        biases = np.asarray(calibrator["biases"], dtype=float)
        return softmax(logits * scales[None, :] + biases[None, :])
    if kind == "isotonic_ovr":
        calibrated = np.column_stack(
            [
                predict_isotonic_1d(model, probs[:, class_idx])
                for class_idx, model in enumerate(calibrator["models"])
            ]
        )
        return normalize_probabilities(np.clip(calibrated, 1e-6, 1.0))
    if kind == "draw_platt":
        p_draw = np.clip(probs[:, 1], 1e-6, 1.0 - 1e-6)
        logit_draw = np.log(p_draw / (1.0 - p_draw))
        adjusted_draw = 1.0 / (1.0 + np.exp(-(float(calibrator["intercept"]) + float(calibrator["coef"]) * logit_draw)))
        return replace_draw_probability(probs, adjusted_draw)
    if kind == "draw_mean_shift":
        adjusted_draw = np.clip(probs[:, 1] - float(calibrator["draw_shift"]), 0.03, 0.65)
        return replace_draw_probability(probs, adjusted_draw)
    raise ValueError(f"Unsupported calibrator: {kind}")


def predict_isotonic_1d(model: dict[str, list[float]], x: np.ndarray) -> np.ndarray:
    xs = np.asarray(model["x"], dtype=float)
    ys = np.asarray(model["y"], dtype=float)
    if len(xs) == 0:
        return np.zeros_like(x, dtype=float)
    if len(xs) == 1:
        return np.full_like(x, ys[0], dtype=float)
    return np.interp(x, xs, ys, left=ys[0], right=ys[-1])


def replace_draw_probability(probs: np.ndarray, adjusted_draw: np.ndarray) -> np.ndarray:
    adjusted_draw = np.clip(adjusted_draw.astype(float), 1e-6, 1.0 - 1e-6)
    non_draw_sum = np.maximum(probs[:, 0] + probs[:, 2], 1e-12)
    remainder = 1.0 - adjusted_draw
    output = np.zeros_like(probs, dtype=float)
    output[:, 0] = remainder * probs[:, 0] / non_draw_sum
    output[:, 1] = adjusted_draw
    output[:, 2] = remainder * probs[:, 2] / non_draw_sum
    return normalize_probabilities(output)


def evaluate_calibrators(
    data: dict[str, dict[str, Any]],
    calibrators: dict[str, dict[str, Any]],
) -> pd.DataFrame:
    rows = []
    for name, calibrator in calibrators.items():
        for split in ("validation", "test"):
            calibrated = apply_calibrator(data[split]["xgb_probs"], calibrator)
            rows.append(metric_row(name, "xgb_calibration", split, data[split]["y"], calibrated, alpha=pd.NA))
    for split in ("validation", "test"):
        rows.append(metric_row("v4_1_weighted_softmax_elo_form", "baseline", split, data[split]["y"], data[split]["v4_probs"], alpha=1.0))
    return pd.DataFrame(rows)


def select_calibrator(metrics: pd.DataFrame) -> str:
    frame = metrics[
        metrics["family"].eq("xgb_calibration")
        & metrics["split"].eq("validation")
        & ~metrics["model"].eq("xgb_raw")
    ].copy()
    frame = frame.sort_values(["log_loss", "ece", "abs_draw_calibration_gap"], ascending=True)
    return str(frame.iloc[0]["model"])


def build_blend_grid(
    data: dict[str, dict[str, Any]],
    selected_calibrator_name: str,
    selected_calibrator: dict[str, Any],
) -> pd.DataFrame:
    rows = []
    validation_xgb = apply_calibrator(data["validation"]["xgb_probs"], selected_calibrator)
    test_xgb = apply_calibrator(data["test"]["xgb_probs"], selected_calibrator)
    for alpha_step in range(0, 21):
        alpha = round(alpha_step / 20.0, 2)
        for split, xgb_probs in (("validation", validation_xgb), ("test", test_xgb)):
            blended = blend_probs(data[split]["v4_probs"], xgb_probs, alpha)
            row = metric_row(
                "v4_1_blend_xgb_calibrated",
                "blend",
                split,
                data[split]["y"],
                blended,
                alpha=alpha,
            )
            row["selected_calibrator"] = selected_calibrator_name
            rows.append(row)
    return pd.DataFrame(rows)


def select_alpha(blend_grid: pd.DataFrame) -> float:
    validation = blend_grid[blend_grid["split"].eq("validation")].copy()
    validation = validation.sort_values(["log_loss", "ece", "abs_draw_calibration_gap", "alpha"], ascending=[True, True, True, True])
    return float(validation.iloc[0]["alpha"])


def evaluate_selected_blend(
    data: dict[str, dict[str, Any]],
    selected_calibrator: dict[str, Any],
    selected_alpha: float,
) -> pd.DataFrame:
    rows = []
    for split in ("validation", "test"):
        xgb_calibrated = apply_calibrator(data[split]["xgb_probs"], selected_calibrator)
        blended = blend_probs(data[split]["v4_probs"], xgb_calibrated, selected_alpha)
        rows.append(metric_row("v4_1_blend_xgb_calibrated_selected", "selected_blend", split, data[split]["y"], blended, alpha=selected_alpha))
    return pd.DataFrame(rows)


def build_metrics_frame(calibration_metrics: pd.DataFrame, blend_metrics: pd.DataFrame) -> pd.DataFrame:
    output = pd.concat([calibration_metrics, blend_metrics], ignore_index=True)
    output["diagnostic_only"] = True
    output["promote_to_production"] = False
    return output[metrics_columns()]


def blend_probs(v4_probs: np.ndarray, xgb_probs: np.ndarray, alpha: float) -> np.ndarray:
    return normalize_probabilities(float(alpha) * v4_probs + (1.0 - float(alpha)) * xgb_probs)


def metric_row(
    model: str,
    family: str,
    split: str,
    y: np.ndarray,
    probs: np.ndarray,
    *,
    alpha: Any,
) -> dict[str, Any]:
    metrics = evaluate_probabilities(y, probs)
    return {
        "model": model,
        "family": family,
        "split": split,
        "alpha": alpha,
        "evaluated_matches": metrics["evaluated_matches"],
        "accuracy": metrics["accuracy"],
        "balanced_accuracy": metrics["balanced_accuracy"],
        "log_loss": metrics["log_loss"],
        "brier_score": metrics["brier_score"],
        "ranked_probability_score": metrics["ranked_probability_score"],
        "ece": metrics["ece"],
        "draw_f1": metrics["draw_f1"],
        "draw_brier": metrics["draw_brier"],
        "draw_calibration_gap": metrics["draw_calibration_gap"],
        "abs_draw_calibration_gap": metrics["abs_draw_calibration_gap"],
        "confusion_matrix_json": json.dumps(metrics["confusion_matrix"], sort_keys=True),
        "class_metrics_json": json.dumps(metrics["class_metrics"], sort_keys=True),
    }


def audit_current_candidates(
    future_xgb_predictions: pd.DataFrame,
    future_v4_predictions: pd.DataFrame,
    stability: pd.DataFrame,
    odds: pd.DataFrame,
    selected_calibrator: dict[str, Any],
    selected_alpha: float,
) -> pd.DataFrame:
    columns = [
        "fixture",
        "outcome",
        "baseline_status",
        "p_market_median",
        "odds_taken",
        "p_v4_1_adjusted",
        "p_xgb_calibrated",
        "p_blend_selected",
        "EV_blend_selected",
        "candidate_preserved",
        "reason",
        "diagnostic_only",
    ]
    if future_xgb_predictions.empty or future_v4_predictions.empty or stability.empty or odds.empty:
        return pd.DataFrame(columns=columns)
    market_index = build_market_index(odds)
    xgb_index = future_prediction_index(future_xgb_predictions, "xgb")
    v4_index = future_prediction_index(future_v4_predictions, "v4")
    baseline = stability[stability["final_status"].astype(str).isin({"primary_strict", "watchlist"})].copy()
    rows = []
    for row in baseline.to_dict("records"):
        source_fixture_id = normalize_key(row.get("source_fixture_id"))
        if not source_fixture_id:
            continue
        outcome = normalize_outcome(row.get("outcome"))
        outcome_idx = {"home": 0, "draw": 1, "away": 2}.get(outcome)
        if outcome_idx is None:
            continue
        xgb_probs = xgb_index.get(source_fixture_id)
        v4_probs = v4_index.get(source_fixture_id)
        if xgb_probs is None or v4_probs is None:
            continue
        xgb_calibrated = apply_calibrator(xgb_probs[None, :], selected_calibrator)[0]
        blended = blend_probs(v4_probs[None, :], xgb_calibrated[None, :], selected_alpha)[0]
        market = lookup_market(market_index, row, outcome)
        p_market = float_or_none(market.get("p_market_median"))
        odds_taken = float_or_none(market.get("odds_taken"))
        p_blend = float(blended[outcome_idx])
        ev_blend = None if odds_taken is None else p_blend * odds_taken - 1.0
        preserved = p_market is not None and ev_blend is not None and p_blend > p_market and ev_blend > 0.0
        rows.append(
            {
                "fixture": text(row.get("fixture")) or f"{row.get('home_team')} vs {row.get('away_team')}",
                "outcome": outcome,
                "baseline_status": text(row.get("final_status")),
                "p_market_median": round_or_na(p_market),
                "odds_taken": round_or_na(odds_taken),
                "p_v4_1_adjusted": round_or_na(float_or_none(row.get("adjusted_model_prob_segment"))),
                "p_xgb_calibrated": round_or_na(float(xgb_calibrated[outcome_idx])),
                "p_blend_selected": round_or_na(p_blend),
                "EV_blend_selected": round_or_na(ev_blend),
                "candidate_preserved": bool(preserved),
                "reason": "blend remains above market with positive EV" if preserved else "blend breaks market/EV check",
                "diagnostic_only": True,
            }
        )
    return pd.DataFrame(rows, columns=columns)


def future_prediction_index(frame: pd.DataFrame, kind: str) -> dict[str, np.ndarray]:
    output: dict[str, np.ndarray] = {}
    if frame.empty:
        return output
    if kind == "xgb":
        columns = ["p_home_xgb", "p_draw_xgb", "p_away_xgb"]
    else:
        columns = ["p_home_model", "p_draw_model", "p_away_model"]
    for row in frame.to_dict("records"):
        key = normalize_key(row.get("source_fixture_id"))
        if not key:
            continue
        output[key] = np.asarray([float_or_none(row.get(column)) or 0.0 for column in columns], dtype=float)
    return output


def make_decision(
    metrics: pd.DataFrame,
    candidate_audit: pd.DataFrame,
    selected_calibrator_name: str,
    selected_alpha: float,
) -> dict[str, Any]:
    xgb_selected = metrics[(metrics["model"].eq(selected_calibrator_name)) & metrics["split"].eq("test")]
    blend_selected = metrics[(metrics["model"].eq("v4_1_blend_xgb_calibrated_selected")) & metrics["split"].eq("test")]
    v4_validation = metrics[(metrics["model"].eq("v4_1_weighted_softmax_elo_form")) & metrics["split"].eq("validation")].iloc[0]
    v4_test = metrics[(metrics["model"].eq("v4_1_weighted_softmax_elo_form")) & metrics["split"].eq("test")].iloc[0]
    blend_validation = metrics[(metrics["model"].eq("v4_1_blend_xgb_calibrated_selected")) & metrics["split"].eq("validation")].iloc[0]
    blend_test = blend_selected.iloc[0]
    xgb_test = xgb_selected.iloc[0]
    xgb_checks = {
        "xgb_test_log_loss_ok": float(xgb_test["log_loss"]) <= APPROVAL_TARGETS["test_log_loss_max"],
        "xgb_test_ece_ok": float(xgb_test["ece"]) <= APPROVAL_TARGETS["test_ece_max"],
        "xgb_test_draw_gap_ok": float(xgb_test["abs_draw_calibration_gap"]) <= APPROVAL_TARGETS["test_abs_draw_gap_max"],
        "xgb_test_draw_f1_ok": float(xgb_test["draw_f1"]) >= APPROVAL_TARGETS["test_draw_f1_min"],
    }
    candidates_preserved = bool(candidate_audit.empty or candidate_audit["candidate_preserved"].astype(bool).all())
    blend_checks = {
        "blend_validation_log_loss_improves": float(blend_validation["log_loss"]) < float(v4_validation["log_loss"]),
        "blend_validation_ece_improves": float(blend_validation["ece"]) < float(v4_validation["ece"]),
        "blend_test_log_loss_not_worse": float(blend_test["log_loss"]) <= float(v4_test["log_loss"]),
        "blend_test_draw_gap_not_worse": float(blend_test["abs_draw_calibration_gap"]) <= float(v4_test["abs_draw_calibration_gap"]),
        "blend_keeps_nonzero_xgb_weight": float(selected_alpha) < 1.0,
        "blend_candidate_preservation": candidates_preserved,
    }
    blend_draw_f1_regression = float(blend_test["draw_f1"]) < float(v4_test["draw_f1"])
    xgb_approved = all(xgb_checks.values())
    blend_approved = all(blend_checks.values())
    if blend_approved and blend_draw_f1_regression:
        reason = (
            "Blend improves validation log loss/ECE, does not worsen test log loss/draw gap, "
            "and preserves current candidates, but draw F1 regresses; use as probabilistic shadow only."
        )
    elif blend_approved:
        reason = "Blend improves validation log loss/ECE, does not worsen test log loss/draw gap, and preserves current candidates."
    elif xgb_approved:
        reason = "Calibrated XGBoost clears standalone probability targets, but blend promotion checks did not all pass."
    else:
        failed_xgb = ", ".join(name for name, passed in xgb_checks.items() if not passed)
        failed_blend = ", ".join(name for name, passed in blend_checks.items() if not passed)
        reason = f"No P1B.1 promotion: xgb failed [{failed_xgb}], blend failed [{failed_blend}]."
    return {
        "selected_calibrator": selected_calibrator_name,
        "selected_alpha_v4_1_weight": float(selected_alpha),
        "xgb_calibrated_approved": bool(xgb_approved),
        "blend_approved": bool(blend_approved),
        "promote_to_shadow": bool(blend_approved or xgb_approved),
        "promote_to_production": False,
        "blend_draw_f1_regression": bool(blend_draw_f1_regression),
        "reason": reason,
        **xgb_checks,
        **blend_checks,
    }


def render_report(
    metrics: pd.DataFrame,
    blend_grid: pd.DataFrame,
    candidate_audit: pd.DataFrame,
    metadata: dict[str, Any],
    decision: dict[str, Any],
) -> str:
    display_metrics = metrics[
        metrics["model"].isin(
            [
                "v4_1_weighted_softmax_elo_form",
                metadata["selected_calibrator"],
                "v4_1_blend_xgb_calibrated_selected",
            ]
        )
    ].copy()
    metric_columns = [
        "model",
        "family",
        "split",
        "alpha",
        "log_loss",
        "ece",
        "draw_f1",
        "draw_calibration_gap",
        "accuracy",
        "balanced_accuracy",
    ]
    grid_view = blend_grid[blend_grid["split"].eq("validation")].sort_values("alpha").copy()
    grid_columns = ["alpha", "log_loss", "ece", "draw_f1", "abs_draw_calibration_gap"]
    candidate_columns = [
        "fixture",
        "outcome",
        "baseline_status",
        "p_market_median",
        "p_blend_selected",
        "EV_blend_selected",
        "candidate_preserved",
    ]
    lines = [
        "# P1B.1 XGBoost Calibration and Blend Audit",
        "",
        f"generated_at: `{metadata['generated_at']}`",
        "",
        "## Decision",
        "",
        md_table(
            ["metric", "value"],
            [
                ["selected_calibrator", metadata["selected_calibrator"]],
                ["selected_alpha_v4_1_weight", metadata["selected_alpha_v4_1_weight"]],
                ["xgb_calibrated_approved", decision["xgb_calibrated_approved"]],
                ["blend_approved", decision["blend_approved"]],
                ["blend_draw_f1_regression", decision["blend_draw_f1_regression"]],
                ["promote_to_shadow", decision["promote_to_shadow"]],
                ["promote_to_production", False],
                ["reason", decision["reason"]],
            ],
        ),
        "",
        "## Approval Targets",
        "",
        md_table(["target", "value"], [[key, value] for key, value in APPROVAL_TARGETS.items()]),
        "",
        "## Key Metrics",
        "",
        md_table(metric_columns, frame_rows(round_frame(display_metrics), metric_columns)),
        "",
        "## Blend Validation Grid",
        "",
        md_table(grid_columns, frame_rows(round_frame(grid_view), grid_columns)),
        "",
        "## Candidate Preservation",
        "",
        md_table(candidate_columns, frame_rows(candidate_audit, candidate_columns)),
        "",
        "## Guardrails",
        "",
        "- calibration fit split: `validation`",
        "- blend alpha selected by validation log loss",
        "- test split used only for audit",
        "- diagnostic_only: `true`",
        "- promote_to_production: `false`",
        "- betting automation: `false`",
    ]
    return "\n".join(lines) + "\n"


def write_outputs(
    outputs: dict[str, Any],
    *,
    metrics_output: Path,
    blend_grid_output: Path,
    candidate_audit_output: Path,
    report_output: Path,
    metadata_output: Path,
) -> None:
    for path in (metrics_output, blend_grid_output, candidate_audit_output, report_output, metadata_output):
        path.parent.mkdir(parents=True, exist_ok=True)
    outputs["metrics"].to_csv(metrics_output, index=False, encoding="utf-8")
    outputs["blend_grid"].to_csv(blend_grid_output, index=False, encoding="utf-8")
    outputs["candidate_audit"].to_csv(candidate_audit_output, index=False, encoding="utf-8")
    report_output.write_text(outputs["report"], encoding="utf-8")
    metadata_output.write_text(json.dumps(outputs["metadata"], indent=2, ensure_ascii=True), encoding="utf-8")


def softmax(logits: np.ndarray) -> np.ndarray:
    shifted = logits - logits.max(axis=1, keepdims=True)
    exps = np.exp(shifted)
    return exps / exps.sum(axis=1, keepdims=True)


def metrics_columns() -> list[str]:
    return [
        "model",
        "family",
        "split",
        "alpha",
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
        "confusion_matrix_json",
        "class_metrics_json",
        "diagnostic_only",
        "promote_to_production",
    ]


def frame_rows(frame: pd.DataFrame, columns: list[str]) -> list[list[Any]]:
    if frame.empty:
        return []
    for column in columns:
        if column not in frame.columns:
            frame[column] = pd.NA
    return [[row.get(column) for column in columns] for row in frame[columns].to_dict("records")]


def round_frame(frame: pd.DataFrame) -> pd.DataFrame:
    output = frame.copy()
    for column in output.columns:
        if pd.api.types.is_numeric_dtype(output[column]):
            output[column] = output[column].round(6)
    return output


def normalize_key(value: Any) -> str:
    try:
        if pd.isna(value):
            return ""
    except (TypeError, ValueError):
        pass
    raw = str(value).strip()
    if not raw or raw.casefold() in {"nan", "none", "<na>"}:
        return ""
    parsed = pd.to_numeric(pd.Series([raw]), errors="coerce").iloc[0]
    if not pd.isna(parsed) and float(parsed).is_integer():
        return str(int(parsed))
    return raw


def float_or_none(value: Any) -> float | None:
    try:
        if pd.isna(value):
            return None
        parsed = float(value)
    except (TypeError, ValueError):
        return None
    if math.isnan(parsed) or math.isinf(parsed):
        return None
    return parsed


def round_or_na(value: Any) -> Any:
    parsed = float_or_none(value)
    if parsed is None:
        return pd.NA
    return round(parsed, 6)


def text(value: Any) -> str:
    try:
        if pd.isna(value):
            return ""
    except (TypeError, ValueError):
        pass
    return str(value)


def now_utc() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _read_csv(path: Path) -> pd.DataFrame:
    if not path.exists():
        return pd.DataFrame()
    try:
        return pd.read_csv(path, low_memory=False)
    except EmptyDataError:
        return pd.DataFrame()


def _resolve(path: str | Path) -> Path:
    candidate = Path(path)
    return candidate if candidate.is_absolute() else PROJECT_ROOT / candidate


if __name__ == "__main__":
    raise SystemExit(main())
