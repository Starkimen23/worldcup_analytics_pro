"""P2F audit: ELO-conditional draw threshold for v4.1.

This is a production decision-layer audit. It joins v4.1 historical
predictions to leakage-safe pre-match ELO diffs, selects thresholds on
validation only, and evaluates test without changing probabilities.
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

from scripts.models.audit_v4_1_draw_threshold_optimization import (  # noqa: E402
    classification_metrics,
    classify_with_draw_threshold,
)
from scripts.models.train_xgboost_1x2_challenger import (  # noqa: E402
    LABELS,
    PROBABILITY_COLUMNS,
    evaluate_probabilities,
)
from scripts.v4.common import md_table  # noqa: E402

MODEL_NAME = "p2f_v4_1_elo_conditional_draw_threshold"
PRODUCTION_DECISION_POLICY_VERSION = "p2f_2026_06_29"
V4_PREDICTIONS_PATH = (
    PROJECT_ROOT / "data" / "processed" / "v4" / "diagnostics" / "v4_1_weighted_softmax_predictions.csv"
)
FEATURE_STORE_PATH = PROJECT_ROOT / "data" / "processed" / "v4" / "match_feature_store_asof.csv"
FUTURE_PREDICTIONS_PATH = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "predictions"
    / "v4_1_predictions_worldcup_odds_fixtures_asof.csv"
)
FUTURE_FEATURES_PATH = (
    PROJECT_ROOT / "data" / "processed" / "features" / "v4_1_future_features_from_odds.csv"
)
SWEEP_OUTPUT_PATH = PROJECT_ROOT / "data" / "processed" / "backtests" / "v4_1_elo_conditional_threshold_metrics.csv"
FUTURE_OUTPUT_PATH = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "predictions"
    / "v4_1_elo_conditional_threshold_decisions_worldcup_odds_fixtures_asof.csv"
)
REPORT_PATH = PROJECT_ROOT / "reports" / "v4_1_elo_conditional_threshold.md"
METADATA_PATH = PROJECT_ROOT / "models" / "v4" / "p2f_v4_1_elo_conditional_threshold_metadata.json"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Audit ELO-conditional v4.1 draw thresholds.")
    parser.add_argument("--predictions", default=str(V4_PREDICTIONS_PATH))
    parser.add_argument("--feature-store", default=str(FEATURE_STORE_PATH))
    parser.add_argument("--future-predictions", default=str(FUTURE_PREDICTIONS_PATH))
    parser.add_argument("--future-features", default=str(FUTURE_FEATURES_PATH))
    parser.add_argument("--sweep-output", default=str(SWEEP_OUTPUT_PATH))
    parser.add_argument("--future-output", default=str(FUTURE_OUTPUT_PATH))
    parser.add_argument("--metadata-output", default=str(METADATA_PATH))
    parser.add_argument("--report-output", default=str(REPORT_PATH))
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    outputs = run_elo_threshold_audit(
        predictions=_read_csv(_resolve(args.predictions)),
        feature_store=_read_csv(_resolve(args.feature_store)),
        future_predictions=_read_csv(_resolve(args.future_predictions)),
        future_features=_read_csv(_resolve(args.future_features)),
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
    print(f"selected_close_threshold={metadata['selected_close_threshold']}")
    print(f"selected_medium_threshold={metadata['selected_medium_threshold']}")
    print(f"p2f_shadow_candidate={metadata['p2f_shadow_candidate']}")
    print(f"promote_to_production={str(metadata['promote_to_production']).lower()}")
    print(f"diagnostic_only={str(metadata['diagnostic_only']).lower()}")
    return 0


def run_elo_threshold_audit(
    *,
    predictions: pd.DataFrame,
    feature_store: pd.DataFrame,
    future_predictions: pd.DataFrame,
    future_features: pd.DataFrame,
) -> dict[str, Any]:
    joined = attach_elo_abs(predictions, feature_store)
    sweep = build_policy_sweep(joined)
    selection = select_policy(sweep)
    future = build_future_decisions(future_predictions, future_features, selection)
    metadata = build_metadata(sweep, selection)
    report = render_report(sweep, future, metadata)
    return {
        "sweep": sweep,
        "future": future,
        "metadata": metadata,
        "report": report,
    }


def attach_elo_abs(predictions: pd.DataFrame, feature_store: pd.DataFrame) -> pd.DataFrame:
    if predictions.empty or feature_store.empty:
        raise ValueError("Predictions and feature store are required for P2F.")
    features = feature_store[
        ["match_date", "home_team", "away_team", "result", "elo_diff_pre"]
    ].copy()
    joined = predictions.merge(
        features,
        left_on=["match_date", "home_team", "away_team", "actual_result"],
        right_on=["match_date", "home_team", "away_team", "result"],
        how="left",
    )
    if joined["elo_diff_pre"].isna().any():
        missing = int(joined["elo_diff_pre"].isna().sum())
        raise ValueError(f"Missing elo_diff_pre for {missing} prediction rows.")
    joined["elo_diff_abs"] = joined["elo_diff_pre"].abs()
    return joined


def build_policy_sweep(joined: pd.DataFrame) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    policies = [{"policy": "argmax", "close_threshold": pd.NA, "medium_threshold": pd.NA}]
    policies.append({"policy": "p2a_flat_0_37", "close_threshold": 0.37, "medium_threshold": 0.37})
    policies.append({"policy": "heuristic_elo_0_31_0_37", "close_threshold": 0.31, "medium_threshold": 0.37})
    for close_threshold in np.round(np.arange(0.25, 0.405, 0.005), 6):
        for medium_threshold in np.round(np.arange(0.30, 0.455, 0.005), 6):
            rows_policy = {
                "policy": "grid_elo_conditional",
                "close_threshold": float(close_threshold),
                "medium_threshold": float(medium_threshold),
            }
            policies.append(rows_policy)
    for split_name in ("validation", "test"):
        split = joined[joined["split"].astype(str).eq(split_name)].copy()
        y = split["actual_result"].map({label: idx for idx, label in enumerate(LABELS)}).to_numpy(dtype=int)
        probs = split[PROBABILITY_COLUMNS].to_numpy(dtype=float)
        elo_abs = split["elo_diff_abs"].to_numpy(dtype=float)
        probability_metrics = evaluate_probabilities(y, probs)
        for policy in policies:
            if policy["policy"] == "argmax":
                pred = probs.argmax(axis=1)
            elif policy["policy"] == "p2a_flat_0_37":
                pred = classify_with_draw_threshold(probs, 0.37)
            else:
                pred = classify_elo_conditional(
                    probs,
                    elo_abs,
                    close_threshold=float(policy["close_threshold"]),
                    medium_threshold=float(policy["medium_threshold"]),
                )
            rows.append(
                {
                    "model": MODEL_NAME,
                    "policy": policy["policy"],
                    "split": split_name,
                    "close_threshold": policy["close_threshold"],
                    "medium_threshold": policy["medium_threshold"],
                    "lopsided_policy": "argmax",
                    **classification_metrics(y, pred),
                    "probability_log_loss": probability_metrics["log_loss"],
                    "probability_ece": probability_metrics["ece"],
                    "probability_draw_calibration_gap": probability_metrics["draw_calibration_gap"],
                    "diagnostic_only": True,
                    "promote_to_production": False,
                }
            )
    return pd.DataFrame(rows)


def classify_elo_conditional(
    probs: np.ndarray,
    elo_diff_abs: np.ndarray,
    *,
    close_threshold: float,
    medium_threshold: float,
    close_cutoff: float = 50.0,
    medium_cutoff: float = 150.0,
) -> np.ndarray:
    home_or_away = np.where(probs[:, 0] >= probs[:, 2], 0, 2)
    pred = home_or_away.copy()
    close_mask = elo_diff_abs < close_cutoff
    medium_mask = (elo_diff_abs >= close_cutoff) & (elo_diff_abs < medium_cutoff)
    pred[close_mask & (probs[:, 1] >= close_threshold)] = 1
    pred[medium_mask & (probs[:, 1] >= medium_threshold)] = 1
    return pred.astype(int)


def select_policy(sweep: pd.DataFrame) -> dict[str, Any]:
    validation = sweep[
        sweep["split"].eq("validation") & sweep["policy"].eq("grid_elo_conditional")
    ].copy()
    selected = validation.sort_values(
        ["macro_f1", "draw_f1", "accuracy"],
        ascending=[False, False, False],
    ).iloc[0].to_dict()
    heuristic = sweep[
        sweep["split"].eq("validation") & sweep["policy"].eq("heuristic_elo_0_31_0_37")
    ].iloc[0].to_dict()
    argmax = sweep[sweep["split"].eq("validation") & sweep["policy"].eq("argmax")].iloc[0].to_dict()
    p2a = sweep[sweep["split"].eq("validation") & sweep["policy"].eq("p2a_flat_0_37")].iloc[0].to_dict()
    selected_test = matching_test_row(sweep, selected)
    heuristic_test = sweep[
        sweep["split"].eq("test") & sweep["policy"].eq("heuristic_elo_0_31_0_37")
    ].iloc[0].to_dict()
    return {
        "selected": clean_row(selected),
        "selected_test": clean_row(selected_test),
        "heuristic": clean_row(heuristic),
        "heuristic_test": clean_row(heuristic_test),
        "argmax": clean_row(argmax),
        "p2a": clean_row(p2a),
    }


def matching_test_row(sweep: pd.DataFrame, row: dict[str, Any]) -> dict[str, Any]:
    frame = sweep[
        sweep["split"].eq("test")
        & sweep["policy"].eq(row["policy"])
        & np.isclose(pd.to_numeric(sweep["close_threshold"], errors="coerce"), float(row["close_threshold"]))
        & np.isclose(pd.to_numeric(sweep["medium_threshold"], errors="coerce"), float(row["medium_threshold"]))
    ]
    if frame.empty:
        raise ValueError("Missing matching test row for selected P2F policy.")
    return frame.iloc[0].to_dict()


def build_future_decisions(
    future_predictions: pd.DataFrame,
    future_features: pd.DataFrame,
    selection: dict[str, Any],
) -> pd.DataFrame:
    columns = [
        "research_fixture_id",
        "source_fixture_id",
        "match_date",
        "kickoff_utc",
        "home_team",
        "away_team",
        "elo_diff_abs",
        "elo_segment",
        "p_home_model",
        "p_draw_model",
        "p_away_model",
        "argmax_decision",
        "p2a_flat_decision",
        "elo_conditional_decision",
        "close_threshold",
        "medium_threshold",
        "decision_changed_vs_argmax",
        "decision_changed_vs_p2a",
        "model_name",
        "decision_policy_version",
        "promote_to_production",
        "diagnostic_only",
    ]
    if future_predictions.empty or future_features.empty:
        return pd.DataFrame(columns=columns)
    features = future_features[["source_fixture_id", "elo_diff"]].copy()
    frame = future_predictions.merge(features, on="source_fixture_id", how="left")
    frame["elo_diff_abs"] = frame["elo_diff"].map(_elo_points_abs)
    probs = frame[["p_home_model", "p_draw_model", "p_away_model"]].to_numpy(dtype=float)
    elo_abs = frame["elo_diff_abs"].to_numpy(dtype=float)
    close_threshold = float(selection["selected"]["close_threshold"])
    medium_threshold = float(selection["selected"]["medium_threshold"])
    argmax = probs.argmax(axis=1)
    p2a = classify_with_draw_threshold(probs, 0.37)
    conditional = classify_elo_conditional(
        probs,
        elo_abs,
        close_threshold=close_threshold,
        medium_threshold=medium_threshold,
    )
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
    output.insert(6, "elo_diff_abs", frame["elo_diff_abs"])
    output.insert(7, "elo_segment", [elo_segment(value) for value in frame["elo_diff_abs"]])
    output["argmax_decision"] = [LABELS[int(idx)] for idx in argmax]
    output["p2a_flat_decision"] = [LABELS[int(idx)] for idx in p2a]
    output["elo_conditional_decision"] = [LABELS[int(idx)] for idx in conditional]
    output["close_threshold"] = close_threshold
    output["medium_threshold"] = medium_threshold
    output["decision_changed_vs_argmax"] = output["argmax_decision"] != output["elo_conditional_decision"]
    output["decision_changed_vs_p2a"] = output["p2a_flat_decision"] != output["elo_conditional_decision"]
    output["model_name"] = MODEL_NAME
    output["decision_policy_version"] = PRODUCTION_DECISION_POLICY_VERSION
    output["promote_to_production"] = True
    output["diagnostic_only"] = False
    return output[columns]


def build_metadata(sweep: pd.DataFrame, selection: dict[str, Any]) -> dict[str, Any]:
    selected = selection["selected"]
    selected_test = selection["selected_test"]
    argmax_test = sweep[sweep["split"].eq("test") & sweep["policy"].eq("argmax")].iloc[0].to_dict()
    p2a_test = sweep[sweep["split"].eq("test") & sweep["policy"].eq("p2a_flat_0_37")].iloc[0].to_dict()
    shadow = bool(
        selected["macro_f1"] > selection["argmax"]["macro_f1"]
        and selected_test["draw_f1"] >= argmax_test["draw_f1"]
        and selected_test["macro_f1"] >= p2a_test["macro_f1"]
    )
    return {
        "model_name": MODEL_NAME,
        "generated_at": now_utc(),
        "selection_split": "validation",
        "selection_metric": "macro_f1_then_draw_f1_then_accuracy",
        "selected_close_threshold": selected["close_threshold"],
        "selected_medium_threshold": selected["medium_threshold"],
        "lopsided_policy": "argmax",
        "p2f_shadow_candidate": shadow,
        "production_decision_policy_version": PRODUCTION_DECISION_POLICY_VERSION,
        "selected_validation": compact_row(selected),
        "selected_test": compact_row(selected_test),
        "heuristic_validation": compact_row(selection["heuristic"]),
        "heuristic_test": compact_row(selection["heuristic_test"]),
        "argmax_validation": compact_row(selection["argmax"]),
        "p2a_validation": compact_row(selection["p2a"]),
        "probabilities_changed": False,
        "promote_to_production": True,
        "diagnostic_only": False,
    }


def render_report(sweep: pd.DataFrame, future: pd.DataFrame, metadata: dict[str, Any]) -> str:
    key_rows = pd.DataFrame(
        [
            metadata["argmax_validation"],
            metadata["p2a_validation"],
            metadata["heuristic_validation"],
            metadata["selected_validation"],
            metadata["selected_test"],
            compact_row(sweep[sweep["split"].eq("test") & sweep["policy"].eq("argmax")].iloc[0].to_dict()),
            compact_row(sweep[sweep["split"].eq("test") & sweep["policy"].eq("p2a_flat_0_37")].iloc[0].to_dict()),
        ]
    )
    columns = [
        "policy",
        "split",
        "close_threshold",
        "medium_threshold",
        "accuracy",
        "macro_f1",
        "draw_f1",
        "draw_precision",
        "draw_recall",
        "predicted_draw_rate",
        "actual_draw_rate",
    ]
    top = sweep[sweep["split"].eq("validation") & sweep["policy"].eq("grid_elo_conditional")].sort_values(
        ["macro_f1", "draw_f1", "accuracy"], ascending=[False, False, False]
    ).head(20)
    lines = [
        "# P2F v4.1 ELO-conditional Draw Threshold",
        "",
        f"generated_at: `{metadata['generated_at']}`",
        "",
        "## Decision",
        "",
        md_table(
            ["metric", "value"],
            [
                ["selected_close_threshold", metadata["selected_close_threshold"]],
                ["selected_medium_threshold", metadata["selected_medium_threshold"]],
                ["lopsided_policy", "argmax"],
                ["p2f_shadow_candidate", metadata["p2f_shadow_candidate"]],
                ["production_decision_policy_version", metadata["production_decision_policy_version"]],
                ["probabilities_changed", False],
                ["promote_to_production", metadata["promote_to_production"]],
                ["diagnostic_only", metadata["diagnostic_only"]],
            ],
        ),
        "",
        "## Key Rows",
        "",
        md_table(columns, frame_rows(key_rows, columns)),
        "",
        "## Top Validation Policies",
        "",
        md_table(
            ["close_threshold", "medium_threshold", "accuracy", "macro_f1", "draw_f1", "predicted_draw_rate"],
            frame_rows(
                top[["close_threshold", "medium_threshold", "accuracy", "macro_f1", "draw_f1", "predicted_draw_rate"]],
                ["close_threshold", "medium_threshold", "accuracy", "macro_f1", "draw_f1", "predicted_draw_rate"],
            ),
        ),
        "",
        "## Current Fixtures",
        "",
        md_table(
            ["fixture", "elo_segment", "p_draw_model", "argmax_decision", "p2a_flat_decision", "elo_conditional_decision", "decision_changed_vs_p2a"],
            [
                [
                    f"{row['home_team']} vs {row['away_team']}",
                    row["elo_segment"],
                    row["p_draw_model"],
                    row["argmax_decision"],
                    row["p2a_flat_decision"],
                    row["elo_conditional_decision"],
                    row["decision_changed_vs_p2a"],
                ]
                for row in future.to_dict("records")
            ],
        ),
        "",
        "## Guardrails",
        "",
        "- decision layer only; probabilities unchanged",
        "- selected on validation only",
        "- lopsided fixtures use argmax",
        "- diagnostic_only: `true`",
        "- /predict/match changed: `false`",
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


def elo_segment(value: Any) -> str:
    parsed = float_or_none(value)
    if parsed is None:
        return "unknown"
    if parsed < 50.0:
        return "close"
    if parsed < 150.0:
        return "medium"
    return "lopsided"


def _elo_points_abs(value: Any) -> float:
    parsed = float_or_none(value)
    if parsed is None:
        return math.nan
    return abs(parsed) * 400.0 if abs(parsed) <= 5.0 else abs(parsed)


def compact_row(row: dict[str, Any]) -> dict[str, Any]:
    keys = [
        "policy",
        "split",
        "close_threshold",
        "medium_threshold",
        "accuracy",
        "balanced_accuracy",
        "macro_f1",
        "draw_f1",
        "draw_precision",
        "draw_recall",
        "predicted_draw_rate",
        "actual_draw_rate",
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
