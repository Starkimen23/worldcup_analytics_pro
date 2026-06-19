"""Train and compare leakage-safe P1A 1X2 softmax candidates.

The script performs cumulative feature ablations on the same temporal rows as
the v4.1-equivalent baseline.  Current market snapshots are intentionally not
eligible for any historical candidate.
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
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from common import probability_metrics  # noqa: E402

FEATURE_STORE_PATH = PROJECT_ROOT / "data" / "processed" / "v4_2" / "match_feature_store_p1a_asof.csv"
OUTPUT_DIR = PROJECT_ROOT / "data" / "processed" / "v4_2"
REPORT_DIR = PROJECT_ROOT / "reports" / "p1a"
MODEL_DIR = PROJECT_ROOT / "models" / "v4_2"
METRICS_CSV = OUTPUT_DIR / "v4_2_ablation_metrics.csv"
CLASS_METRICS_CSV = OUTPUT_DIR / "v4_2_class_metrics.csv"
PREDICTIONS_CSV = OUTPUT_DIR / "v4_2_predictions.csv"
REPORT_JSON = REPORT_DIR / "v4_2_model_comparison.json"
REPORT_MD = REPORT_DIR / "v4_2_model_comparison.md"
MODEL_PATH = MODEL_DIR / "v4_2_p1a_candidate.json"
OFFICIAL_V41_PREDICTIONS = PROJECT_ROOT / "data" / "processed" / "v4" / "diagnostics" / "v4_1_weighted_softmax_predictions.csv"

LABELS = ["home_win", "draw", "away_win"]
CLASS_WEIGHTS = np.array([0.82, 1.55, 1.10], dtype=float)

BASE_FEATURES = [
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
DECAY_FEATURES = [
    "weighted_points_diff_5",
    "weighted_points_diff_10",
    "weighted_goal_diff_5",
    "weighted_goal_diff_10",
    "recency_weighted_form_diff",
]
ATTACK_DEFENSE_FEATURES = [
    "attack_form_home",
    "attack_form_away",
    "defense_form_home",
    "defense_form_away",
    "clean_sheet_diff",
    "failed_to_score_diff",
]
OPPONENT_ADJUSTED_FEATURES = [
    "opponent_adjusted_points_diff",
    "opponent_adjusted_goal_diff",
    "result_vs_elo_expectation_diff",
    "goals_for_vs_expected_diff",
    "goals_against_vs_expected_diff",
]
FIFA_FEATURES = ["fifa_rank_diff", "fifa_points_diff", "fifa_rank_missing", "fifa_points_missing"]
XG_FEATURES = [
    "xg_for_home",
    "xg_against_home",
    "xg_for_away",
    "xg_against_away",
    "shots_for_home",
    "shots_for_away",
    "xg_coverage",
]

ABLATIONS = {
    "baseline_v4_1_features": BASE_FEATURES,
    "plus_decay_form": BASE_FEATURES + DECAY_FEATURES,
    "plus_attack_defense": BASE_FEATURES + DECAY_FEATURES + ATTACK_DEFENSE_FEATURES,
    "plus_opponent_adjusted": BASE_FEATURES + DECAY_FEATURES + ATTACK_DEFENSE_FEATURES + OPPONENT_ADJUSTED_FEATURES,
    "plus_fifa_asof": BASE_FEATURES + DECAY_FEATURES + ATTACK_DEFENSE_FEATURES + OPPONENT_ADJUSTED_FEATURES + FIFA_FEATURES,
    "plus_xg_asof": BASE_FEATURES + DECAY_FEATURES + ATTACK_DEFENSE_FEATURES + OPPONENT_ADJUSTED_FEATURES + FIFA_FEATURES + XG_FEATURES,
}


def main() -> None:
    parser = argparse.ArgumentParser(description="Train P1A v4.2 1X2 candidates.")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--epochs", type=int, default=650)
    parser.add_argument("--learning-rate", type=float, default=0.07)
    parser.add_argument("--l2", type=float, default=0.015)
    args = parser.parse_args()
    if args.dry_run:
        print(
            {
                "dry_run": True,
                "input": FEATURE_STORE_PATH.relative_to(PROJECT_ROOT).as_posix(),
                "ablations": {key: len(value) for key, value in ABLATIONS.items()},
                "outputs": [
                    REPORT_MD.relative_to(PROJECT_ROOT).as_posix(),
                    REPORT_JSON.relative_to(PROJECT_ROOT).as_posix(),
                    MODEL_PATH.relative_to(PROJECT_ROOT).as_posix(),
                ],
            }
        )
        return
    frame = pd.read_csv(FEATURE_STORE_PATH, low_memory=False)
    result = train_and_compare(frame, epochs=args.epochs, learning_rate=args.learning_rate, l2=args.l2)
    write_outputs(result, args)


def train_and_compare(
    feature_store: pd.DataFrame,
    *,
    epochs: int = 650,
    learning_rate: float = 0.07,
    l2: float = 0.015,
) -> dict[str, Any]:
    dataset = build_dataset(feature_store)
    split_frames = split_temporally(dataset)
    metrics_rows: list[dict[str, Any]] = []
    class_rows: list[dict[str, Any]] = []
    all_predictions: list[dict[str, Any]] = []
    fitted: dict[str, dict[str, Any]] = {}

    for model_name, feature_names in ABLATIONS.items():
        train = split_frames["train"]
        means = train[feature_names].mean().to_numpy(dtype=float)
        stds = train[feature_names].std(ddof=0).replace(0, 1.0).fillna(1.0).to_numpy(dtype=float)
        x_train = design_matrix(train, feature_names, means, stds)
        y_train = train["label"].to_numpy(dtype=int)
        weights = train_weighted_softmax(x_train, y_train, epochs, learning_rate, l2)
        validation = split_frames["validation"]
        validation_probs_uncalibrated = predict_proba(weights, design_matrix(validation, feature_names, means, stds))
        temperature = select_temperature(validation["label"].to_numpy(dtype=int), validation_probs_uncalibrated)
        fitted[model_name] = {
            "weights": weights,
            "means": means,
            "stds": stds,
            "feature_names": feature_names,
            "temperature": temperature,
        }
        for split_name, split in split_frames.items():
            x = design_matrix(split, feature_names, means, stds)
            probs = predict_proba(weights, x, temperature=1.0 if split_name == "train" else temperature)
            prediction_rows = prediction_rows_for(split, probs, model_name, split_name)
            metrics = probability_metrics(prediction_rows)
            metrics_rows.append(
                {
                    "model": model_name,
                    "split": split_name,
                    "features": len(feature_names),
                    "temperature": 1.0 if split_name == "train" else temperature,
                    **metrics,
                    "market_snapshot_used": False,
                    "strict_point_in_time": True,
                }
            )
            class_rows.extend(class_metrics(split["label"].to_numpy(dtype=int), probs, model_name, split_name))
            if split_name in {"validation", "test"}:
                all_predictions.extend(prediction_rows)

    metrics_frame = pd.DataFrame(metrics_rows)
    comparison = promotion_decision(metrics_frame)
    selected_name = comparison["selected_model"]
    selected = fitted[selected_name]
    official_comparison = compare_official_v41(pd.DataFrame(all_predictions), selected_name)
    if official_comparison:
        artifact_checks = {
            f"{row['split']}_{metric}_vs_official_v4_1": bool(row[f"candidate_{metric}"] < row[f"official_v4_1_{metric}"])
            for row in official_comparison
            for metric in ("log_loss", "brier_score", "ece")
        }
        comparison["official_v4_1_artifact_checks"] = artifact_checks
        comparison["promotable"] = bool(comparison["promotable"] and all(artifact_checks.values()))
        comparison["decision"] = "candidate_passed_not_default" if comparison["promotable"] else "do_not_promote_keep_v4_1_default"
    return {
        "dataset": dataset,
        "splits": split_frames,
        "metrics": metrics_frame,
        "class_metrics": pd.DataFrame(class_rows),
        "predictions": pd.DataFrame(all_predictions),
        "fitted": fitted,
        "selected_name": selected_name,
        "selected": selected,
        "promotion": comparison,
        "official_v4_1_common_comparison": official_comparison,
    }


def build_dataset(feature_store: pd.DataFrame) -> pd.DataFrame:
    f = feature_store.copy()
    f["match_date_parsed"] = pd.to_datetime(f["match_date"], errors="coerce")
    f = f.dropna(subset=["match_date_parsed"])
    f = f[f["result"].isin(LABELS)].copy()
    f["year"] = f["match_date_parsed"].dt.year.astype(int)
    f["label"] = f["result"].map({label: idx for idx, label in enumerate(LABELS)}).astype(int)
    days_home = pd.to_numeric(f["days_since_last_match_home"], errors="coerce").fillna(30.0).clip(lower=0)
    days_away = pd.to_numeric(f["days_since_last_match_away"], errors="coerce").fillna(30.0).clip(lower=0)
    numeric = lambda name, default=0.0: pd.to_numeric(f[name], errors="coerce").fillna(default)  # noqa: E731
    f["elo_diff"] = numeric("elo_diff_pre") / 400.0
    f["form_points_diff"] = (numeric("last_10_points_home") - numeric("last_10_points_away")) / 30.0
    f["form_goal_diff"] = (numeric("goal_diff_last_10_home") - numeric("goal_diff_last_10_away")) / 30.0
    f["opponent_elo_diff"] = (numeric("average_opponent_elo_last_10_home", 1500.0) - numeric("average_opponent_elo_last_10_away", 1500.0)) / 400.0
    f["rest_diff"] = (np.log1p(days_home) - np.log1p(days_away)) / 4.0
    f["is_neutral"] = f["neutral"].map(_bool_float)
    f["is_friendly"] = f["is_friendly"].map(_bool_float)
    f["is_qualifier"] = f["is_qualifier"].map(_bool_float)
    f["is_major_tournament"] = f["is_major_tournament"].map(_bool_float)
    f["weighted_points_diff_5"] = (numeric("weighted_points_last_5_home") - numeric("weighted_points_last_5_away")) / 3.0
    f["weighted_points_diff_10"] = (numeric("weighted_points_last_10_home") - numeric("weighted_points_last_10_away")) / 3.0
    f["weighted_goal_diff_5"] = (numeric("weighted_goal_diff_last_5_home") - numeric("weighted_goal_diff_last_5_away")) / 3.0
    f["weighted_goal_diff_10"] = (numeric("weighted_goal_diff_last_10_home") - numeric("weighted_goal_diff_last_10_away")) / 3.0
    f["recency_weighted_form_diff"] = (numeric("recency_weighted_form_home") - numeric("recency_weighted_form_away")) / 4.0
    f["attack_form_home"] = numeric("attack_form_last_10_home") / 3.0
    f["attack_form_away"] = numeric("attack_form_last_10_away") / 3.0
    f["defense_form_home"] = numeric("defense_form_last_10_home") / 3.0
    f["defense_form_away"] = numeric("defense_form_last_10_away") / 3.0
    f["clean_sheet_diff"] = numeric("clean_sheet_rate_last_10_home") - numeric("clean_sheet_rate_last_10_away")
    f["failed_to_score_diff"] = numeric("failed_to_score_rate_last_10_home") - numeric("failed_to_score_rate_last_10_away")
    f["opponent_adjusted_points_diff"] = (numeric("opponent_adjusted_points_last_10_home") - numeric("opponent_adjusted_points_last_10_away")) / 30.0
    f["opponent_adjusted_goal_diff"] = (numeric("opponent_adjusted_goal_diff_last_10_home") - numeric("opponent_adjusted_goal_diff_last_10_away")) / 30.0
    f["result_vs_elo_expectation_diff"] = numeric("result_vs_elo_expectation_last_10_home") - numeric("result_vs_elo_expectation_last_10_away")
    f["goals_for_vs_expected_diff"] = (numeric("goals_for_vs_expected_by_elo_home") - numeric("goals_for_vs_expected_by_elo_away")) / 3.0
    f["goals_against_vs_expected_diff"] = (numeric("goals_against_vs_expected_by_elo_home") - numeric("goals_against_vs_expected_by_elo_away")) / 3.0
    f["fifa_rank_diff"] = numeric("fifa_rank_diff") / 100.0
    f["fifa_points_diff"] = numeric("fifa_points_diff") / 500.0
    f["fifa_rank_missing"] = f["fifa_rank_missing_flag"].map(_bool_float)
    f["fifa_points_missing"] = f["fifa_points_missing_flag"].map(_bool_float)
    f["xg_for_home"] = numeric("xg_for_asof_home") / 3.0
    f["xg_against_home"] = numeric("xg_against_asof_home") / 3.0
    f["xg_for_away"] = numeric("xg_for_asof_away") / 3.0
    f["xg_against_away"] = numeric("xg_against_asof_away") / 3.0
    f["shots_for_home"] = numeric("shots_for_asof_home") / 20.0
    f["shots_for_away"] = numeric("shots_for_asof_away") / 20.0
    f["xg_coverage"] = f["xg_coverage_flag"].map(_bool_float)
    return f.sort_values(["match_date_parsed", "match_id"]).reset_index(drop=True)


def split_temporally(dataset: pd.DataFrame) -> dict[str, pd.DataFrame]:
    splits = {
        "train": dataset[dataset["year"] < 2010].copy(),
        "validation": dataset[(dataset["year"] >= 2010) & (dataset["year"] < 2018)].copy(),
        "test": dataset[dataset["year"] >= 2018].copy(),
    }
    if any(split.empty for split in splits.values()):
        raise ValueError("P1A requires non-empty train <2010, validation 2010-2017, and test >=2018 splits.")
    return splits


def design_matrix(frame: pd.DataFrame, features: list[str], means: np.ndarray, stds: np.ndarray) -> np.ndarray:
    raw = frame[features].fillna(0.0).to_numpy(dtype=float)
    x = (raw - means) / stds
    return np.concatenate([np.ones((len(x), 1)), x], axis=1)


def train_weighted_softmax(x: np.ndarray, y: np.ndarray, epochs: int, learning_rate: float, l2: float) -> np.ndarray:
    weights = np.zeros((x.shape[1], len(LABELS)), dtype=float)
    y_onehot = np.eye(len(LABELS))[y]
    sample_weights = CLASS_WEIGHTS[y]
    normalizer = float(sample_weights.sum())
    previous_loss = float("inf")
    stable_epochs = 0
    for epoch in range(epochs):
        probs = softmax(x @ weights)
        error = (probs - y_onehot) * sample_weights[:, None]
        grad = (x.T @ error) / normalizer
        grad[1:] += l2 * weights[1:]
        weights -= learning_rate * grad
        if epoch % 25 == 0 or epoch == epochs - 1:
            loss = -float(np.sum(sample_weights * np.log(np.maximum(probs[np.arange(len(y)), y], 1e-12))) / normalizer)
            loss += 0.5 * l2 * float(np.sum(weights[1:] ** 2))
            if abs(previous_loss - loss) < 1e-7:
                stable_epochs += 1
                if stable_epochs >= 3:
                    break
            else:
                stable_epochs = 0
            previous_loss = loss
    return weights


def predict_proba(weights: np.ndarray, x: np.ndarray, temperature: float = 1.0) -> np.ndarray:
    return softmax((x @ weights) / max(float(temperature), 1e-6))


def softmax(logits: np.ndarray) -> np.ndarray:
    shifted = logits - logits.max(axis=1, keepdims=True)
    exps = np.exp(shifted)
    return exps / exps.sum(axis=1, keepdims=True)


def select_temperature(y: np.ndarray, uncalibrated_probs: np.ndarray) -> float:
    logits = np.log(np.clip(uncalibrated_probs, 1e-12, 1.0))
    candidates = np.arange(0.60, 1.81, 0.05)
    return float(min(candidates, key=lambda temp: _log_loss(y, softmax(logits / temp))))


def _log_loss(y: np.ndarray, probs: np.ndarray) -> float:
    return float(-np.log(np.maximum(probs[np.arange(len(y)), y], 1e-12)).mean())


def prediction_rows_for(frame: pd.DataFrame, probs: np.ndarray, model: str, split: str) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for idx, (_, item) in enumerate(frame.iterrows()):
        rows.append(
            {
                "model": model,
                "split": split,
                "match_id": int(item["match_id"]),
                "match_date": str(item["match_date"]),
                "home_team": str(item["home_team"]),
                "away_team": str(item["away_team"]),
                "actual_result": str(item["result"]),
                "prob_home_win": round(float(probs[idx, 0]), 8),
                "prob_draw": round(float(probs[idx, 1]), 8),
                "prob_away_win": round(float(probs[idx, 2]), 8),
                "match_importance": item.get("match_importance"),
                "neutral": bool(item.get("neutral")),
                "coverage_tier": item.get("coverage_tier"),
                "has_xg": bool(item.get("has_xg")),
                "has_market": bool(item.get("has_market")),
                "elo_abs_gap": abs(float(item.get("elo_diff_pre", 0.0))),
            }
        )
    return rows


def class_metrics(y: np.ndarray, probs: np.ndarray, model: str, split: str) -> list[dict[str, Any]]:
    pred = probs.argmax(axis=1)
    rows = []
    for idx, label in enumerate(LABELS):
        tp = int(((pred == idx) & (y == idx)).sum())
        fp = int(((pred == idx) & (y != idx)).sum())
        fn = int(((pred != idx) & (y == idx)).sum())
        support = int((y == idx).sum())
        precision = tp / (tp + fp) if tp + fp else 0.0
        recall = tp / (tp + fn) if tp + fn else 0.0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        rows.append({"model": model, "split": split, "class": label, "support": support, "precision": round(precision, 6), "recall": round(recall, 6), "f1": round(f1, 6)})
    return rows


def promotion_decision(metrics: pd.DataFrame) -> dict[str, Any]:
    baseline_name = "baseline_v4_1_features"
    validation = metrics[metrics["split"] == "validation"].set_index("model")
    test = metrics[metrics["split"] == "test"].set_index("model")
    candidate_names = [name for name in ABLATIONS if name != baseline_name]
    selected = min(candidate_names, key=lambda name: (validation.loc[name, "log_loss"], validation.loc[name, "brier_score"], validation.loc[name, "ece"]))
    checks: dict[str, bool] = {}
    for split_name, table in (("validation", validation), ("test", test)):
        for metric in ("log_loss", "brier_score", "ece"):
            checks[f"{split_name}_{metric}"] = bool(table.loc[selected, metric] < table.loc[baseline_name, metric])
    promotable = all(checks.values())
    return {
        "baseline_model": baseline_name,
        "selected_model": selected,
        "promotable": promotable,
        "decision": "candidate_passed_not_default" if promotable else "do_not_promote_keep_v4_1_default",
        "checks": checks,
        "rule": "Validation and test must each improve log loss, Brier, and ECE versus the common-row v4.1-equivalent baseline.",
    }


def compare_official_v41(predictions: pd.DataFrame, candidate_name: str) -> list[dict[str, Any]]:
    """Compare against the materialized v4.1 artifact on exact common rows."""
    if not OFFICIAL_V41_PREDICTIONS.exists() or predictions.empty:
        return []
    official = pd.read_csv(OFFICIAL_V41_PREDICTIONS, low_memory=False)
    candidate = predictions[predictions["model"] == candidate_name].copy()
    keys = ["split", "match_date", "home_team", "away_team", "actual_result"]
    for frame in (official, candidate):
        frame["_duplicate_index"] = frame.groupby(keys).cumcount()
    merged = official.merge(candidate, on=keys + ["_duplicate_index"], suffixes=("_official", "_candidate"))
    output: list[dict[str, Any]] = []
    for split, group in merged.groupby("split"):
        official_rows = [
            {
                "actual_result": row["actual_result"],
                "prob_home_win": row["prob_home_win_official"],
                "prob_draw": row["prob_draw_official"],
                "prob_away_win": row["prob_away_win_official"],
            }
            for row in group.to_dict("records")
        ]
        candidate_rows = [
            {
                "actual_result": row["actual_result"],
                "prob_home_win": row["prob_home_win_candidate"],
                "prob_draw": row["prob_draw_candidate"],
                "prob_away_win": row["prob_away_win_candidate"],
            }
            for row in group.to_dict("records")
        ]
        official_metrics = probability_metrics(official_rows)
        candidate_metrics = probability_metrics(candidate_rows)
        output.append(
            {
                "split": str(split),
                "common_matches": len(group),
                **{f"official_v4_1_{key}": value for key, value in official_metrics.items() if key != "evaluated_matches"},
                **{f"candidate_{key}": value for key, value in candidate_metrics.items() if key != "evaluated_matches"},
            }
        )
    return output


def write_outputs(result: dict[str, Any], args: argparse.Namespace) -> None:
    for directory in (OUTPUT_DIR, REPORT_DIR, MODEL_DIR):
        directory.mkdir(parents=True, exist_ok=True)
    result["metrics"].to_csv(METRICS_CSV, index=False, encoding="utf-8")
    result["class_metrics"].to_csv(CLASS_METRICS_CSV, index=False, encoding="utf-8")
    result["predictions"].to_csv(PREDICTIONS_CSV, index=False, encoding="utf-8")
    selected = result["selected"]
    model_payload = {
        "model_version": "v4_2_p1a_weighted_softmax_candidate",
        "feature_set_version": "p1a_asof_v1",
        "ablation_name": result["selected_name"],
        "labels": LABELS,
        "feature_names": selected["feature_names"],
        "means": selected["means"].tolist(),
        "stds": selected["stds"].tolist(),
        "weights": selected["weights"].tolist(),
        "temperature": selected["temperature"],
        "class_weights": dict(zip(LABELS, CLASS_WEIGHTS.tolist())),
        "training": {"epochs": args.epochs, "learning_rate": args.learning_rate, "l2": args.l2},
        "promotion": result["promotion"],
        "p1a_candidate": True,
        "default": False,
    }
    MODEL_PATH.write_text(json.dumps(model_payload, indent=2, ensure_ascii=False), encoding="utf-8")
    json_payload = {
        "feature_store": FEATURE_STORE_PATH.relative_to(PROJECT_ROOT).as_posix(),
        "split_policy": {"train": "<2010", "validation": "2010-2017", "test": ">=2018"},
        "market_snapshot_used": False,
        "metrics": result["metrics"].to_dict("records"),
        "class_metrics": result["class_metrics"].to_dict("records"),
        "official_v4_1_common_comparison": result["official_v4_1_common_comparison"],
        "promotion": result["promotion"],
        "model_artifact": MODEL_PATH.relative_to(PROJECT_ROOT).as_posix(),
    }
    REPORT_JSON.write_text(json.dumps(json_payload, indent=2, ensure_ascii=False), encoding="utf-8")
    REPORT_MD.write_text(render_markdown(result), encoding="utf-8")
    for path in (METRICS_CSV, CLASS_METRICS_CSV, PREDICTIONS_CSV, MODEL_PATH, REPORT_JSON, REPORT_MD):
        print(f"written: {path.relative_to(PROJECT_ROOT).as_posix()}")


def render_markdown(result: dict[str, Any]) -> str:
    metrics = result["metrics"]
    lines = [
        "# P1A — comparación del modelo 1X2 v4.2",
        "",
        "Todos los candidatos usan exactamente los mismos partidos y split temporal: train `<2010`, validation `2010–2017`, test `>=2018`. El baseline es una reestimación compatible con las nueve features de v4.1 sobre el nuevo store común; no se usan market values actuales.",
        "",
        "## Ablation acumulativa",
        "",
        "| Modelo | Split | N | Accuracy | Balanced acc. | Log loss | Brier | RPS | ECE | Draw F1 |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for row in metrics[metrics["split"].isin(["validation", "test"])].to_dict("records"):
        lines.append(
            f"| {row['model']} | {row['split']} | {row['evaluated_matches']} | {row['accuracy']:.4f} | {row['balanced_accuracy']:.4f} | {row['log_loss']:.4f} | {row['brier_score']:.4f} | {row['ranked_probability_score']:.4f} | {row['ece']:.4f} | {row['draw_f1']:.4f} |"
        )
    promotion = result["promotion"]
    lines.extend(
        [
            "",
            "## Decisión",
            "",
            f"Candidato con mejor validation probabilística: `{promotion['selected_model']}`.",
            "",
            f"Resultado del gate: **{promotion['decision']}**. `promotable={str(promotion['promotable']).lower()}`.",
            "",
            promotion["rule"],
            "",
            "La mejora de accuracy por sí sola no habilita promoción. El default v4.1 no fue modificado.",
            "",
            "## Exclusiones temporales",
            "",
            "- Market value: disponible como snapshot actual/forecast-only, excluido de todos los folds históricos.",
            "- xG: solo entra como agregado de partidos StatsBomb con `match_date` estrictamente anterior y con indicador de cobertura.",
            "- FIFA: se hace join al último snapshot estrictamente anterior; cuando el CSV carece de rango explícito, se deriva el orden dentro del snapshot a partir de puntos.",
        ]
    )
    if result["official_v4_1_common_comparison"]:
        lines.extend(
            [
                "",
                "## Comparación contra el artefacto v4.1 materializado",
                "",
                "| Split | N común | v4.1 Log Loss | P1A Log Loss | v4.1 Brier | P1A Brier | v4.1 ECE | P1A ECE |",
                "|---|---:|---:|---:|---:|---:|---:|---:|",
            ]
        )
        for row in result["official_v4_1_common_comparison"]:
            lines.append(
                f"| {row['split']} | {row['common_matches']} | {row['official_v4_1_log_loss']:.4f} | {row['candidate_log_loss']:.4f} | {row['official_v4_1_brier_score']:.4f} | {row['candidate_brier_score']:.4f} | {row['official_v4_1_ece']:.4f} | {row['candidate_ece']:.4f} |"
            )
    return "\n".join(lines) + "\n"


def _bool_float(value: Any) -> float:
    if isinstance(value, bool):
        return float(value)
    return 1.0 if str(value).strip().casefold() in {"true", "1", "yes"} else 0.0


if __name__ == "__main__":
    main()
