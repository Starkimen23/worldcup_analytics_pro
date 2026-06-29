"""P2A audit: optimize the v4.1 draw decision threshold.

This changes only the decision rule used for hard labels. It does not change
v4.1 probabilities, calibration, production serving, odds logic, or betting
automation.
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

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from scripts.models.train_xgboost_1x2_challenger import (  # noqa: E402
    LABELS,
    PROBABILITY_COLUMNS,
    evaluate_probabilities,
)
from scripts.v4.common import md_table  # noqa: E402

MODEL_NAME = "p2a_v4_1_draw_threshold_optimization"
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
SWEEP_OUTPUT_PATH = (
    PROJECT_ROOT / "data" / "processed" / "backtests" / "v4_1_draw_threshold_sweep_metrics.csv"
)
FUTURE_DECISIONS_PATH = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "predictions"
    / "v4_1_draw_threshold_decisions_worldcup_odds_fixtures_asof.csv"
)
METADATA_PATH = PROJECT_ROOT / "models" / "xgboost" / "p2a_v4_1_draw_threshold_metadata.json"
REPORT_PATH = PROJECT_ROOT / "reports" / "v4_1_draw_threshold_optimization.md"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Audit v4.1 draw threshold decision layer.")
    parser.add_argument("--predictions", default=str(V4_PREDICTIONS_PATH))
    parser.add_argument("--future-predictions", default=str(FUTURE_V4_PREDICTIONS_PATH))
    parser.add_argument("--sweep-output", default=str(SWEEP_OUTPUT_PATH))
    parser.add_argument("--future-decisions-output", default=str(FUTURE_DECISIONS_PATH))
    parser.add_argument("--metadata-output", default=str(METADATA_PATH))
    parser.add_argument("--report-output", default=str(REPORT_PATH))
    parser.add_argument("--min-threshold", type=float, default=0.20)
    parser.add_argument("--max-threshold", type=float, default=0.40)
    parser.add_argument("--steps", type=int, default=41)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    outputs = run_threshold_audit(
        predictions=_read_csv(_resolve(args.predictions)),
        future_predictions=_read_csv(_resolve(args.future_predictions)),
        min_threshold=args.min_threshold,
        max_threshold=args.max_threshold,
        steps=args.steps,
    )
    write_outputs(
        outputs,
        sweep_output=_resolve(args.sweep_output),
        future_decisions_output=_resolve(args.future_decisions_output),
        metadata_output=_resolve(args.metadata_output),
        report_output=_resolve(args.report_output),
    )
    metadata = outputs["metadata"]
    print(f"written: {_resolve(args.sweep_output)}")
    print(f"written: {_resolve(args.future_decisions_output)}")
    print(f"written: {_resolve(args.report_output)}")
    print(f"recommended_draw_threshold={metadata['recommended_draw_threshold']}")
    print(f"p2a_shadow_candidate={metadata['p2a_shadow_candidate']}")
    print("promote_to_production=false")
    print("diagnostic_only=true")
    return 0


def run_threshold_audit(
    *,
    predictions: pd.DataFrame,
    future_predictions: pd.DataFrame,
    min_threshold: float = 0.20,
    max_threshold: float = 0.40,
    steps: int = 41,
) -> dict[str, Any]:
    if predictions.empty:
        raise ValueError("v4.1 historical predictions are required for threshold audit.")
    thresholds = np.linspace(float(min_threshold), float(max_threshold), int(steps))
    sweep = build_threshold_sweep(predictions, thresholds)
    selection = select_thresholds(sweep)
    recommended_threshold = float(selection["recommended"]["draw_threshold"])
    future_decisions = build_future_decisions(future_predictions, recommended_threshold)
    metadata = build_metadata(sweep, selection, recommended_threshold)
    report = render_report(sweep, selection, future_decisions, metadata)
    return {
        "sweep": sweep,
        "future_decisions": future_decisions,
        "metadata": metadata,
        "report": report,
    }


def build_threshold_sweep(predictions: pd.DataFrame, thresholds: np.ndarray) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    for split_name in ("validation", "test"):
        split = predictions[predictions["split"].astype(str).eq(split_name)].copy()
        if split.empty:
            continue
        y = split["actual_result"].map({label: idx for idx, label in enumerate(LABELS)}).to_numpy(dtype=int)
        probs = split[PROBABILITY_COLUMNS].to_numpy(dtype=float)
        probability_metrics = evaluate_probabilities(y, probs)
        argmax_pred = probs.argmax(axis=1)
        rows.append(
            {
                "model": "v4_1_argmax",
                "decision_policy": "argmax",
                "split": split_name,
                "draw_threshold": pd.NA,
                **classification_metrics(y, argmax_pred),
                **probability_metric_fields(probability_metrics),
                "diagnostic_only": True,
                "promote_to_production": False,
            }
        )
        for threshold in thresholds:
            pred = classify_with_draw_threshold(probs, float(threshold))
            rows.append(
                {
                    "model": MODEL_NAME,
                    "decision_policy": "draw_threshold",
                    "split": split_name,
                    "draw_threshold": round(float(threshold), 6),
                    **classification_metrics(y, pred),
                    **probability_metric_fields(probability_metrics),
                    "diagnostic_only": True,
                    "promote_to_production": False,
                }
            )
    return pd.DataFrame(rows)


def classify_with_draw_threshold(probs: np.ndarray, threshold: float) -> np.ndarray:
    probs = np.asarray(probs, dtype=float)
    home_or_away = np.where(probs[:, 0] >= probs[:, 2], 0, 2)
    return np.where(probs[:, 1] >= float(threshold), 1, home_or_away).astype(int)


def classification_metrics(y: np.ndarray, pred: np.ndarray) -> dict[str, Any]:
    y = y.astype(int)
    pred = pred.astype(int)
    class_rows: dict[str, dict[str, float | int]] = {}
    recalls = []
    f1_values = []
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
        f1_values.append(f1)
        class_rows[label] = {
            "support": support,
            "predicted_count": int(predicted_positive.sum()),
            "precision": round(float(precision), 6),
            "recall": round(float(recall), 6),
            "f1": round(float(f1), 6),
        }
    confusion = {
        actual: {predicted: 0 for predicted in LABELS}
        for actual in LABELS
    }
    for actual_idx, predicted_idx in zip(y, pred, strict=False):
        confusion[LABELS[int(actual_idx)]][LABELS[int(predicted_idx)]] += 1
    return {
        "evaluated_matches": int(len(y)),
        "accuracy": round(float((pred == y).mean()), 6),
        "balanced_accuracy": round(float(np.mean(recalls)) if recalls else 0.0, 6),
        "macro_f1": round(float(np.mean(f1_values)), 6),
        "draw_f1": class_rows["draw"]["f1"],
        "draw_precision": class_rows["draw"]["precision"],
        "draw_recall": class_rows["draw"]["recall"],
        "predicted_draw_rate": round(float((pred == 1).mean()), 6),
        "actual_draw_rate": round(float((y == 1).mean()), 6),
        "confusion_matrix_json": json.dumps(confusion, sort_keys=True),
        "class_metrics_json": json.dumps(class_rows, sort_keys=True),
    }


def probability_metric_fields(metrics: dict[str, Any]) -> dict[str, Any]:
    return {
        "probability_log_loss": metrics["log_loss"],
        "probability_ece": metrics["ece"],
        "probability_draw_calibration_gap": metrics["draw_calibration_gap"],
        "probability_abs_draw_calibration_gap": metrics["abs_draw_calibration_gap"],
        "probability_brier_score": metrics["brier_score"],
        "probability_ranked_probability_score": metrics["ranked_probability_score"],
    }


def select_thresholds(sweep: pd.DataFrame) -> dict[str, dict[str, Any]]:
    validation = sweep[
        sweep["split"].eq("validation") & sweep["decision_policy"].eq("draw_threshold")
    ].copy()
    if validation.empty:
        raise ValueError("No validation threshold rows generated.")
    argmax_validation = sweep[
        sweep["split"].eq("validation") & sweep["decision_policy"].eq("argmax")
    ].iloc[0]
    recommended = validation.sort_values(
        ["macro_f1", "draw_f1", "accuracy"],
        ascending=[False, False, False],
    ).iloc[0]
    draw_first = validation.sort_values(
        ["draw_f1", "macro_f1", "accuracy"],
        ascending=[False, False, False],
    ).iloc[0]
    guarded = validation[
        (validation["draw_f1"] >= max(0.30, float(argmax_validation["draw_f1"])))
        & (validation["predicted_draw_rate"] <= validation["actual_draw_rate"] + 0.10)
        & (validation["accuracy"] >= float(argmax_validation["accuracy"]) - 0.03)
    ].copy()
    if guarded.empty:
        guarded_row = recommended
    else:
        guarded_row = guarded.sort_values(
            ["macro_f1", "draw_f1", "accuracy"],
            ascending=[False, False, False],
        ).iloc[0]
    return {
        "recommended": row_to_dict(recommended),
        "draw_first": row_to_dict(draw_first),
        "guarded": row_to_dict(guarded_row),
        "argmax_validation": row_to_dict(argmax_validation),
    }


def build_future_decisions(future_predictions: pd.DataFrame, recommended_threshold: float) -> pd.DataFrame:
    columns = [
        "research_fixture_id",
        "source_fixture_id",
        "match_date",
        "kickoff_utc",
        "home_team",
        "away_team",
        "p_home_model",
        "p_draw_model",
        "p_away_model",
        "argmax_decision",
        "threshold_decision",
        "draw_threshold",
        "decision_changed",
        "model_name",
        "diagnostic_only",
    ]
    if future_predictions.empty:
        return pd.DataFrame(columns=columns)
    frame = future_predictions.copy()
    probs = frame[["p_home_model", "p_draw_model", "p_away_model"]].to_numpy(dtype=float)
    argmax = probs.argmax(axis=1)
    thresholded = classify_with_draw_threshold(probs, recommended_threshold)
    output = frame[
        [
            "research_fixture_id",
            "source_fixture_id",
            "match_date",
            "kickoff_utc",
            "home_team",
            "away_team",
            "p_home_model",
            "p_draw_model",
            "p_away_model",
        ]
    ].copy()
    output["argmax_decision"] = [LABELS[int(idx)] for idx in argmax]
    output["threshold_decision"] = [LABELS[int(idx)] for idx in thresholded]
    output["draw_threshold"] = round(float(recommended_threshold), 6)
    output["decision_changed"] = output["argmax_decision"] != output["threshold_decision"]
    output["model_name"] = MODEL_NAME
    output["diagnostic_only"] = True
    return output[columns]


def build_metadata(
    sweep: pd.DataFrame,
    selection: dict[str, dict[str, Any]],
    recommended_threshold: float,
) -> dict[str, Any]:
    validation_argmax = selection["argmax_validation"]
    validation_recommended = selection["recommended"]
    test_recommended = threshold_row(sweep, "test", recommended_threshold)
    test_argmax = sweep[
        sweep["split"].eq("test") & sweep["decision_policy"].eq("argmax")
    ].iloc[0].to_dict()
    shadow_candidate = bool(
        validation_recommended["macro_f1"] > validation_argmax["macro_f1"]
        and validation_recommended["draw_f1"] > validation_argmax["draw_f1"]
        and test_recommended["draw_f1"] >= test_argmax["draw_f1"]
    )
    return {
        "model_name": MODEL_NAME,
        "generated_at": now_utc(),
        "selection_split": "validation",
        "selection_metric": "macro_f1_then_draw_f1_then_accuracy",
        "recommended_draw_threshold": round(float(recommended_threshold), 6),
        "recommended_validation": compact_selection_row(validation_recommended),
        "recommended_test": compact_selection_row(test_recommended),
        "draw_first_validation": compact_selection_row(selection["draw_first"]),
        "guarded_validation": compact_selection_row(selection["guarded"]),
        "argmax_validation": compact_selection_row(validation_argmax),
        "argmax_test": compact_selection_row(test_argmax),
        "p2a_shadow_candidate": shadow_candidate,
        "probabilities_changed": False,
        "probability_log_loss_changed": False,
        "probability_ece_changed": False,
        "diagnostic_only": True,
        "promote_to_production": False,
    }


def render_report(
    sweep: pd.DataFrame,
    selection: dict[str, dict[str, Any]],
    future_decisions: pd.DataFrame,
    metadata: dict[str, Any],
) -> str:
    threshold = metadata["recommended_draw_threshold"]
    key_rows = [
        selection["argmax_validation"],
        selection["recommended"],
        threshold_row(sweep, "test", threshold),
        sweep[sweep["split"].eq("test") & sweep["decision_policy"].eq("argmax")].iloc[0].to_dict(),
        selection["draw_first"],
        selection["guarded"],
    ]
    key_columns = [
        "decision_policy",
        "split",
        "draw_threshold",
        "accuracy",
        "balanced_accuracy",
        "macro_f1",
        "draw_f1",
        "draw_precision",
        "draw_recall",
        "predicted_draw_rate",
        "actual_draw_rate",
        "probability_log_loss",
        "probability_ece",
    ]
    validation_plot_rows = sweep[
        sweep["split"].eq("validation") & sweep["decision_policy"].eq("draw_threshold")
    ].sort_values("draw_threshold")
    lines = [
        "# P2A v4.1 Draw Threshold Optimization",
        "",
        f"generated_at: `{metadata['generated_at']}`",
        "",
        "## Decision",
        "",
        md_table(
            ["metric", "value"],
            [
                ["recommended_draw_threshold", threshold],
                ["selection_split", "validation"],
                ["selection_metric", metadata["selection_metric"]],
                ["p2a_shadow_candidate", metadata["p2a_shadow_candidate"]],
                ["probabilities_changed", False],
                ["promote_to_production", False],
            ],
        ),
        "",
        "## Key Rows",
        "",
        md_table(key_columns, frame_rows(pd.DataFrame(key_rows), key_columns)),
        "",
        "## Validation Sweep",
        "",
        md_table(
            ["draw_threshold", "accuracy", "macro_f1", "draw_f1", "predicted_draw_rate"],
            frame_rows(
                validation_plot_rows[
                    ["draw_threshold", "accuracy", "macro_f1", "draw_f1", "predicted_draw_rate"]
                ],
                ["draw_threshold", "accuracy", "macro_f1", "draw_f1", "predicted_draw_rate"],
            ),
        ),
        "",
        "## Current Fixtures Decision Layer",
        "",
        md_table(
            ["fixture", "p_draw_model", "argmax_decision", "threshold_decision", "decision_changed"],
            [
                [
                    f"{row['home_team']} vs {row['away_team']}",
                    row["p_draw_model"],
                    row["argmax_decision"],
                    row["threshold_decision"],
                    row["decision_changed"],
                ]
                for row in future_decisions.to_dict("records")
            ],
        ),
        "",
        "## Interpretation",
        "",
        "- This is a decision-layer audit only; model probabilities, log loss, and ECE are unchanged.",
        "- Low draw thresholds maximize Draw F1 but overpredict draws heavily.",
        "- The recommended threshold is selected on validation macro F1 with draw F1 as a tiebreaker.",
        "- This can improve hard-label draw detection without pretending calibration improved.",
        "",
        "## Guardrails",
        "",
        "- diagnostic_only: `true`",
        "- production endpoint touched: `false`",
        "- /predict/match changed: `false`",
        "- betting automation: `false`",
    ]
    return "\n".join(lines) + "\n"


def write_outputs(
    outputs: dict[str, Any],
    *,
    sweep_output: Path,
    future_decisions_output: Path,
    metadata_output: Path,
    report_output: Path,
) -> None:
    for path in (sweep_output, future_decisions_output, metadata_output, report_output):
        path.parent.mkdir(parents=True, exist_ok=True)
    outputs["sweep"].to_csv(sweep_output, index=False, encoding="utf-8")
    outputs["future_decisions"].to_csv(future_decisions_output, index=False, encoding="utf-8")
    metadata_output.write_text(json.dumps(outputs["metadata"], indent=2, ensure_ascii=True), encoding="utf-8")
    report_output.write_text(outputs["report"], encoding="utf-8")


def threshold_row(sweep: pd.DataFrame, split: str, threshold: float) -> dict[str, Any]:
    frame = sweep[
        sweep["split"].eq(split)
        & sweep["decision_policy"].eq("draw_threshold")
        & np.isclose(pd.to_numeric(sweep["draw_threshold"], errors="coerce"), threshold)
    ]
    if frame.empty:
        frame = sweep[
            sweep["split"].eq(split) & sweep["decision_policy"].eq("draw_threshold")
        ].copy()
        frame["distance"] = (pd.to_numeric(frame["draw_threshold"], errors="coerce") - threshold).abs()
        frame = frame.sort_values("distance")
    return frame.iloc[0].to_dict()


def compact_selection_row(row: dict[str, Any]) -> dict[str, Any]:
    keys = [
        "decision_policy",
        "split",
        "draw_threshold",
        "accuracy",
        "balanced_accuracy",
        "macro_f1",
        "draw_f1",
        "draw_precision",
        "draw_recall",
        "predicted_draw_rate",
        "actual_draw_rate",
        "probability_log_loss",
        "probability_ece",
    ]
    return {key: clean_json_value(row.get(key)) for key in keys}


def row_to_dict(row: pd.Series) -> dict[str, Any]:
    return {key: clean_json_value(value) for key, value in row.to_dict().items()}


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
