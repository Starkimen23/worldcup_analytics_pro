"""Train and gate the Draft Analytica 1X2G v1 experimental candidate."""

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

GOAL_MODELS_PATH = PROJECT_ROOT / "models" / "p1a_2" / "goal_model_candidates.json"
GOAL_PREDICTIONS_PATH = PROJECT_ROOT / "data" / "processed" / "p1a_2" / "goal_model_candidate_predictions.csv"
V41_PREDICTIONS_PATH = PROJECT_ROOT / "data" / "processed" / "v4" / "diagnostics" / "v4_1_weighted_softmax_predictions.csv"
V31_PREDICTIONS_PATH = PROJECT_ROOT / "data" / "processed" / "v4_2" / "goal_model_p1a_predictions.csv"
FEATURE_STORE_PATH = PROJECT_ROOT / "data" / "processed" / "v4_2" / "match_feature_store_p1a_asof.csv"
GROUPS_PATH = PROJECT_ROOT / "data" / "external" / "fifa" / "world_cup_2026_groups_official.csv"
OUTPUT_DIR = PROJECT_ROOT / "data" / "processed" / "p1a_2"
MODEL_DIR = PROJECT_ROOT / "models" / "p1a_2"
REPORT_DIR = PROJECT_ROOT / "reports" / "p1a_2"
MODEL_PATH = MODEL_DIR / "draft_analytica_1x2g_v1_candidate.json"
REPORT_JSON = REPORT_DIR / "1x2g_candidate_comparison.json"
REPORT_MD = REPORT_DIR / "1x2g_candidate_comparison.md"
PROMOTION_MD = REPORT_DIR / "promotion_decision.md"
METRICS_PATH = OUTPUT_DIR / "1x2g_candidate_metrics.csv"
BLEND_GRID_PATH = OUTPUT_DIR / "1x2g_blend_grid.csv"
PREDICTIONS_PATH = OUTPUT_DIR / "1x2g_candidate_predictions.csv"
SEGMENTS_PATH = OUTPUT_DIR / "1x2g_segment_metrics.csv"

CANDIDATE_VERSION = "draft_analytica_1x2g_v1_candidate"
SCORELINE_VERSION = "goal_model_p1a_2"
PRODUCTION_1X2_VERSION = "v4_1_weighted_softmax_elo_form"
PRODUCTION_SCORELINE_VERSION = "ensemble_v3_1"
LABELS = ["home_win", "draw", "away_win"]


def main() -> None:
    parser = argparse.ArgumentParser(description="Train and gate the P1A.2 1X2G candidate.")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    if args.dry_run:
        print(
            {
                "dry_run": True,
                "inputs": [
                    GOAL_MODELS_PATH.relative_to(PROJECT_ROOT).as_posix(),
                    GOAL_PREDICTIONS_PATH.relative_to(PROJECT_ROOT).as_posix(),
                    V41_PREDICTIONS_PATH.relative_to(PROJECT_ROOT).as_posix(),
                ],
                "outputs": [MODEL_PATH.relative_to(PROJECT_ROOT).as_posix(), REPORT_MD.relative_to(PROJECT_ROOT).as_posix(), PROMOTION_MD.relative_to(PROJECT_ROOT).as_posix()],
            }
        )
        return
    result = train_1x2g_candidate()
    write_outputs(result)


def train_1x2g_candidate() -> dict[str, Any]:
    goal_artifact = json.loads(GOAL_MODELS_PATH.read_text(encoding="utf-8"))
    best_goal = str(goal_artifact["best_model"])
    goal_predictions = pd.read_csv(GOAL_PREDICTIONS_PATH, low_memory=False)
    goal_predictions = goal_predictions[goal_predictions["model"] == best_goal].copy()
    v41 = pd.read_csv(V41_PREDICTIONS_PATH, low_memory=False)
    common = merge_common_predictions(v41, goal_predictions)
    validation = common[common["split"] == "validation"].copy()
    test = common[common["split"] == "test"].copy()

    grid_rows = []
    for weight in np.arange(0.0, 1.01, 0.1):
        probs = blend_probability_arrays(v41_array(validation), goal_array(validation), float(weight))
        rows = metric_rows(validation, probs)
        grid_rows.append({"v4_1_weight": round(float(weight), 1), **probability_metrics(rows)})
    grid = pd.DataFrame(grid_rows)
    selected_weight = float(
        grid.sort_values(["log_loss", "brier_score", "ece", "v4_1_weight"], ascending=[True, True, True, False]).iloc[0]["v4_1_weight"]
    )

    metric_rows_output: list[dict[str, Any]] = []
    prediction_outputs: list[pd.DataFrame] = []
    for split_name, split in (("validation", validation), ("test", test)):
        variants = {
            "production_v4_1_poisson_v31": v41_array(split),
            "v4_1_best_goal_p1a_2": v41_array(split),
            "blended_1x2_best_goal_p1a_2": blend_probability_arrays(v41_array(split), goal_array(split), selected_weight),
            "goal_model_only": goal_array(split),
        }
        for variant, probs in variants.items():
            rows = metric_rows(split, probs)
            metric_rows_output.append({"variant": variant, "split": split_name, **probability_metrics(rows)})
            if variant in {"production_v4_1_poisson_v31", "blended_1x2_best_goal_p1a_2", "goal_model_only"}:
                output = split[["match_id", "match_date", "home_team", "away_team", "home_score", "away_score", "actual_result", "lambda_home", "lambda_away", "expected_goals_home", "expected_goals_away"]].copy()
                output["variant"] = variant
                output["split"] = split_name
                output[["prob_home_win", "prob_draw", "prob_away_win"]] = probs
                prediction_outputs.append(output)

    metrics = pd.DataFrame(metric_rows_output)
    goal_reference = compare_goal_models_to_v31(common)
    segments = build_segment_metrics(pd.concat(prediction_outputs, ignore_index=True), common)
    promotion = evaluate_promotion_gates(metrics, goal_reference, goal_artifact, selected_weight, segments)
    return {
        "best_goal_model": best_goal,
        "goal_artifact": goal_artifact,
        "selected_weight": selected_weight,
        "blend_grid": grid,
        "metrics": metrics,
        "goal_reference": goal_reference,
        "predictions": pd.concat(prediction_outputs, ignore_index=True),
        "segments": segments,
        "promotion": promotion,
        "common_counts": common["split"].value_counts().to_dict(),
    }


def merge_common_predictions(v41: pd.DataFrame, goal: pd.DataFrame) -> pd.DataFrame:
    keys = ["split", "match_date", "home_team", "away_team", "actual_result"]
    for frame in (v41, goal):
        frame["_dup"] = frame.groupby(keys).cumcount()
    merged = v41.merge(goal, on=keys + ["_dup"], suffixes=("_v41", "_goal"))
    merged = merged.rename(
        columns={
            "prob_home_win_v41": "v41_home",
            "prob_draw_v41": "v41_draw",
            "prob_away_win_v41": "v41_away",
            "prob_home_win_goal": "goal_home",
            "prob_draw_goal": "goal_draw",
            "prob_away_win_goal": "goal_away",
            "match_id": "match_id",
        }
    )
    return merged


def v41_array(frame: pd.DataFrame) -> np.ndarray:
    return frame[["v41_home", "v41_draw", "v41_away"]].to_numpy(dtype=float)


def goal_array(frame: pd.DataFrame) -> np.ndarray:
    return frame[["goal_home", "goal_draw", "goal_away"]].to_numpy(dtype=float)


def blend_probability_arrays(v41: np.ndarray, goal: np.ndarray, weight: float) -> np.ndarray:
    if weight < 0.0 or weight > 1.0:
        raise ValueError("Blend weight must be between 0 and 1.")
    blended = weight * v41 + (1.0 - weight) * goal
    totals = blended.sum(axis=1, keepdims=True)
    if np.any(totals <= 0):
        raise ValueError("Blend produced invalid probability mass.")
    return blended / totals


def metric_rows(frame: pd.DataFrame, probs: np.ndarray) -> list[dict[str, Any]]:
    return [
        {
            "actual_result": str(row.actual_result),
            "prob_home_win": float(probs[idx, 0]),
            "prob_draw": float(probs[idx, 1]),
            "prob_away_win": float(probs[idx, 2]),
        }
        for idx, row in enumerate(frame.itertuples(index=False))
    ]


def compare_goal_models_to_v31(common: pd.DataFrame) -> list[dict[str, Any]]:
    if not V31_PREDICTIONS_PATH.exists():
        return []
    v31 = pd.read_csv(V31_PREDICTIONS_PATH, low_memory=False)
    v31 = v31[v31["model"] == "poisson_v3_1_current_snapshot"].copy()
    output = []
    for split_name, split in common.groupby("split"):
        reference = v31[v31["split"] == split_name].copy()
        joined = split.merge(reference[["match_id", "expected_goals_home", "expected_goals_away"]], on="match_id", suffixes=("_candidate", "_v31"))
        if joined.empty:
            continue
        candidate = goal_error_metrics(
            joined["home_score"].to_numpy(int),
            joined["away_score"].to_numpy(int),
            joined["lambda_home"].to_numpy(float),
            joined["lambda_away"].to_numpy(float),
            joined["expected_goals_home_candidate"].to_numpy(float),
            joined["expected_goals_away_candidate"].to_numpy(float),
        )
        baseline = goal_error_metrics(
            joined["home_score"].to_numpy(int),
            joined["away_score"].to_numpy(int),
            joined["expected_goals_home_v31"].to_numpy(float),
            joined["expected_goals_away_v31"].to_numpy(float),
            joined["expected_goals_home_v31"].to_numpy(float),
            joined["expected_goals_away_v31"].to_numpy(float),
        )
        output.append({"split": split_name, "common_matches": len(joined), **{f"candidate_{key}": value for key, value in candidate.items()}, **{f"v31_{key}": value for key, value in baseline.items()}})
    return output


def goal_error_metrics(
    home_score: np.ndarray,
    away_score: np.ndarray,
    lambda_home: np.ndarray,
    lambda_away: np.ndarray,
    expected_home: np.ndarray,
    expected_away: np.ndarray,
) -> dict[str, float]:
    ll = [
        -lh + int(hg) * math.log(max(lh, 1e-12)) - math.lgamma(int(hg) + 1)
        - la + int(ag) * math.log(max(la, 1e-12)) - math.lgamma(int(ag) + 1)
        for hg, ag, lh, la in zip(home_score, away_score, lambda_home, lambda_away)
    ]
    errors = np.concatenate([expected_home - home_score, expected_away - away_score])
    return {
        "goal_log_likelihood_per_match": round(float(np.mean(ll)), 6),
        "goal_rmse": round(float(np.sqrt(np.mean(errors**2))), 6),
        "goal_mae": round(float(np.mean(np.abs(errors))), 6),
    }


def evaluate_promotion_gates(
    metrics: pd.DataFrame,
    goal_reference: list[dict[str, Any]],
    goal_artifact: dict[str, Any],
    selected_weight: float,
    segments: pd.DataFrame,
) -> dict[str, Any]:
    test = metrics[metrics["split"] == "test"].set_index("variant")
    production = test.loc["production_v4_1_poisson_v31"]
    candidate = test.loc["blended_1x2_best_goal_p1a_2"]
    checks = {
        "test_log_loss_not_worse": bool(candidate["log_loss"] <= production["log_loss"]),
        "test_brier_not_worse": bool(candidate["brier_score"] <= production["brier_score"]),
        "test_ece_within_10pct": bool(candidate["ece"] <= production["ece"] * 1.10),
        "draw_f1_not_relevantly_lower": bool(candidate["draw_f1"] >= production["draw_f1"] - 0.01),
    }
    best_model = goal_artifact["models"][goal_artifact["best_model"]]
    checks["lambda_bounds_safe"] = bool(float(best_model["lambda_min"]) >= 0.15 and float(best_model["lambda_max"]) <= 4.0)
    test_goal = next((row for row in goal_reference if row["split"] == "test"), None)
    goal_strong = bool(
        test_goal
        and test_goal["candidate_goal_log_likelihood_per_match"] >= test_goal["v31_goal_log_likelihood_per_match"] + 0.05
        and test_goal["candidate_goal_rmse"] <= test_goal["v31_goal_rmse"] - 0.03
    )
    checks["goal_model_improves_v31_strongly"] = goal_strong
    near_equal = bool(
        candidate["log_loss"] <= production["log_loss"] + 0.002
        and candidate["brier_score"] <= production["brier_score"] + 0.002
        and candidate["ece"] <= production["ece"] * 1.10
        and candidate["draw_f1"] >= production["draw_f1"] - 0.01
    )
    strict_1x2 = all(checks[key] for key in ("test_log_loss_not_worse", "test_brier_not_worse", "test_ece_within_10pct", "draw_f1_not_relevantly_lower"))
    if strict_1x2 and goal_strong and checks["lambda_bounds_safe"]:
        decision = "EXPERIMENTAL_ADMIN"
    elif near_equal and goal_strong and checks["lambda_bounds_safe"]:
        decision = "EXPERIMENTAL_ADMIN"
    elif goal_strong and checks["lambda_bounds_safe"]:
        decision = "SHADOW_ONLY"
    else:
        decision = "DO_NOT_PROMOTE"
    return {
        "decision": decision,
        "checks": checks,
        "selected_v4_1_weight": selected_weight,
        "strict_1x2_gate_passed": strict_1x2,
        "near_equal_1x2": near_equal,
        "default_ready": False,
        "canary_ready": False,
        "rationale": "Capped at EXPERIMENTAL_ADMIN because the Poisson v3.1 goal benchmark is current-snapshot/leakage-prone and no live shadow evidence exists yet.",
    }


def build_segment_metrics(predictions: pd.DataFrame, common: pd.DataFrame) -> pd.DataFrame:
    store = pd.read_csv(FEATURE_STORE_PATH, low_memory=False)
    meta = store[["match_id", "match_importance", "neutral", "coverage_tier", "elo_diff_pre", "home_team"]].copy()
    groups = pd.read_csv(GROUPS_PATH, low_memory=False) if GROUPS_PATH.exists() else pd.DataFrame()
    mapping = {normalize_team(row["team_name"]): row["confederation"] for row in groups.to_dict("records")} if not groups.empty else {}
    mapping["south korea"] = "AFC"
    meta["confederation"] = meta["home_team"].map(lambda team: mapping.get(normalize_team(team), "other"))
    frame = predictions.merge(meta.drop(columns=["home_team"]), on="match_id", how="left")
    frame["friendly_competitive"] = frame["match_importance"].map(lambda value: "friendly" if value == "friendly" else "competitive")
    frame["favorite_strength"] = pd.cut(frame["elo_diff_pre"].abs(), [-1, 100, 200, float("inf")], labels=["even", "moderate", "strong"])
    dimensions = {
        "friendly_vs_competitive": "friendly_competitive",
        "match_importance": "match_importance",
        "neutral": "neutral",
        "favorite_strength": "favorite_strength",
        "coverage_tier": "coverage_tier",
        "confederation": "confederation",
    }
    output = []
    for (variant, split), model_frame in frame.groupby(["variant", "split"]):
        for dimension, column in dimensions.items():
            for segment, group in model_frame.groupby(column, dropna=False):
                rows = group[["actual_result", "prob_home_win", "prob_draw", "prob_away_win"]].to_dict("records")
                output.append({"variant": variant, "split": split, "dimension": dimension, "segment": str(segment), **probability_metrics(rows)})
    return pd.DataFrame(output)


def write_outputs(result: dict[str, Any]) -> None:
    for directory in (OUTPUT_DIR, MODEL_DIR, REPORT_DIR):
        directory.mkdir(parents=True, exist_ok=True)
    result["metrics"].to_csv(METRICS_PATH, index=False, encoding="utf-8")
    result["blend_grid"].to_csv(BLEND_GRID_PATH, index=False, encoding="utf-8")
    result["predictions"].to_csv(PREDICTIONS_PATH, index=False, encoding="utf-8")
    result["segments"].to_csv(SEGMENTS_PATH, index=False, encoding="utf-8")
    artifact = {
        "schema_version": "draft_analytica_1x2g_v1",
        "match_model_version": CANDIDATE_VERSION,
        "one_x_two_model_version": CANDIDATE_VERSION,
        "scoreline_model_version": SCORELINE_VERSION,
        "base_one_x_two_model": PRODUCTION_1X2_VERSION,
        "base_scoreline_model": result["best_goal_model"],
        "v4_1_blend_weight": result["selected_weight"],
        "goal_model_blend_weight": 1.0 - result["selected_weight"],
        "promotion_status": result["promotion"]["decision"],
        "is_experimental": True,
        "default": False,
        "feature_flags": {"ENABLE_EXPERIMENTAL_1X2G": False, "ENABLE_GOAL_MODEL_SHADOW": True},
        "fallback": {"one_x_two": PRODUCTION_1X2_VERSION, "scoreline": PRODUCTION_SCORELINE_VERSION},
    }
    MODEL_PATH.write_text(json.dumps(artifact, indent=2, ensure_ascii=False), encoding="utf-8")
    payload = {
        "candidate": artifact,
        "common_counts": result["common_counts"],
        "blend_grid": result["blend_grid"].to_dict("records"),
        "metrics": result["metrics"].to_dict("records"),
        "goal_reference": result["goal_reference"],
        "promotion": result["promotion"],
        "segments_path": SEGMENTS_PATH.relative_to(PROJECT_ROOT).as_posix(),
    }
    REPORT_JSON.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    REPORT_MD.write_text(render_comparison(result), encoding="utf-8")
    PROMOTION_MD.write_text(render_promotion(result), encoding="utf-8")
    for path in (MODEL_PATH, REPORT_JSON, REPORT_MD, PROMOTION_MD, METRICS_PATH, BLEND_GRID_PATH, PREDICTIONS_PATH, SEGMENTS_PATH):
        print(f"written: {path.relative_to(PROJECT_ROOT).as_posix()}")


def render_comparison(result: dict[str, Any]) -> str:
    lines = [
        "# P1A.2 — candidato 1X2G",
        "",
        f"Goal model seleccionado en validation: `{result['best_goal_model']}`. Peso v4.1 seleccionado exclusivamente en validation: `{result['selected_weight']:.1f}`.",
        "",
        "| Variante | Split | N | Accuracy | Balanced | Log Loss | Brier | RPS | ECE | Draw F1 |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for row in result["metrics"].to_dict("records"):
        lines.append(f"| {row['variant']} | {row['split']} | {row['evaluated_matches']} | {row['accuracy']:.4f} | {row['balanced_accuracy']:.4f} | {row['log_loss']:.4f} | {row['brier_score']:.4f} | {row['ranked_probability_score']:.4f} | {row['ece']:.4f} | {row['draw_f1']:.4f} |")
    lines.extend(
        [
            "",
            "## Goles frente a Poisson v3.1",
            "",
            "| Split | N común | Candidate Goal LL | v3.1 Goal LL | Candidate RMSE | v3.1 RMSE |",
            "|---|---:|---:|---:|---:|---:|",
        ]
    )
    for row in result["goal_reference"]:
        lines.append(f"| {row['split']} | {row['common_matches']} | {row['candidate_goal_log_likelihood_per_match']:.4f} | {row['v31_goal_log_likelihood_per_match']:.4f} | {row['candidate_goal_rmse']:.4f} | {row['v31_goal_rmse']:.4f} |")
    lines.extend(["", f"Decisión: **{result['promotion']['decision']}**. El default no cambia."])
    return "\n".join(lines) + "\n"


def render_promotion(result: dict[str, Any]) -> str:
    promotion = result["promotion"]
    lines = [
        "# P1A.2 — promotion decision",
        "",
        f"## {promotion['decision']}",
        "",
        f"Blend elegido: `{promotion['selected_v4_1_weight']:.1f} * v4.1 + {1.0 - promotion['selected_v4_1_weight']:.1f} * goal_model`.",
        "",
        "| Gate | Resultado |",
        "|---|---|",
    ]
    for key, value in promotion["checks"].items():
        lines.append(f"| {key} | {'PASS' if value else 'FAIL'} |")
    lines.extend(
        [
            "",
            promotion["rationale"],
            "",
            "Los estados `CANARY_USER_OPTION` y `DEFAULT_READY` quedan bloqueados hasta disponer de shadow predictions reales y benchmark de goles point-in-time contra producción.",
        ]
    )
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    main()
