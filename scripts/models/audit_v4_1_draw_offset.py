"""P2E audit: v4.1 draw probability offset sweep.

This is a diagnostic-only probability post-processing audit. It adds a fixed
offset to P(draw), renormalizes the 1X2 simplex, and compares the result
against v4.1 argmax and P2A draw-threshold decisions.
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
    normalize_probabilities,
)
from scripts.models.audit_v4_1_draw_threshold_optimization import (  # noqa: E402
    SWEEP_OUTPUT_PATH as P2A_SWEEP_PATH,
    classification_metrics,
)
from scripts.v4.common import md_table  # noqa: E402

MODEL_NAME = "p2e_v4_1_draw_probability_offset"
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
SWEEP_OUTPUT_PATH = PROJECT_ROOT / "data" / "processed" / "backtests" / "v4_1_draw_offset_sweep_metrics.csv"
FUTURE_OUTPUT_PATH = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "predictions"
    / "v4_1_draw_offset_predictions_worldcup_odds_fixtures_asof.csv"
)
REPORT_PATH = PROJECT_ROOT / "reports" / "v4_1_draw_offset_optimization.md"
METADATA_PATH = PROJECT_ROOT / "models" / "xgboost" / "p2e_v4_1_draw_offset_metadata.json"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Audit v4.1 draw probability offset.")
    parser.add_argument("--predictions", default=str(V4_PREDICTIONS_PATH))
    parser.add_argument("--future-predictions", default=str(FUTURE_V4_PREDICTIONS_PATH))
    parser.add_argument("--p2a-sweep", default=str(P2A_SWEEP_PATH))
    parser.add_argument("--sweep-output", default=str(SWEEP_OUTPUT_PATH))
    parser.add_argument("--future-output", default=str(FUTURE_OUTPUT_PATH))
    parser.add_argument("--metadata-output", default=str(METADATA_PATH))
    parser.add_argument("--report-output", default=str(REPORT_PATH))
    parser.add_argument("--max-offset", type=float, default=0.08)
    parser.add_argument("--step", type=float, default=0.005)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    outputs = run_offset_audit(
        predictions=_read_csv(_resolve(args.predictions)),
        future_predictions=_read_csv(_resolve(args.future_predictions)),
        p2a_sweep=_read_csv(_resolve(args.p2a_sweep)),
        max_offset=args.max_offset,
        step=args.step,
    )
    write_outputs(
        outputs,
        sweep_output=_resolve(args.sweep_output),
        future_output=_resolve(args.future_output),
        metadata_output=_resolve(args.metadata_output),
        report_output=_resolve(args.report_output),
    )
    metadata = outputs["metadata"]
    print(f"written: {_resolve(args.sweep_output)}")
    print(f"written: {_resolve(args.future_output)}")
    print(f"written: {_resolve(args.report_output)}")
    print(f"selected_draw_offset={metadata['selected_draw_offset']}")
    print(f"p2e_probability_approved={metadata['p2e_probability_approved']}")
    print(f"p2e_decision_candidate={metadata['p2e_decision_candidate']}")
    print("promote_to_production=false")
    print("diagnostic_only=true")
    return 0


def run_offset_audit(
    *,
    predictions: pd.DataFrame,
    future_predictions: pd.DataFrame,
    p2a_sweep: pd.DataFrame,
    max_offset: float = 0.08,
    step: float = 0.005,
) -> dict[str, Any]:
    if predictions.empty:
        raise ValueError("v4.1 historical predictions are required for P2E.")
    offsets = np.round(np.arange(0.0, float(max_offset) + float(step) / 2.0, float(step)), 6)
    sweep = build_offset_sweep(predictions, offsets)
    selection = select_offset(sweep)
    selected_offset = float(selection["selected"]["draw_offset"])
    future = build_future_offset_predictions(future_predictions, selected_offset)
    metadata = build_metadata(sweep, p2a_sweep, selection)
    report = render_report(sweep, p2a_sweep, future, metadata)
    return {
        "sweep": sweep,
        "future": future,
        "metadata": metadata,
        "report": report,
    }


def build_offset_sweep(predictions: pd.DataFrame, offsets: np.ndarray) -> pd.DataFrame:
    rows = []
    for split_name in ("validation", "test"):
        split = predictions[predictions["split"].astype(str).eq(split_name)].copy()
        if split.empty:
            continue
        y = split["actual_result"].map({label: idx for idx, label in enumerate(LABELS)}).to_numpy(dtype=int)
        probs = split[PROBABILITY_COLUMNS].to_numpy(dtype=float)
        for offset in offsets:
            adjusted = apply_draw_offset(probs, float(offset))
            metrics = evaluate_probabilities(y, adjusted)
            hard = classification_metrics(y, adjusted.argmax(axis=1))
            rows.append(
                {
                    "model": MODEL_NAME if offset else "v4_1_argmax_no_offset",
                    "split": split_name,
                    "draw_offset": round(float(offset), 6),
                    "evaluated_matches": metrics["evaluated_matches"],
                    "accuracy": hard["accuracy"],
                    "balanced_accuracy": hard["balanced_accuracy"],
                    "macro_f1": hard["macro_f1"],
                    "draw_f1": hard["draw_f1"],
                    "draw_precision": hard["draw_precision"],
                    "draw_recall": hard["draw_recall"],
                    "predicted_draw_rate": hard["predicted_draw_rate"],
                    "actual_draw_rate": hard["actual_draw_rate"],
                    "log_loss": metrics["log_loss"],
                    "brier_score": metrics["brier_score"],
                    "ranked_probability_score": metrics["ranked_probability_score"],
                    "ece": metrics["ece"],
                    "draw_brier": metrics["draw_brier"],
                    "draw_calibration_gap": metrics["draw_calibration_gap"],
                    "abs_draw_calibration_gap": metrics["abs_draw_calibration_gap"],
                    "confusion_matrix_json": hard["confusion_matrix_json"],
                    "class_metrics_json": hard["class_metrics_json"],
                    "diagnostic_only": True,
                    "promote_to_production": False,
                }
            )
    return pd.DataFrame(rows)


def apply_draw_offset(probs: np.ndarray, draw_offset: float) -> np.ndarray:
    adjusted = np.asarray(probs, dtype=float).copy()
    adjusted[:, 1] = np.clip(adjusted[:, 1] + float(draw_offset), 1e-12, None)
    return normalize_probabilities(adjusted)


def select_offset(sweep: pd.DataFrame) -> dict[str, dict[str, Any]]:
    validation = sweep[sweep["split"].eq("validation")].copy()
    test = sweep[sweep["split"].eq("test")].copy()
    baseline_validation = validation[validation["draw_offset"].eq(0.0)].iloc[0]
    baseline_test = test[test["draw_offset"].eq(0.0)].iloc[0]
    decision_selected = validation.sort_values(
        ["macro_f1", "draw_f1", "accuracy"],
        ascending=[False, False, False],
    ).iloc[0]
    draw_first = validation.sort_values(
        ["draw_f1", "macro_f1", "accuracy"],
        ascending=[False, False, False],
    ).iloc[0]
    probability_guard = validation[
        (validation["log_loss"] <= float(baseline_validation["log_loss"]))
        & (validation["ece"] <= float(baseline_validation["ece"]))
        & (validation["abs_draw_calibration_gap"] <= float(baseline_validation["abs_draw_calibration_gap"]))
        & (validation["draw_f1"] > float(baseline_validation["draw_f1"]))
    ].copy()
    if probability_guard.empty:
        probability_selected = baseline_validation
    else:
        probability_selected = probability_guard.sort_values(
            ["log_loss", "ece", "draw_f1"],
            ascending=[True, True, False],
        ).iloc[0]
    return {
        "selected": row_to_dict(decision_selected),
        "draw_first": row_to_dict(draw_first),
        "probability_selected": row_to_dict(probability_selected),
        "baseline_validation": row_to_dict(baseline_validation),
        "baseline_test": row_to_dict(baseline_test),
        "selected_test": row_to_dict(row_for_offset(test, float(decision_selected["draw_offset"]))),
        "probability_selected_test": row_to_dict(row_for_offset(test, float(probability_selected["draw_offset"]))),
    }


def build_future_offset_predictions(future_predictions: pd.DataFrame, selected_offset: float) -> pd.DataFrame:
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
        "p_home_offset",
        "p_draw_offset",
        "p_away_offset",
        "argmax_decision_raw",
        "argmax_decision_offset",
        "draw_offset",
        "decision_changed",
        "model_name",
        "diagnostic_only",
    ]
    if future_predictions.empty:
        return pd.DataFrame(columns=columns)
    frame = future_predictions.copy()
    raw_probs = frame[["p_home_model", "p_draw_model", "p_away_model"]].to_numpy(dtype=float)
    adjusted = apply_draw_offset(raw_probs, selected_offset)
    raw_argmax = raw_probs.argmax(axis=1)
    offset_argmax = adjusted.argmax(axis=1)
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
    output["p_home_v4_1_raw"] = raw_probs[:, 0]
    output["p_draw_v4_1_raw"] = raw_probs[:, 1]
    output["p_away_v4_1_raw"] = raw_probs[:, 2]
    output["p_home_offset"] = adjusted[:, 0]
    output["p_draw_offset"] = adjusted[:, 1]
    output["p_away_offset"] = adjusted[:, 2]
    output["argmax_decision_raw"] = [LABELS[int(idx)] for idx in raw_argmax]
    output["argmax_decision_offset"] = [LABELS[int(idx)] for idx in offset_argmax]
    output["draw_offset"] = round(float(selected_offset), 6)
    output["decision_changed"] = output["argmax_decision_raw"] != output["argmax_decision_offset"]
    output["model_name"] = MODEL_NAME
    output["diagnostic_only"] = True
    return output[columns]


def build_metadata(
    sweep: pd.DataFrame,
    p2a_sweep: pd.DataFrame,
    selection: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    selected = selection["selected"]
    selected_test = selection["selected_test"]
    probability_selected = selection["probability_selected"]
    baseline_validation = selection["baseline_validation"]
    baseline_test = selection["baseline_test"]
    p2a_validation = p2a_best_row(p2a_sweep, "validation")
    p2a_test = p2a_row_for_threshold(p2a_sweep, "test", p2a_validation.get("draw_threshold"))
    p2e_probability_approved = bool(
        probability_selected["draw_offset"] > 0.0
        and probability_selected["log_loss"] <= baseline_validation["log_loss"]
        and probability_selected["ece"] <= baseline_validation["ece"]
        and selection["probability_selected_test"]["log_loss"] <= baseline_test["log_loss"]
        and selection["probability_selected_test"]["ece"] <= baseline_test["ece"]
    )
    p2e_decision_candidate = bool(
        selected["macro_f1"] > baseline_validation["macro_f1"]
        and selected["draw_f1"] > baseline_validation["draw_f1"]
        and selected_test["draw_f1"] >= baseline_test["draw_f1"]
    )
    compare_vs_p2a = {
        "p2a_validation_macro_f1": clean_json_value(p2a_validation.get("macro_f1")),
        "p2a_validation_draw_f1": clean_json_value(p2a_validation.get("draw_f1")),
        "p2a_test_macro_f1": clean_json_value(p2a_test.get("macro_f1")),
        "p2a_test_draw_f1": clean_json_value(p2a_test.get("draw_f1")),
        "p2e_selected_validation_macro_f1": clean_json_value(selected.get("macro_f1")),
        "p2e_selected_validation_draw_f1": clean_json_value(selected.get("draw_f1")),
        "p2e_selected_test_macro_f1": clean_json_value(selected_test.get("macro_f1")),
        "p2e_selected_test_draw_f1": clean_json_value(selected_test.get("draw_f1")),
    }
    return {
        "model_name": MODEL_NAME,
        "generated_at": now_utc(),
        "selection_split": "validation",
        "selection_metric": "macro_f1_then_draw_f1_then_accuracy",
        "selected_draw_offset": clean_json_value(selected["draw_offset"]),
        "selected_validation": compact_row(selected),
        "selected_test": compact_row(selected_test),
        "draw_first_validation": compact_row(selection["draw_first"]),
        "probability_selected_validation": compact_row(probability_selected),
        "probability_selected_test": compact_row(selection["probability_selected_test"]),
        "baseline_validation": compact_row(baseline_validation),
        "baseline_test": compact_row(baseline_test),
        "compare_vs_p2a": compare_vs_p2a,
        "p2e_probability_approved": p2e_probability_approved,
        "p2e_decision_candidate": p2e_decision_candidate,
        "probabilities_changed": True,
        "diagnostic_only": True,
        "promote_to_production": False,
        "reason": decision_reason(p2e_probability_approved, p2e_decision_candidate, selected, baseline_validation),
    }


def render_report(
    sweep: pd.DataFrame,
    p2a_sweep: pd.DataFrame,
    future: pd.DataFrame,
    metadata: dict[str, Any],
) -> str:
    selected_offset = float(metadata["selected_draw_offset"])
    key_rows = pd.DataFrame(
        [
            metadata["baseline_validation"],
            metadata["selected_validation"],
            metadata["baseline_test"],
            metadata["selected_test"],
            metadata["draw_first_validation"],
            metadata["probability_selected_validation"],
        ]
    )
    key_columns = [
        "split",
        "draw_offset",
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
    p2a_validation = p2a_best_row(p2a_sweep, "validation")
    p2a_test = p2a_row_for_threshold(p2a_sweep, "test", p2a_validation.get("draw_threshold"))
    comparison_rows = [
        ["P2A threshold", "validation", p2a_validation.get("draw_threshold"), p2a_validation.get("macro_f1"), p2a_validation.get("draw_f1"), p2a_validation.get("accuracy"), p2a_validation.get("probability_ece")],
        ["P2A threshold", "test", p2a_test.get("draw_threshold"), p2a_test.get("macro_f1"), p2a_test.get("draw_f1"), p2a_test.get("accuracy"), p2a_test.get("probability_ece")],
        ["P2E offset", "validation", selected_offset, metadata["selected_validation"]["macro_f1"], metadata["selected_validation"]["draw_f1"], metadata["selected_validation"]["accuracy"], metadata["selected_validation"]["ece"]],
        ["P2E offset", "test", selected_offset, metadata["selected_test"]["macro_f1"], metadata["selected_test"]["draw_f1"], metadata["selected_test"]["accuracy"], metadata["selected_test"]["ece"]],
    ]
    validation_sweep = sweep[sweep["split"].eq("validation")].sort_values("draw_offset")
    lines = [
        "# P2E v4.1 Draw Probability Offset Audit",
        "",
        f"generated_at: `{metadata['generated_at']}`",
        "",
        "## Decision",
        "",
        md_table(
            ["metric", "value"],
            [
                ["selected_draw_offset", metadata["selected_draw_offset"]],
                ["p2e_probability_approved", metadata["p2e_probability_approved"]],
                ["p2e_decision_candidate", metadata["p2e_decision_candidate"]],
                ["promote_to_production", False],
                ["reason", metadata["reason"]],
            ],
        ),
        "",
        "## Key Rows",
        "",
        md_table(key_columns, frame_rows(key_rows, key_columns)),
        "",
        "## P2E vs P2A",
        "",
        md_table(["method", "split", "parameter", "macro_f1", "draw_f1", "accuracy", "ece"], comparison_rows),
        "",
        "## Validation Offset Sweep",
        "",
        md_table(
            ["draw_offset", "accuracy", "macro_f1", "draw_f1", "predicted_draw_rate", "log_loss", "ece", "draw_calibration_gap"],
            frame_rows(
                validation_sweep[
                    [
                        "draw_offset",
                        "accuracy",
                        "macro_f1",
                        "draw_f1",
                        "predicted_draw_rate",
                        "log_loss",
                        "ece",
                        "draw_calibration_gap",
                    ]
                ],
                ["draw_offset", "accuracy", "macro_f1", "draw_f1", "predicted_draw_rate", "log_loss", "ece", "draw_calibration_gap"],
            ),
        ),
        "",
        "## Current Fixtures Offset Decisions",
        "",
        md_table(
            ["fixture", "p_draw_v4_1_raw", "p_draw_offset", "argmax_decision_raw", "argmax_decision_offset", "decision_changed"],
            [
                [
                    f"{row['home_team']} vs {row['away_team']}",
                    row["p_draw_v4_1_raw"],
                    row["p_draw_offset"],
                    row["argmax_decision_raw"],
                    row["argmax_decision_offset"],
                    row["decision_changed"],
                ]
                for row in future.to_dict("records")
            ],
        ),
        "",
        "## Interpretation",
        "",
        "- Positive draw offsets are useful as a hard-label challenger, but they alter probabilities.",
        "- If log loss/ECE/draw gap worsen, this should not become a probabilistic production layer.",
        "- P2A remains cleaner when the goal is only decision-layer draw recall.",
        "",
        "## Guardrails",
        "",
        "- diagnostic_only: `true`",
        "- /predict/match changed: `false`",
        "- production promotion: `false`",
        "- betting automation: `false`",
    ]
    return "\n".join(lines) + "\n"


def write_outputs(
    outputs: dict[str, Any],
    *,
    sweep_output: Path,
    future_output: Path,
    metadata_output: Path,
    report_output: Path,
) -> None:
    for path in (sweep_output, future_output, metadata_output, report_output):
        path.parent.mkdir(parents=True, exist_ok=True)
    outputs["sweep"].to_csv(sweep_output, index=False, encoding="utf-8")
    outputs["future"].to_csv(future_output, index=False, encoding="utf-8")
    metadata_output.write_text(json.dumps(outputs["metadata"], indent=2, ensure_ascii=True), encoding="utf-8")
    report_output.write_text(outputs["report"], encoding="utf-8")


def p2a_best_row(p2a_sweep: pd.DataFrame, split: str) -> dict[str, Any]:
    if p2a_sweep.empty:
        return {}
    frame = p2a_sweep[
        p2a_sweep["split"].eq(split)
        & p2a_sweep["decision_policy"].astype(str).eq("draw_threshold")
    ].copy()
    if frame.empty:
        return {}
    return row_to_dict(
        frame.sort_values(["macro_f1", "draw_f1", "accuracy"], ascending=[False, False, False]).iloc[0]
    )


def p2a_row_for_threshold(p2a_sweep: pd.DataFrame, split: str, threshold: Any) -> dict[str, Any]:
    if p2a_sweep.empty or threshold is None:
        return {}
    numeric = pd.to_numeric(p2a_sweep.get("draw_threshold", pd.Series(dtype=float)), errors="coerce")
    frame = p2a_sweep[
        p2a_sweep["split"].eq(split)
        & p2a_sweep["decision_policy"].astype(str).eq("draw_threshold")
        & np.isclose(numeric, float(threshold))
    ]
    if frame.empty:
        return {}
    return row_to_dict(frame.iloc[0])


def row_for_offset(frame: pd.DataFrame, offset: float) -> pd.Series:
    rows = frame[np.isclose(pd.to_numeric(frame["draw_offset"], errors="coerce"), float(offset))]
    if rows.empty:
        raise ValueError(f"Missing offset row: {offset}")
    return rows.iloc[0]


def compact_row(row: dict[str, Any]) -> dict[str, Any]:
    keys = [
        "split",
        "draw_offset",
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


def decision_reason(
    probability_approved: bool,
    decision_candidate: bool,
    selected: dict[str, Any],
    baseline: dict[str, Any],
) -> str:
    if probability_approved:
        return "Positive draw offset improves validation decision metrics without worsening probability guardrails."
    if decision_candidate:
        return (
            "Positive draw offset improves validation hard-label metrics, but probability guardrails fail; "
            "keep as diagnostic decision challenger, not probabilistic production."
        )
    return (
        "Positive draw offset does not beat the baseline decision policy under validation selection; "
        f"selected macro_f1={selected.get('macro_f1')} baseline macro_f1={baseline.get('macro_f1')}."
    )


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
