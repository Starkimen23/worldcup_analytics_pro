"""P2G audit: Dirichlet calibration with a draw-probability floor.

This diagnostic audit tests whether preventing Dirichlet from collapsing draw
probabilities to zero can retain calibration while recovering hard-label draw
detection. Selection is based on validation only; test is audit-only.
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

from scripts.models.audit_v4_1_dirichlet_calibration import (  # noqa: E402
    V4_PREDICTIONS_PATH,
    FUTURE_V4_PREDICTIONS_PATH,
    apply_dirichlet,
    fit_dirichlet,
    prepare_arrays,
)
from scripts.models.audit_v4_1_draw_threshold_optimization import classification_metrics  # noqa: E402
from scripts.models.train_xgboost_1x2_challenger import (  # noqa: E402
    LABELS,
    evaluate_probabilities,
    normalize_probabilities,
)
from scripts.v4.common import md_table  # noqa: E402

MODEL_NAME = "p2g_v4_1_dirichlet_draw_floor"
METRICS_OUTPUT_PATH = (
    PROJECT_ROOT / "data" / "processed" / "backtests" / "v4_1_dirichlet_draw_floor_metrics.csv"
)
FUTURE_OUTPUT_PATH = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "predictions"
    / "v4_1_dirichlet_draw_floor_predictions_worldcup_odds_fixtures_asof.csv"
)
REPORT_PATH = PROJECT_ROOT / "reports" / "v4_1_dirichlet_draw_floor.md"
METADATA_PATH = PROJECT_ROOT / "models" / "v4" / "p2g_v4_1_dirichlet_draw_floor_metadata.json"

SUCCESS_TARGETS = {
    "test_ece_max": 0.015,
    "test_draw_f1_min": 0.200,
    "test_abs_draw_gap_max": 0.020,
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Audit Dirichlet draw floor for v4.1.")
    parser.add_argument("--predictions", default=str(V4_PREDICTIONS_PATH))
    parser.add_argument("--future-predictions", default=str(FUTURE_V4_PREDICTIONS_PATH))
    parser.add_argument("--metrics-output", default=str(METRICS_OUTPUT_PATH))
    parser.add_argument("--future-output", default=str(FUTURE_OUTPUT_PATH))
    parser.add_argument("--metadata-output", default=str(METADATA_PATH))
    parser.add_argument("--report-output", default=str(REPORT_PATH))
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    outputs = run_draw_floor_audit(
        predictions=_read_csv(_resolve(args.predictions)),
        future_predictions=_read_csv(_resolve(args.future_predictions)),
    )
    write_outputs(
        outputs,
        metrics_output=_resolve(args.metrics_output),
        future_output=_resolve(args.future_output),
        metadata_output=_resolve(args.metadata_output),
        report_output=_resolve(args.report_output),
    )
    metadata = outputs["metadata"]
    print(f"written: {_resolve(args.metrics_output)}")
    print(f"written: {_resolve(args.future_output)}")
    print(f"written: {_resolve(args.report_output)}")
    print(f"selected_draw_floor={metadata['selected_draw_floor']}")
    print(f"p2g_draw_floor_approved={metadata['p2g_draw_floor_approved']}")
    print("promote_to_production=false")
    print("diagnostic_only=true")
    return 0


def run_draw_floor_audit(
    *,
    predictions: pd.DataFrame,
    future_predictions: pd.DataFrame,
) -> dict[str, Any]:
    if predictions.empty:
        raise ValueError("v4.1 historical predictions are required for P2G.")
    data = prepare_arrays(predictions)
    dirichlet = fit_dirichlet(data["validation"]["probs"], data["validation"]["y"], l2=0.0)
    floors = [0.0, 0.10, 0.12, 0.15, 0.18, 0.20, 0.22, 0.25]
    metrics = build_floor_metrics(data, dirichlet, floors)
    selection = select_floor(metrics)
    future = build_future_predictions(future_predictions, dirichlet, float(selection["selected"]["draw_floor"]))
    metadata = build_metadata(metrics, selection, dirichlet)
    report = render_report(metrics, future, metadata)
    return {
        "metrics": metrics,
        "future": future,
        "metadata": metadata,
        "report": report,
    }


def apply_draw_floor(probs: np.ndarray, draw_floor: float) -> np.ndarray:
    adjusted = np.asarray(probs, dtype=float).copy()
    adjusted[:, 1] = np.maximum(adjusted[:, 1], float(draw_floor))
    return normalize_probabilities(adjusted)


def build_floor_metrics(
    data: dict[str, dict[str, Any]],
    dirichlet: dict[str, Any],
    floors: list[float],
) -> pd.DataFrame:
    rows = []
    for split in ("validation", "test"):
        base_dirichlet = apply_dirichlet(data[split]["probs"], dirichlet)
        for floor in floors:
            probs = apply_draw_floor(base_dirichlet, floor)
            rows.append(metric_row(split, data[split]["y"], probs, floor))
    return pd.DataFrame(rows)


def metric_row(split: str, y: np.ndarray, probs: np.ndarray, floor: float) -> dict[str, Any]:
    probability = evaluate_probabilities(y, probs)
    hard = classification_metrics(y, probs.argmax(axis=1))
    return {
        "model": MODEL_NAME,
        "split": split,
        "draw_floor": round(float(floor), 6),
        "evaluated_matches": probability["evaluated_matches"],
        "accuracy": hard["accuracy"],
        "balanced_accuracy": hard["balanced_accuracy"],
        "macro_f1": hard["macro_f1"],
        "draw_f1": hard["draw_f1"],
        "draw_precision": hard["draw_precision"],
        "draw_recall": hard["draw_recall"],
        "predicted_draw_rate": hard["predicted_draw_rate"],
        "actual_draw_rate": hard["actual_draw_rate"],
        "log_loss": probability["log_loss"],
        "brier_score": probability["brier_score"],
        "ranked_probability_score": probability["ranked_probability_score"],
        "ece": probability["ece"],
        "draw_brier": probability["draw_brier"],
        "draw_calibration_gap": probability["draw_calibration_gap"],
        "abs_draw_calibration_gap": probability["abs_draw_calibration_gap"],
        "diagnostic_only": True,
        "promote_to_production": False,
    }


def select_floor(metrics: pd.DataFrame) -> dict[str, dict[str, Any]]:
    validation = metrics[metrics["split"].eq("validation")].copy()
    guarded = validation[
        (validation["ece"] <= SUCCESS_TARGETS["test_ece_max"])
        & (validation["draw_f1"] >= SUCCESS_TARGETS["test_draw_f1_min"])
        & (validation["abs_draw_calibration_gap"] <= SUCCESS_TARGETS["test_abs_draw_gap_max"])
    ].copy()
    if guarded.empty:
        selected = validation.sort_values(
            ["draw_f1", "ece", "abs_draw_calibration_gap"],
            ascending=[False, True, True],
        ).iloc[0]
    else:
        selected = guarded.sort_values(
            ["log_loss", "ece", "draw_f1"],
            ascending=[True, True, False],
        ).iloc[0]
    selected_test = row_for_floor(metrics, "test", float(selected["draw_floor"]))
    return {
        "selected": clean_row(selected.to_dict()),
        "selected_test": clean_row(selected_test.to_dict()),
        "baseline_validation": clean_row(row_for_floor(metrics, "validation", 0.0).to_dict()),
        "baseline_test": clean_row(row_for_floor(metrics, "test", 0.0).to_dict()),
    }


def row_for_floor(metrics: pd.DataFrame, split: str, floor: float) -> pd.Series:
    frame = metrics[
        metrics["split"].eq(split)
        & np.isclose(pd.to_numeric(metrics["draw_floor"], errors="coerce"), float(floor))
    ]
    if frame.empty:
        raise ValueError(f"Missing floor={floor} split={split}")
    return frame.iloc[0]


def build_future_predictions(
    future_predictions: pd.DataFrame,
    dirichlet: dict[str, Any],
    selected_floor: float,
) -> pd.DataFrame:
    columns = [
        "research_fixture_id",
        "source_fixture_id",
        "match_date",
        "kickoff_utc",
        "home_team",
        "away_team",
        "p_home_floor",
        "p_draw_floor",
        "p_away_floor",
        "argmax_decision_floor",
        "draw_floor",
        "model_name",
        "diagnostic_only",
    ]
    if future_predictions.empty:
        return pd.DataFrame(columns=columns)
    raw = future_predictions[["p_home_model", "p_draw_model", "p_away_model"]].to_numpy(dtype=float)
    calibrated = apply_draw_floor(apply_dirichlet(raw, dirichlet), selected_floor)
    output = future_predictions[
        [
            "research_fixture_id",
            "source_fixture_id",
            "match_date",
            "kickoff_utc",
            "home_team",
            "away_team",
        ]
    ].copy()
    output["p_home_floor"] = calibrated[:, 0]
    output["p_draw_floor"] = calibrated[:, 1]
    output["p_away_floor"] = calibrated[:, 2]
    output["argmax_decision_floor"] = [LABELS[int(idx)] for idx in calibrated.argmax(axis=1)]
    output["draw_floor"] = selected_floor
    output["model_name"] = MODEL_NAME
    output["diagnostic_only"] = True
    return output[columns]


def build_metadata(metrics: pd.DataFrame, selection: dict[str, dict[str, Any]], dirichlet: dict[str, Any]) -> dict[str, Any]:
    selected_test = selection["selected_test"]
    checks = {
        "test_ece_ok": selected_test["ece"] <= SUCCESS_TARGETS["test_ece_max"],
        "test_draw_f1_ok": selected_test["draw_f1"] >= SUCCESS_TARGETS["test_draw_f1_min"],
        "test_abs_draw_gap_ok": selected_test["abs_draw_calibration_gap"] <= SUCCESS_TARGETS["test_abs_draw_gap_max"],
    }
    approved = bool(all(checks.values()))
    failed = ", ".join(name for name, passed in checks.items() if not passed)
    reason = (
        "Dirichlet draw floor clears ECE, draw F1, and draw-gap targets."
        if approved
        else f"Dirichlet draw floor is not approved; failed checks: {failed}."
    )
    return {
        "model_name": MODEL_NAME,
        "generated_at": now_utc(),
        "dirichlet_l2": float(dirichlet["l2"]),
        "selected_draw_floor": selection["selected"]["draw_floor"],
        "success_targets": SUCCESS_TARGETS,
        "p2g_draw_floor_approved": approved,
        "selected_validation": compact_row(selection["selected"]),
        "selected_test": compact_row(selected_test),
        "baseline_validation": compact_row(selection["baseline_validation"]),
        "baseline_test": compact_row(selection["baseline_test"]),
        "promote_to_production": False,
        "diagnostic_only": True,
        "reason": reason,
        **checks,
    }


def render_report(metrics: pd.DataFrame, future: pd.DataFrame, metadata: dict[str, Any]) -> str:
    columns = [
        "split",
        "draw_floor",
        "accuracy",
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
    key_rows = pd.DataFrame(
        [
            metadata["baseline_validation"],
            metadata["selected_validation"],
            metadata["baseline_test"],
            metadata["selected_test"],
        ]
    )
    lines = [
        "# P2G v4.1 Dirichlet Draw Floor Audit",
        "",
        f"generated_at: `{metadata['generated_at']}`",
        "",
        "## Decision",
        "",
        md_table(
            ["metric", "value"],
            [
                ["selected_draw_floor", metadata["selected_draw_floor"]],
                ["p2g_draw_floor_approved", metadata["p2g_draw_floor_approved"]],
                ["promote_to_production", False],
                ["reason", metadata["reason"]],
            ],
        ),
        "",
        "## Success Targets",
        "",
        md_table(["target", "value"], [[key, value] for key, value in SUCCESS_TARGETS.items()]),
        "",
        "## Key Rows",
        "",
        md_table(columns, frame_rows(key_rows, columns)),
        "",
        "## Full Sweep",
        "",
        md_table(columns, frame_rows(metrics.sort_values(["split", "draw_floor"]), columns)),
        "",
        "## Current Fixtures",
        "",
        md_table(
            ["fixture", "p_draw_floor", "argmax_decision_floor"],
            [
                [f"{row['home_team']} vs {row['away_team']}", row["p_draw_floor"], row["argmax_decision_floor"]]
                for row in future.to_dict("records")
            ],
        ),
        "",
        "## Guardrails",
        "",
        "- diagnostic_only: `true`",
        "- Dirichlet fit split: `validation`",
        "- draw floor selected on validation",
        "- /predict/match changed: `false`",
        "- betting automation: `false`",
    ]
    return "\n".join(lines) + "\n"


def write_outputs(
    outputs: dict[str, Any],
    *,
    metrics_output: Path,
    future_output: Path,
    metadata_output: Path,
    report_output: Path,
) -> None:
    for path in (metrics_output, future_output, metadata_output, report_output):
        path.parent.mkdir(parents=True, exist_ok=True)
    outputs["metrics"].to_csv(metrics_output, index=False, encoding="utf-8")
    outputs["future"].to_csv(future_output, index=False, encoding="utf-8")
    metadata_output.write_text(json.dumps(outputs["metadata"], indent=2, ensure_ascii=True), encoding="utf-8")
    report_output.write_text(outputs["report"], encoding="utf-8")


def compact_row(row: dict[str, Any]) -> dict[str, Any]:
    keys = [
        "split",
        "draw_floor",
        "accuracy",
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


def clean_row(row: dict[str, Any]) -> dict[str, Any]:
    return {key: clean_json_value(value) for key, value in row.items()}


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
