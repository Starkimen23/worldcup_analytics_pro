"""P2B audit: Dirichlet calibration for v4.1 1X2 probabilities.

This is diagnostic-only. The calibrator is fit on validation probabilities,
selected by validation log loss, and evaluated on test. It does not retrain
v4.1, change /predict/match, or automate betting.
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
    evaluate_probabilities,
    normalize_probabilities,
)
from scripts.models.audit_v4_1_draw_threshold_optimization import classification_metrics  # noqa: E402
from scripts.v4.common import md_table  # noqa: E402

MODEL_NAME = "p2b_v4_1_dirichlet_calibration"
V4_PREDICTIONS_PATH = (
    PROJECT_ROOT / "data" / "processed" / "v4" / "diagnostics" / "v4_1_weighted_softmax_predictions.csv"
)
FUTURE_V4_PREDICTIONS_PATH = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "predictions"
    / "v4_1_predictions_worldcup_odds_fixtures_asof.csv"
)
METRICS_OUTPUT_PATH = (
    PROJECT_ROOT / "data" / "processed" / "backtests" / "v4_1_dirichlet_calibration_metrics.csv"
)
GRID_OUTPUT_PATH = (
    PROJECT_ROOT / "data" / "processed" / "backtests" / "v4_1_dirichlet_calibration_grid.csv"
)
FUTURE_OUTPUT_PATH = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "predictions"
    / "v4_1_dirichlet_predictions_worldcup_odds_fixtures_asof.csv"
)
REPORT_PATH = PROJECT_ROOT / "reports" / "v4_1_dirichlet_calibration.md"
METADATA_PATH = PROJECT_ROOT / "models" / "v4" / "p2b_v4_1_dirichlet_calibration_metadata.json"

APPROVAL_TARGETS = {
    "test_abs_draw_gap_max": 0.020,
    "test_draw_f1_min": 0.280,
    "test_ece_max": 0.019,
    "test_log_loss_not_worse_than_v4_1": True,
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Audit Dirichlet calibration for v4.1.")
    parser.add_argument("--predictions", default=str(V4_PREDICTIONS_PATH))
    parser.add_argument("--future-predictions", default=str(FUTURE_V4_PREDICTIONS_PATH))
    parser.add_argument("--metrics-output", default=str(METRICS_OUTPUT_PATH))
    parser.add_argument("--grid-output", default=str(GRID_OUTPUT_PATH))
    parser.add_argument("--future-output", default=str(FUTURE_OUTPUT_PATH))
    parser.add_argument("--metadata-output", default=str(METADATA_PATH))
    parser.add_argument("--report-output", default=str(REPORT_PATH))
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    outputs = run_dirichlet_audit(
        predictions=_read_csv(_resolve(args.predictions)),
        future_predictions=_read_csv(_resolve(args.future_predictions)),
    )
    write_outputs(
        outputs,
        metrics_output=_resolve(args.metrics_output),
        grid_output=_resolve(args.grid_output),
        future_output=_resolve(args.future_output),
        metadata_output=_resolve(args.metadata_output),
        report_output=_resolve(args.report_output),
    )
    metadata = outputs["metadata"]
    print(f"written: {_resolve(args.metrics_output)}")
    print(f"written: {_resolve(args.grid_output)}")
    print(f"written: {_resolve(args.future_output)}")
    print(f"written: {_resolve(args.report_output)}")
    print(f"selected_l2={metadata['selected_l2']}")
    print(f"p2b_dirichlet_approved={metadata['p2b_dirichlet_approved']}")
    print("promote_to_production=false")
    print("diagnostic_only=true")
    return 0


def run_dirichlet_audit(
    *,
    predictions: pd.DataFrame,
    future_predictions: pd.DataFrame,
) -> dict[str, Any]:
    if predictions.empty:
        raise ValueError("v4.1 historical predictions are required for P2B.")
    data = prepare_arrays(predictions)
    l2_grid = [0.0, 0.001, 0.01, 0.05, 0.10, 0.25, 0.50, 1.0, 2.5, 5.0, 10.0]
    calibrators = [fit_dirichlet(data["validation"]["probs"], data["validation"]["y"], l2) for l2 in l2_grid]
    grid = evaluate_grid(data, calibrators)
    selected = select_calibrator(grid)
    selected_calibrator = next(item for item in calibrators if math.isclose(item["l2"], selected["l2"]))
    metrics = build_metrics(data, selected_calibrator)
    future = build_future_predictions(future_predictions, selected_calibrator)
    metadata = build_metadata(metrics, grid, selected_calibrator)
    report = render_report(metrics, grid, future, metadata)
    return {
        "metrics": metrics,
        "grid": grid,
        "future": future,
        "metadata": metadata,
        "report": report,
    }


def prepare_arrays(predictions: pd.DataFrame) -> dict[str, dict[str, Any]]:
    output = {}
    for split in ("validation", "test"):
        frame = predictions[predictions["split"].astype(str).eq(split)].copy()
        if frame.empty:
            raise ValueError(f"Missing {split} v4.1 predictions.")
        y = frame["actual_result"].map({label: idx for idx, label in enumerate(LABELS)}).to_numpy(dtype=int)
        probs = frame[PROBABILITY_COLUMNS].to_numpy(dtype=float)
        output[split] = {"y": y, "probs": probs, "rows": len(frame)}
    return output


def fit_dirichlet(probs: np.ndarray, y: np.ndarray, l2: float) -> dict[str, Any]:
    probs = normalize_probabilities(probs)
    z = np.log(np.clip(probs, 1e-12, 1.0))
    y = y.astype(int)
    identity = np.eye(len(LABELS))

    def unpack(params: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        matrix = params[: len(LABELS) * len(LABELS)].reshape((len(LABELS), len(LABELS)))
        bias = params[len(LABELS) * len(LABELS) :]
        return matrix, bias

    def objective(params: np.ndarray) -> float:
        matrix, bias = unpack(params)
        calibrated = softmax(z @ matrix + bias[None, :])
        log_loss = -np.log(np.maximum(calibrated[np.arange(len(y)), y], 1e-12)).mean()
        penalty = float(l2) * (float(np.sum((matrix - identity) ** 2)) + float(np.sum(bias**2)))
        return float(log_loss + penalty)

    initial = np.concatenate([identity.reshape(-1), np.zeros(len(LABELS))])
    result = minimize(objective, initial, method="L-BFGS-B", options={"maxiter": 500})
    params = result.x if result.success else initial
    matrix, bias = unpack(params)
    return {
        "type": "dirichlet",
        "l2": float(l2),
        "matrix": matrix.astype(float).tolist(),
        "bias": bias.astype(float).tolist(),
        "optimizer_success": bool(result.success),
        "optimizer_message": str(result.message),
    }


def apply_dirichlet(probs: np.ndarray, calibrator: dict[str, Any]) -> np.ndarray:
    matrix = np.asarray(calibrator["matrix"], dtype=float)
    bias = np.asarray(calibrator["bias"], dtype=float)
    z = np.log(np.clip(normalize_probabilities(probs), 1e-12, 1.0))
    return softmax(z @ matrix + bias[None, :])


def evaluate_grid(data: dict[str, dict[str, Any]], calibrators: list[dict[str, Any]]) -> pd.DataFrame:
    rows = []
    for calibrator in calibrators:
        for split in ("validation", "test"):
            calibrated = apply_dirichlet(data[split]["probs"], calibrator)
            rows.append(metric_row(MODEL_NAME, split, data[split]["y"], calibrated, l2=calibrator["l2"]))
    return pd.DataFrame(rows)


def select_calibrator(grid: pd.DataFrame) -> dict[str, Any]:
    validation = grid[grid["split"].eq("validation")].copy()
    validation = validation.sort_values(
        ["log_loss", "ece", "abs_draw_calibration_gap", "l2"],
        ascending=[True, True, True, True],
    )
    return validation.iloc[0].to_dict()


def build_metrics(data: dict[str, dict[str, Any]], calibrator: dict[str, Any]) -> pd.DataFrame:
    rows = []
    for split in ("validation", "test"):
        rows.append(metric_row("v4_1_weighted_softmax_elo_form", split, data[split]["y"], data[split]["probs"], l2=pd.NA))
        calibrated = apply_dirichlet(data[split]["probs"], calibrator)
        rows.append(metric_row(MODEL_NAME, split, data[split]["y"], calibrated, l2=calibrator["l2"]))
    output = pd.DataFrame(rows)
    output["diagnostic_only"] = True
    output["promote_to_production"] = False
    return output


def metric_row(model: str, split: str, y: np.ndarray, probs: np.ndarray, *, l2: Any) -> dict[str, Any]:
    probability_metrics = evaluate_probabilities(y, probs)
    hard = classification_metrics(y, probs.argmax(axis=1))
    return {
        "model": model,
        "split": split,
        "l2": l2,
        "evaluated_matches": probability_metrics["evaluated_matches"],
        "accuracy": hard["accuracy"],
        "balanced_accuracy": hard["balanced_accuracy"],
        "macro_f1": hard["macro_f1"],
        "draw_f1": hard["draw_f1"],
        "draw_precision": hard["draw_precision"],
        "draw_recall": hard["draw_recall"],
        "predicted_draw_rate": hard["predicted_draw_rate"],
        "actual_draw_rate": hard["actual_draw_rate"],
        "log_loss": probability_metrics["log_loss"],
        "brier_score": probability_metrics["brier_score"],
        "ranked_probability_score": probability_metrics["ranked_probability_score"],
        "ece": probability_metrics["ece"],
        "draw_brier": probability_metrics["draw_brier"],
        "draw_calibration_gap": probability_metrics["draw_calibration_gap"],
        "abs_draw_calibration_gap": probability_metrics["abs_draw_calibration_gap"],
        "confusion_matrix_json": hard["confusion_matrix_json"],
        "class_metrics_json": hard["class_metrics_json"],
    }


def build_future_predictions(future_predictions: pd.DataFrame, calibrator: dict[str, Any]) -> pd.DataFrame:
    columns = [
        "research_fixture_id",
        "source_fixture_id",
        "match_date",
        "kickoff_utc",
        "home_team",
        "away_team",
        "p_home_v4_1_raw",
        "p_draw_v4_1_raw",
        "p_away_v4_1_raw",
        "p_home_dirichlet",
        "p_draw_dirichlet",
        "p_away_dirichlet",
        "argmax_decision_raw",
        "argmax_decision_dirichlet",
        "decision_changed",
        "model_name",
        "diagnostic_only",
    ]
    if future_predictions.empty:
        return pd.DataFrame(columns=columns)
    frame = future_predictions.copy()
    raw = frame[["p_home_model", "p_draw_model", "p_away_model"]].to_numpy(dtype=float)
    calibrated = apply_dirichlet(raw, calibrator)
    raw_argmax = raw.argmax(axis=1)
    calibrated_argmax = calibrated.argmax(axis=1)
    output = frame[
        [
            "research_fixture_id",
            "source_fixture_id",
            "match_date",
            "kickoff_utc",
            "home_team",
            "away_team",
        ]
    ].copy()
    output["p_home_v4_1_raw"] = raw[:, 0]
    output["p_draw_v4_1_raw"] = raw[:, 1]
    output["p_away_v4_1_raw"] = raw[:, 2]
    output["p_home_dirichlet"] = calibrated[:, 0]
    output["p_draw_dirichlet"] = calibrated[:, 1]
    output["p_away_dirichlet"] = calibrated[:, 2]
    output["argmax_decision_raw"] = [LABELS[int(idx)] for idx in raw_argmax]
    output["argmax_decision_dirichlet"] = [LABELS[int(idx)] for idx in calibrated_argmax]
    output["decision_changed"] = output["argmax_decision_raw"] != output["argmax_decision_dirichlet"]
    output["model_name"] = MODEL_NAME
    output["diagnostic_only"] = True
    return output[columns]


def build_metadata(metrics: pd.DataFrame, grid: pd.DataFrame, calibrator: dict[str, Any]) -> dict[str, Any]:
    baseline_test = metrics[
        metrics["model"].eq("v4_1_weighted_softmax_elo_form") & metrics["split"].eq("test")
    ].iloc[0].to_dict()
    dirichlet_test = metrics[
        metrics["model"].eq(MODEL_NAME) & metrics["split"].eq("test")
    ].iloc[0].to_dict()
    checks = {
        "test_abs_draw_gap_ok": abs(float(dirichlet_test["draw_calibration_gap"])) < APPROVAL_TARGETS["test_abs_draw_gap_max"],
        "test_draw_f1_ok": float(dirichlet_test["draw_f1"]) > APPROVAL_TARGETS["test_draw_f1_min"],
        "test_ece_ok": float(dirichlet_test["ece"]) < APPROVAL_TARGETS["test_ece_max"],
        "test_log_loss_not_worse": float(dirichlet_test["log_loss"]) <= float(baseline_test["log_loss"]),
    }
    approved = bool(all(checks.values()))
    failed = ", ".join(name for name, passed in checks.items() if not passed)
    reason = (
        "Dirichlet calibration clears probability and draw-detection targets."
        if approved
        else f"Dirichlet calibration is not approved; failed checks: {failed}."
    )
    return {
        "model_name": MODEL_NAME,
        "generated_at": now_utc(),
        "fit_split": "validation",
        "selection_metric": "validation_log_loss_then_ece_then_abs_draw_gap",
        "selected_l2": float(calibrator["l2"]),
        "approval_targets": APPROVAL_TARGETS,
        "p2b_dirichlet_approved": approved,
        "promote_to_production": False,
        "diagnostic_only": True,
        "reason": reason,
        "selected_calibrator": {
            "l2": float(calibrator["l2"]),
            "matrix": calibrator["matrix"],
            "bias": calibrator["bias"],
            "optimizer_success": calibrator["optimizer_success"],
        },
        "baseline_test": compact_row(baseline_test),
        "dirichlet_test": compact_row(dirichlet_test),
        **checks,
    }


def render_report(
    metrics: pd.DataFrame,
    grid: pd.DataFrame,
    future: pd.DataFrame,
    metadata: dict[str, Any],
) -> str:
    key_columns = [
        "model",
        "split",
        "l2",
        "accuracy",
        "balanced_accuracy",
        "macro_f1",
        "draw_f1",
        "draw_precision",
        "draw_recall",
        "predicted_draw_rate",
        "actual_draw_rate",
        "log_loss",
        "ece",
        "draw_calibration_gap",
    ]
    validation_grid = grid[grid["split"].eq("validation")].sort_values("l2")
    grid_columns = ["l2", "log_loss", "ece", "draw_f1", "predicted_draw_rate", "draw_calibration_gap"]
    lines = [
        "# P2B v4.1 Dirichlet Calibration Audit",
        "",
        f"generated_at: `{metadata['generated_at']}`",
        "",
        "## Decision",
        "",
        md_table(
            ["metric", "value"],
            [
                ["selected_l2", metadata["selected_l2"]],
                ["p2b_dirichlet_approved", metadata["p2b_dirichlet_approved"]],
                ["promote_to_production", False],
                ["reason", metadata["reason"]],
            ],
        ),
        "",
        "## Approval Targets",
        "",
        md_table(["target", "value"], [[key, value] for key, value in APPROVAL_TARGETS.items()]),
        "",
        "## Key Metrics",
        "",
        md_table(key_columns, frame_rows(metrics, key_columns)),
        "",
        "## Validation L2 Grid",
        "",
        md_table(grid_columns, frame_rows(validation_grid, grid_columns)),
        "",
        "## Current Fixtures Dirichlet Decisions",
        "",
        md_table(
            ["fixture", "p_draw_v4_1_raw", "p_draw_dirichlet", "argmax_decision_raw", "argmax_decision_dirichlet", "decision_changed"],
            [
                [
                    f"{row['home_team']} vs {row['away_team']}",
                    row["p_draw_v4_1_raw"],
                    row["p_draw_dirichlet"],
                    row["argmax_decision_raw"],
                    row["argmax_decision_dirichlet"],
                    row["decision_changed"],
                ]
                for row in future.to_dict("records")
            ],
        ),
        "",
        "## Interpretation",
        "",
        "- Dirichlet calibration changes probabilities on the full 1X2 simplex.",
        "- Approval requires draw gap, Draw F1, ECE, and log loss to clear the targets together.",
        "- If calibration improves log loss/ECE by suppressing draw decisions, it is not enough.",
        "",
        "## Guardrails",
        "",
        "- diagnostic_only: `true`",
        "- fit split: `validation`",
        "- test split used only for audit",
        "- /predict/match changed: `false`",
        "- betting automation: `false`",
    ]
    return "\n".join(lines) + "\n"


def write_outputs(
    outputs: dict[str, Any],
    *,
    metrics_output: Path,
    grid_output: Path,
    future_output: Path,
    metadata_output: Path,
    report_output: Path,
) -> None:
    for path in (metrics_output, grid_output, future_output, metadata_output, report_output):
        path.parent.mkdir(parents=True, exist_ok=True)
    outputs["metrics"].to_csv(metrics_output, index=False, encoding="utf-8")
    outputs["grid"].to_csv(grid_output, index=False, encoding="utf-8")
    outputs["future"].to_csv(future_output, index=False, encoding="utf-8")
    metadata_output.write_text(json.dumps(outputs["metadata"], indent=2, ensure_ascii=True), encoding="utf-8")
    report_output.write_text(outputs["report"], encoding="utf-8")


def softmax(logits: np.ndarray) -> np.ndarray:
    shifted = logits - logits.max(axis=1, keepdims=True)
    exps = np.exp(shifted)
    return exps / exps.sum(axis=1, keepdims=True)


def compact_row(row: dict[str, Any]) -> dict[str, Any]:
    keys = [
        "split",
        "l2",
        "accuracy",
        "balanced_accuracy",
        "macro_f1",
        "draw_f1",
        "draw_precision",
        "draw_recall",
        "predicted_draw_rate",
        "actual_draw_rate",
        "log_loss",
        "ece",
        "draw_calibration_gap",
        "abs_draw_calibration_gap",
    ]
    return {key: clean_json_value(row.get(key)) for key in keys}


def frame_rows(frame: pd.DataFrame, columns: list[str]) -> list[list[Any]]:
    if frame.empty:
        return []
    output = frame.copy()
    for column in columns:
        if column not in output.columns:
            output[column] = pd.NA
    for column in output.columns:
        if pd.api.types.is_numeric_dtype(output[column]):
            output[column] = output[column].round(6)
    return [[row.get(column) for column in columns] for row in output[columns].to_dict("records")]


def clean_json_value(value: Any) -> Any:
    try:
        if pd.isna(value):
            return None
    except (TypeError, ValueError):
        pass
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating,)):
        value = float(value)
    if isinstance(value, float) and (math.isnan(value) or math.isinf(value)):
        return None
    return value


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
