"""Draw-specific diagnostics and post-processing audit for v3.1.

This is validation-only. It does not retrain model weights and does not promote
any strategy to production.
"""

from __future__ import annotations

import json
import math
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from scripts import audit_model_calibration_temporal as temporal  # noqa: E402
from src.backtesting.metrics import compute_brier_score_1x2, compute_log_loss_1x2  # noqa: E402
from src.competition_scope import detect_tournament_scope  # noqa: E402
from src.config import DEFAULT_ENCODING  # noqa: E402

VALIDATION_DIR = PROJECT_ROOT / "validation"
REPORT_PATH = VALIDATION_DIR / "draw_postprocessing_report.md"
HOLDOUT_SCOPE_PATH = VALIDATION_DIR / "holdout_scope_audit.csv"
TASK_A_PATH = VALIDATION_DIR / "draw_probability_diagnostics.csv"
HISTOGRAM_PATH = VALIDATION_DIR / "draw_probability_histogram_20bins.csv"
HISTOGRAM_PNG_PATH = VALIDATION_DIR / "draw_probability_histogram_20bins.png"
FOLD_RESULTS_PATH = VALIDATION_DIR / "draw_postprocessing_fold_results.csv"
SUMMARY_PATH = VALIDATION_DIR / "draw_postprocessing_results.csv"

PROB_COLUMNS = ["prob_home_win", "prob_draw", "prob_away_win"]
OUTCOME_ORDER = ["home_win", "draw", "away_win"]
DRAW_BOOST_DELTAS = [0.02, 0.04, 0.06, 0.08, 0.10]
DRAW_THRESHOLDS = [0.25, 0.27, 0.29, 0.31, 0.33]
ECE_EDGES = np.array([0.0, 0.10, 0.20, 0.30, 0.40, 0.50, 0.60, 0.70, 0.80, 0.90, 1.000001])
HIST_EDGES = np.linspace(0.0, 1.0, 21)


@dataclass(frozen=True)
class IsotonicModel:
    block_ends: np.ndarray
    block_values: np.ndarray
    fallback_value: float


def main() -> None:
    VALIDATION_DIR.mkdir(parents=True, exist_ok=True)

    data = temporal.load_data()
    predictions = temporal.build_v31_predictions(data)
    predictions = temporal.add_match_segments(predictions, data["ratings"], data["enrichment"], data["official_2026"])
    evaluated = predictions[predictions["was_evaluated"] == True].copy()  # noqa: E712

    split_defs = {
        "expanding": temporal.build_expanding_window_splits(),
        "recent": temporal.build_recent_era_splits(),
        "strict_loto": temporal.build_strict_loto_splits(evaluated),
    }
    fold_holdout = build_fold_holdout(evaluated, split_defs)
    unique_holdout = fold_holdout.drop_duplicates("match_id").copy()

    scope = build_holdout_scope_audit(data, evaluated, fold_holdout, unique_holdout)
    scope.to_csv(HOLDOUT_SCOPE_PATH, index=False, encoding=DEFAULT_ENCODING)

    diagnostics = build_task_a_diagnostics(
        {
            "cv_fold_weighted_holdout": fold_holdout,
            "cv_unique_test_matches": unique_holdout,
            "global_mens_world_cup": evaluated,
        }
    )
    diagnostics.to_csv(TASK_A_PATH, index=False, encoding=DEFAULT_ENCODING)

    histogram = build_draw_histograms(
        {
            "cv_fold_weighted_holdout": fold_holdout,
            "cv_unique_test_matches": unique_holdout,
            "global_mens_world_cup": evaluated,
        }
    )
    histogram.to_csv(HISTOGRAM_PATH, index=False, encoding=DEFAULT_ENCODING)
    write_histogram_png(histogram[histogram["scope"] == "cv_fold_weighted_holdout"], HISTOGRAM_PNG_PATH)

    fold_results = evaluate_postprocessing(evaluated, split_defs)
    fold_results.to_csv(FOLD_RESULTS_PATH, index=False, encoding=DEFAULT_ENCODING)
    summary = summarize_postprocessing(fold_results)
    summary.to_csv(SUMMARY_PATH, index=False, encoding=DEFAULT_ENCODING)

    REPORT_PATH.write_text(build_report(scope, diagnostics, summary), encoding=DEFAULT_ENCODING)
    print(f"written: {HOLDOUT_SCOPE_PATH}")
    print(f"written: {TASK_A_PATH}")
    print(f"written: {HISTOGRAM_PATH}")
    print(f"written: {SUMMARY_PATH}")
    print(f"written: {REPORT_PATH}")


def build_fold_holdout(
    predictions: pd.DataFrame,
    split_defs: dict[str, list[temporal.SplitDef]],
) -> pd.DataFrame:
    frames = []
    for split_type, splits in split_defs.items():
        for split in splits:
            train = temporal.train_slice(predictions, split)
            test = temporal.test_slice(predictions, split)
            temporal.assert_no_split_leakage(split, train, test)
            current = test.copy()
            current["split_type"] = split_type
            current["split_id"] = split.split_id
            frames.append(current)
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()


def build_holdout_scope_audit(
    data: dict[str, pd.DataFrame],
    predictions: pd.DataFrame,
    fold_holdout: pd.DataFrame,
    unique_holdout: pd.DataFrame,
) -> pd.DataFrame:
    all_matches = data["matches_all"].copy()
    all_matches["detected_scope"] = all_matches["tournament_name"].map(detect_tournament_scope)
    removed = all_matches[all_matches["detected_scope"] != "mens_world_cup"].copy()
    previous_summary_path = PROJECT_ROOT / "data" / "processed" / "diagnostics" / "model_v31_backtest_summary.json"
    previous = {}
    if previous_summary_path.exists():
        previous = json.loads(previous_summary_path.read_text(encoding=DEFAULT_ENCODING)).get("v31", {})
    current_summary_path = PROJECT_ROOT / "validation" / "calibration_strategy_results.csv"
    current_summary = pd.read_csv(current_summary_path, encoding=DEFAULT_ENCODING) if current_summary_path.exists() else pd.DataFrame()
    current_base = current_summary[current_summary["candidate"] == "v3_1_base"].head(1)
    current_brier = float(current_base["brier"].iloc[0]) if not current_base.empty else np.nan
    current_log_loss = float(current_base["log_loss"].iloc[0]) if not current_base.empty else np.nan
    current_ece = float(current_base["ece"].iloc[0]) if not current_base.empty else np.nan

    rows = [
        {
            "scope_name": "previous_global_v31_baseline",
            "source": "data/processed/diagnostics/model_v31_backtest_summary.json",
            "match_scope": "load_worldcup_csv('matches'); no mens-only filter",
            "split_protocol": "single global static-snapshot backtest",
            "folds": 1,
            "rows_evaluated": int(previous.get("evaluated_matches", len(all_matches))),
            "unique_matches": int(previous.get("evaluated_matches", len(all_matches))),
            "years": years_label(all_matches),
            "brier_score": previous.get("brier_score"),
            "log_loss": previous.get("log_loss"),
            "ece": previous.get("calibration_error"),
            "validation_set_changed_vs_previous": False,
            "leakage_removed": False,
            "leakage_note": "Static current ratings/features were used.",
        },
        {
            "scope_name": "current_v31_base_reported_cv16_mean",
            "source": "validation/calibration_strategy_results.csv + validation/temporal_cv_results.csv",
            "match_scope": "mens_world_cup only from data/processed/matches.csv",
            "split_protocol": "6 expanding + 3 recent + 7 strict_loto folds; metric is unweighted fold mean",
            "folds": 16,
            "rows_evaluated": int(len(fold_holdout)),
            "unique_matches": int(unique_holdout["match_id"].nunique()),
            "years": years_label(unique_holdout),
            "brier_score": current_brier,
            "log_loss": current_log_loss,
            "ece": current_ece,
            "validation_set_changed_vs_previous": True,
            "leakage_removed": False,
            "leakage_note": "Train/test year overlap is checked, but base probabilities still inherit current-snapshot feature leakage risk.",
        },
        {
            "scope_name": "current_global_mens_world_cup_diagnostic",
            "source": "scripts/audit_model_calibration_temporal.py::filter_mens_world_cup_matches",
            "match_scope": "mens_world_cup only, all available tournaments",
            "split_protocol": "single global diagnostic, not the 0.556 fold-mean metric",
            "folds": 1,
            "rows_evaluated": int(len(predictions)),
            "unique_matches": int(predictions["match_id"].nunique()),
            "years": years_label(predictions),
            **metrics(predictions),
            "validation_set_changed_vs_previous": True,
            "leakage_removed": False,
            "leakage_note": "This removes non-men's WC scope, not leakage-risk matches.",
        },
        {
            "scope_name": "removed_from_previous_by_scope_filter",
            "source": "data/processed/matches.csv",
            "match_scope": sorted_label(removed["detected_scope"].dropna().unique()),
            "split_protocol": "removed before current v3.2 audit predictions",
            "folds": 0,
            "rows_evaluated": int(len(removed)),
            "unique_matches": int(removed["match_id"].nunique()) if "match_id" in removed.columns else int(len(removed)),
            "years": years_label(removed),
            "brier_score": np.nan,
            "log_loss": np.nan,
            "ece": np.nan,
            "validation_set_changed_vs_previous": True,
            "leakage_removed": False,
            "leakage_note": "Rows were removed by competition scope, not because leakage was proven row-by-row.",
        },
    ]
    return pd.DataFrame(rows)


def build_task_a_diagnostics(scopes: dict[str, pd.DataFrame]) -> pd.DataFrame:
    rows = []
    for scope, df in scopes.items():
        if df.empty:
            continue
        draw_matches = df[df["actual_result"] == "draw"]
        max_idx = df["prob_draw"].idxmax()
        max_row = df.loc[max_idx]
        rows.extend(
            [
                metric_row(scope, "n_matches", len(df)),
                metric_row(scope, "n_actual_draws", len(draw_matches)),
                metric_row(scope, "max_draw_probability", float(df["prob_draw"].max())),
                metric_row(scope, "p90_draw_probability", float(df["prob_draw"].quantile(0.90))),
                metric_row(scope, "mean_draw_probability_on_actual_draws", float(draw_matches["prob_draw"].mean())),
                metric_row(scope, "mean_home_probability_on_actual_draws", float(draw_matches["prob_home_win"].mean())),
                metric_row(scope, "mean_away_probability_on_actual_draws", float(draw_matches["prob_away_win"].mean())),
                metric_row(scope, "max_draw_probability_match_id", max_row.get("match_id")),
                metric_row(scope, "max_draw_probability_fixture", f"{max_row.get('home_team_name')} vs {max_row.get('away_team_name')}"),
                metric_row(scope, "max_draw_probability_actual_result", max_row.get("actual_result")),
                metric_row(scope, "argmax_draw_predictions", int((df["predicted_result"] == "draw").sum())),
            ]
        )
    return pd.DataFrame(rows)


def build_draw_histograms(scopes: dict[str, pd.DataFrame]) -> pd.DataFrame:
    rows = []
    for scope, df in scopes.items():
        values = pd.to_numeric(df["prob_draw"], errors="coerce").dropna().to_numpy()
        counts, edges = np.histogram(values, bins=HIST_EDGES)
        for idx, count in enumerate(counts):
            left = float(edges[idx])
            right = float(edges[idx + 1])
            rows.append(
                {
                    "scope": scope,
                    "bin": f"{left:.2f}-{right:.2f}",
                    "bin_left": left,
                    "bin_right": right,
                    "n": int(count),
                    "share": round(float(count / len(values)), 6) if len(values) else 0.0,
                }
            )
    return pd.DataFrame(rows)


def evaluate_postprocessing(
    predictions: pd.DataFrame,
    split_defs: dict[str, list[temporal.SplitDef]],
) -> pd.DataFrame:
    rows = []
    for split_type, splits in split_defs.items():
        for split in splits:
            train = temporal.train_slice(predictions, split)
            test = temporal.test_slice(predictions, split)
            temporal.assert_no_split_leakage(split, train, test)
            rows.append(strategy_row(split_type, split, "baseline_argmax", "", train, test, prob_array(test), None))
            for delta in DRAW_BOOST_DELTAS:
                rows.append(
                    strategy_row(
                        split_type,
                        split,
                        "B1_draw_boost_additive",
                        f"delta={delta:.2f}",
                        train,
                        test,
                        apply_draw_boost(prob_array(test), delta),
                        None,
                    )
                )
            for threshold in DRAW_THRESHOLDS:
                rows.append(
                    strategy_row(
                        split_type,
                        split,
                        "B2_threshold_adjustment",
                        f"threshold={threshold:.2f}",
                        train,
                        test,
                        prob_array(test),
                        threshold,
                    )
                )
            iso = fit_draw_isotonic(train)
            rows.append(
                strategy_row(
                    split_type,
                    split,
                    "B3_draw_isotonic_column",
                    "crossfit_train_split",
                    train,
                    test,
                    apply_draw_isotonic(prob_array(test), iso),
                    None,
                )
            )
    return pd.DataFrame(rows)


def strategy_row(
    split_type: str,
    split: temporal.SplitDef,
    strategy: str,
    parameter: str,
    train: pd.DataFrame,
    test: pd.DataFrame,
    probs: np.ndarray,
    draw_threshold: float | None,
) -> dict[str, Any]:
    adjusted = assign_probabilities(test, probs, draw_threshold=draw_threshold)
    return {
        "split_type": split_type,
        "split_id": split.split_id,
        "strategy": strategy,
        "parameter": parameter,
        "train_matches": int(len(train)),
        "test_matches": int(len(test)),
        **metrics(adjusted),
    }


def summarize_postprocessing(fold_results: pd.DataFrame) -> pd.DataFrame:
    metric_cols = [
        "draw_precision",
        "draw_recall",
        "draw_f1",
        "brier_score",
        "log_loss",
        "ece",
        "home_precision",
        "home_recall",
        "home_f1",
        "away_precision",
        "away_recall",
        "away_f1",
        "non_draw_accuracy",
    ]
    rows = []
    baseline = fold_results[fold_results["strategy"] == "baseline_argmax"][metric_cols].mean(numeric_only=True)
    for (strategy, parameter), group in fold_results.groupby(["strategy", "parameter"], dropna=False):
        means = group[metric_cols].mean(numeric_only=True)
        brier_delta = float(means["brier_score"] - baseline["brier_score"])
        home_f1_delta = float(means["home_f1"] - baseline["home_f1"])
        away_f1_delta = float(means["away_f1"] - baseline["away_f1"])
        non_draw_accuracy_delta = float(means["non_draw_accuracy"] - baseline["non_draw_accuracy"])
        rows.append(
            {
                "strategy": strategy,
                "parameter": parameter,
                "folds": int(len(group)),
                "draw_precision": round(float(means["draw_precision"]), 6),
                "draw_recall": round(float(means["draw_recall"]), 6),
                "draw_f1": round(float(means["draw_f1"]), 6),
                "brier_score": round(float(means["brier_score"]), 6),
                "brier_delta_vs_baseline": round(brier_delta, 6),
                "log_loss": round(float(means["log_loss"]), 6),
                "ece": round(float(means["ece"]), 6),
                "home_f1": round(float(means["home_f1"]), 6),
                "home_f1_delta_vs_baseline": round(home_f1_delta, 6),
                "away_f1": round(float(means["away_f1"]), 6),
                "away_f1_delta_vs_baseline": round(away_f1_delta, 6),
                "non_draw_accuracy": round(float(means["non_draw_accuracy"]), 6),
                "non_draw_accuracy_delta_vs_baseline": round(non_draw_accuracy_delta, 6),
                "degrades_home_away_prediction": bool(
                    home_f1_delta < -1e-12 or away_f1_delta < -1e-12 or non_draw_accuracy_delta < -1e-12
                ),
                "passes_session_gate": bool(
                    means["draw_f1"] >= 0.15 and brier_delta <= 0.005 and means["ece"] <= 0.08
                ),
            }
        )
    return pd.DataFrame(rows).sort_values(["passes_session_gate", "draw_f1", "brier_delta_vs_baseline"], ascending=[False, False, True])


def metrics(df: pd.DataFrame) -> dict[str, float]:
    y_true = df["actual_result"].astype(str).tolist()
    y_prob = probability_records(df)
    return {
        "accuracy": round(float((df["actual_result"] == df["predicted_result"]).mean()), 6) if len(df) else 0.0,
        "draw_precision": class_precision(df, "draw"),
        "draw_recall": class_recall(df, "draw"),
        "draw_f1": class_f1(df, "draw"),
        "brier_score": compute_brier_score_1x2(y_true, y_prob),
        "log_loss": compute_log_loss_1x2(y_true, y_prob),
        "ece": ece(df),
        "home_precision": class_precision(df, "home_win"),
        "home_recall": class_recall(df, "home_win"),
        "home_f1": class_f1(df, "home_win"),
        "away_precision": class_precision(df, "away_win"),
        "away_recall": class_recall(df, "away_win"),
        "away_f1": class_f1(df, "away_win"),
        "non_draw_accuracy": non_draw_accuracy(df),
    }


def class_precision(df: pd.DataFrame, label: str) -> float:
    predicted = df["predicted_result"] == label
    actual = df["actual_result"] == label
    denom = int(predicted.sum())
    return round(float((actual & predicted).sum() / denom), 6) if denom else 0.0


def class_recall(df: pd.DataFrame, label: str) -> float:
    predicted = df["predicted_result"] == label
    actual = df["actual_result"] == label
    denom = int(actual.sum())
    return round(float((actual & predicted).sum() / denom), 6) if denom else 0.0


def class_f1(df: pd.DataFrame, label: str) -> float:
    precision = class_precision(df, label)
    recall = class_recall(df, label)
    return round(float(2 * precision * recall / (precision + recall)), 6) if precision + recall else 0.0


def non_draw_accuracy(df: pd.DataFrame) -> float:
    non_draw = df[df["actual_result"].isin(["home_win", "away_win"])]
    return round(float((non_draw["actual_result"] == non_draw["predicted_result"]).mean()), 6) if len(non_draw) else 0.0


def ece(df: pd.DataFrame) -> float:
    if df.empty:
        return 0.0
    confidence = predicted_class_confidence(df)
    correct = (df["actual_result"] == df["predicted_result"]).astype(float).to_numpy()
    total = 0.0
    for idx in range(len(ECE_EDGES) - 1):
        mask = (confidence >= ECE_EDGES[idx]) & (confidence < ECE_EDGES[idx + 1])
        if not mask.any():
            continue
        total += float(mask.mean()) * abs(float(confidence[mask].mean()) - float(correct[mask].mean()))
    return round(total, 6)


def predicted_class_confidence(df: pd.DataFrame) -> np.ndarray:
    lookup = {
        "home_win": df["prob_home_win"].to_numpy(dtype=float),
        "draw": df["prob_draw"].to_numpy(dtype=float),
        "away_win": df["prob_away_win"].to_numpy(dtype=float),
    }
    labels = df["predicted_result"].astype(str).tolist()
    return np.array([lookup.get(label, lookup["draw"])[idx] for idx, label in enumerate(labels)], dtype=float)


def probability_records(df: pd.DataFrame) -> list[dict[str, float]]:
    return [
        {
            "home_win": float(row.prob_home_win),
            "draw": float(row.prob_draw),
            "away_win": float(row.prob_away_win),
        }
        for row in df.itertuples(index=False)
    ]


def assign_probabilities(
    df: pd.DataFrame,
    probs: np.ndarray,
    *,
    draw_threshold: float | None = None,
) -> pd.DataFrame:
    output = df.copy()
    probs = normalize_prob_array(probs)
    output[PROB_COLUMNS] = probs
    labels = []
    for home, draw, away in probs:
        if draw_threshold is not None and draw > draw_threshold:
            labels.append("draw")
        else:
            labels.append(OUTCOME_ORDER[int(np.argmax([home, draw, away]))])
    output["predicted_result"] = labels
    output["is_correct"] = output["actual_result"] == output["predicted_result"]
    return output


def prob_array(df: pd.DataFrame) -> np.ndarray:
    return normalize_prob_array(df[PROB_COLUMNS].to_numpy(dtype=float))


def normalize_prob_array(probs: np.ndarray) -> np.ndarray:
    values = np.clip(np.asarray(probs, dtype=float), 1e-12, 1.0)
    totals = values.sum(axis=1, keepdims=True)
    totals = np.where(totals <= 0, 1.0, totals)
    return values / totals


def apply_draw_boost(probs: np.ndarray, delta: float) -> np.ndarray:
    output = probs.copy()
    output[:, 1] = output[:, 1] + delta
    return normalize_prob_array(output)


def fit_draw_isotonic(train: pd.DataFrame) -> IsotonicModel:
    x = pd.to_numeric(train["prob_draw"], errors="coerce").to_numpy(dtype=float)
    y = (train["actual_result"] == "draw").astype(float).to_numpy(dtype=float)
    valid = np.isfinite(x) & np.isfinite(y)
    x = x[valid]
    y = y[valid]
    fallback = float(y.mean()) if len(y) else 0.0
    if len(np.unique(x)) < 2:
        return IsotonicModel(np.array([1.0]), np.array([fallback]), fallback)

    order = np.argsort(x)
    x_sorted = x[order]
    y_sorted = y[order]
    unique_x, inverse = np.unique(x_sorted, return_inverse=True)
    weights = np.bincount(inverse).astype(float)
    sums = np.bincount(inverse, weights=y_sorted).astype(float)
    values = sums / weights

    blocks: list[dict[str, float]] = []
    for value, weight, end in zip(values, weights, unique_x, strict=False):
        blocks.append({"value": float(value), "weight": float(weight), "end": float(end)})
        while len(blocks) >= 2 and blocks[-2]["value"] > blocks[-1]["value"]:
            right = blocks.pop()
            left = blocks.pop()
            weight_sum = left["weight"] + right["weight"]
            merged = {
                "value": (left["value"] * left["weight"] + right["value"] * right["weight"]) / weight_sum,
                "weight": weight_sum,
                "end": right["end"],
            }
            blocks.append(merged)
    block_ends = np.array([block["end"] for block in blocks], dtype=float)
    block_values = np.clip(np.array([block["value"] for block in blocks], dtype=float), 1e-6, 0.999999)
    return IsotonicModel(block_ends, block_values, fallback)


def apply_draw_isotonic(probs: np.ndarray, model: IsotonicModel) -> np.ndarray:
    output = probs.copy()
    idx = np.searchsorted(model.block_ends, output[:, 1], side="left")
    idx = np.clip(idx, 0, len(model.block_values) - 1)
    output[:, 1] = model.block_values[idx]
    return normalize_prob_array(output)


def write_histogram_png(rows: pd.DataFrame, path: Path) -> None:
    width, height = 720, 360
    image = np.full((height, width, 3), 255, dtype=np.uint8)
    counts = pd.to_numeric(rows["n"], errors="coerce").fillna(0).to_numpy(dtype=float)
    max_value = max(float(counts.max()) if len(counts) else 0.0, 1.0)
    bar_width = max(2, int((width - 80) / max(len(counts), 1)))
    for idx, value in enumerate(counts):
        x0 = 40 + idx * bar_width
        x1 = min(width - 20, x0 + bar_width - 2)
        y1 = height - 40
        y0 = int(y1 - (float(value) / max_value) * (height - 80))
        image[y0:y1, x0:x1] = (38, 117, 163)
    temporal.write_png(path, image)


def build_report(scope: pd.DataFrame, diagnostics: pd.DataFrame, summary: pd.DataFrame) -> str:
    primary = diagnostics[diagnostics["scope"] == "cv_fold_weighted_holdout"]
    best = summary.sort_values(["passes_session_gate", "draw_f1", "brier_delta_vs_baseline"], ascending=[False, False, True]).head(5)
    accepted = summary[summary["passes_session_gate"]]
    accepted_text = "None"
    if not accepted.empty:
        row = accepted.sort_values(["draw_f1", "brier_delta_vs_baseline"], ascending=[False, True]).iloc[0]
        accepted_text = f"{row['strategy']} {row['parameter']}"
    return f"""# Draw Post-Processing Audit

## Holdout Scope

{markdown_table(scope)}

## Task A

{markdown_table(primary)}

## Best Strategy Rows

{markdown_table(best)}

## Gate Result

Best row passing draw_F1 >= 0.15, Brier delta <= +0.005 and ECE <= 0.08: {accepted_text}.
"""


def metric_row(scope: str, metric: str, value: Any) -> dict[str, Any]:
    return {"scope": scope, "metric": metric, "value": value}


def years_label(df: pd.DataFrame) -> str:
    if df.empty or "year" not in df.columns:
        if "tournament_id" in df.columns:
            extracted = df["tournament_id"].astype(str).str.extract(r"((?:19|20)\d{2})")[0]
            years = sorted(pd.to_numeric(extracted, errors="coerce").dropna().astype(int).unique())
            return ",".join(str(year) for year in years)
        return ""
    years = sorted(pd.to_numeric(df["year"], errors="coerce").dropna().astype(int).unique())
    return ",".join(str(year) for year in years)


def sorted_label(values: Any) -> str:
    return ",".join(str(value) for value in sorted(values))


def markdown_table(df: pd.DataFrame) -> str:
    if df.empty:
        return "_No rows._"
    table = df.copy()
    for column in table.columns:
        table[column] = table[column].map(format_cell)
    columns = list(table.columns)
    header = "| " + " | ".join(columns) + " |"
    separator = "| " + " | ".join(["---"] * len(columns)) + " |"
    body = ["| " + " | ".join(str(row[column]) for column in columns) + " |" for _, row in table.iterrows()]
    return "\n".join([header, separator, *body])


def format_cell(value: Any) -> str:
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return ""
    if isinstance(value, float):
        return f"{value:.6f}".rstrip("0").rstrip(".")
    text = str(value)
    return text.replace("|", "/")


if __name__ == "__main__":
    main()
