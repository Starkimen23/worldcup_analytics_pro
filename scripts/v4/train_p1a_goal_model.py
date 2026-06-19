"""Train a leakage-safe independent Poisson goal model for P1A."""

from __future__ import annotations

import argparse
import json
import math
import sys
from functools import lru_cache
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

from common import probability_metrics  # noqa: E402

FEATURE_STORE_PATH = PROJECT_ROOT / "data" / "processed" / "v4_2" / "match_feature_store_p1a_asof.csv"
OUTPUT_DIR = PROJECT_ROOT / "data" / "processed" / "v4_2"
REPORT_DIR = PROJECT_ROOT / "reports" / "p1a"
MODEL_DIR = PROJECT_ROOT / "models" / "p1a"
MODEL_PATH = MODEL_DIR / "goal_model_p1a.json"
METRICS_PATH = OUTPUT_DIR / "goal_model_p1a_metrics.csv"
PREDICTIONS_PATH = OUTPUT_DIR / "goal_model_p1a_predictions.csv"
REPORT_JSON = REPORT_DIR / "goal_model_comparison.json"
REPORT_MD = REPORT_DIR / "goal_model_comparison.md"

LABELS = ["home_win", "draw", "away_win"]
FEATURES = [
    "elo_home_pre",
    "elo_away_pre",
    "elo_diff",
    "attack_form_home",
    "attack_form_away",
    "defense_form_home",
    "defense_form_away",
    "rest_diff",
    "neutral",
    "competition_weight",
    "is_friendly",
    "is_qualifier",
    "is_major_tournament",
]


def main() -> None:
    parser = argparse.ArgumentParser(description="Train the P1A independent Poisson goal model.")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--l2", type=float, default=0.08)
    parser.add_argument("--max-iterations", type=int, default=60)
    args = parser.parse_args()
    if args.dry_run:
        print(
            {
                "dry_run": True,
                "input": FEATURE_STORE_PATH.relative_to(PROJECT_ROOT).as_posix(),
                "features": FEATURES,
                "outputs": [REPORT_MD.relative_to(PROJECT_ROOT).as_posix(), MODEL_PATH.relative_to(PROJECT_ROOT).as_posix()],
            }
        )
        return
    store = pd.read_csv(FEATURE_STORE_PATH, low_memory=False)
    result = train_and_evaluate(store, l2=args.l2, max_iterations=args.max_iterations)
    write_outputs(result, args)


def train_and_evaluate(store: pd.DataFrame, *, l2: float = 0.08, max_iterations: int = 60) -> dict[str, Any]:
    dataset = build_dataset(store)
    splits = split_temporally(dataset)
    train = splits["train"]
    means = train[FEATURES].mean().to_numpy(dtype=float)
    stds = train[FEATURES].std(ddof=0).replace(0, 1.0).fillna(1.0).to_numpy(dtype=float)
    x_train = design_matrix(train, means, stds)
    beta_home = fit_poisson_irls(x_train, train["home_score"].to_numpy(dtype=float), l2=l2, max_iterations=max_iterations)
    beta_away = fit_poisson_irls(x_train, train["away_score"].to_numpy(dtype=float), l2=l2, max_iterations=max_iterations)
    metrics_rows: list[dict[str, Any]] = []
    prediction_rows: list[dict[str, Any]] = []
    trained_by_split: dict[str, pd.DataFrame] = {}

    for split_name, split in splits.items():
        lambdas_home, lambdas_away = predict_lambdas(split, means, stds, beta_home, beta_away)
        predictions = distribution_rows(split, lambdas_home, lambdas_away, "goal_model_p1a", split_name)
        trained_by_split[split_name] = pd.DataFrame(predictions)
        metrics_rows.append({"model": "goal_model_p1a", "split": split_name, "scope": "all_rows", **goal_metrics(predictions), "leakage_safe": True})
        if split_name in {"validation", "test"}:
            prediction_rows.extend(predictions)

    baseline_by_split: dict[str, pd.DataFrame] = {}
    for split_name in ("validation", "test"):
        baseline = v31_baseline_rows(splits[split_name], split_name)
        baseline_frame = pd.DataFrame(baseline)
        baseline_by_split[split_name] = baseline_frame
        if baseline_frame.empty:
            continue
        common_ids = set(baseline_frame["match_id"].astype(int))
        trained_common = trained_by_split[split_name][trained_by_split[split_name]["match_id"].astype(int).isin(common_ids)].to_dict("records")
        metrics_rows.append({"model": "goal_model_p1a", "split": split_name, "scope": "common_with_v31", **goal_metrics(trained_common), "leakage_safe": True})
        metrics_rows.append({"model": "poisson_v3_1_current_snapshot", "split": split_name, "scope": "common_with_v31", **goal_metrics(baseline), "leakage_safe": False})
        prediction_rows.extend(baseline)

    metrics = pd.DataFrame(metrics_rows)
    comparison = goal_promotion_decision(metrics)
    return {
        "dataset": dataset,
        "splits": splits,
        "means": means,
        "stds": stds,
        "beta_home": beta_home,
        "beta_away": beta_away,
        "metrics": metrics,
        "predictions": pd.DataFrame(prediction_rows),
        "comparison": comparison,
    }


def build_dataset(store: pd.DataFrame) -> pd.DataFrame:
    frame = store.copy()
    frame["match_date_parsed"] = pd.to_datetime(frame["match_date"], errors="coerce")
    frame = frame.dropna(subset=["match_date_parsed", "home_score", "away_score"])
    frame["year"] = frame["match_date_parsed"].dt.year.astype(int)
    numeric = lambda name, default=0.0: pd.to_numeric(frame[name], errors="coerce").fillna(default)  # noqa: E731
    days_home = numeric("days_since_last_match_home", 30.0).clip(lower=0)
    days_away = numeric("days_since_last_match_away", 30.0).clip(lower=0)
    frame["elo_home_pre"] = (numeric("elo_pre_home") - 1500.0) / 400.0
    frame["elo_away_pre"] = (numeric("elo_pre_away") - 1500.0) / 400.0
    frame["elo_diff"] = numeric("elo_diff_pre") / 400.0
    frame["attack_form_home"] = numeric("attack_form_last_10_home") / 3.0
    frame["attack_form_away"] = numeric("attack_form_last_10_away") / 3.0
    frame["defense_form_home"] = numeric("defense_form_last_10_home") / 3.0
    frame["defense_form_away"] = numeric("defense_form_last_10_away") / 3.0
    frame["rest_diff"] = (np.log1p(days_home) - np.log1p(days_away)) / 4.0
    frame["neutral"] = frame["neutral"].map(_bool_float)
    frame["competition_weight"] = numeric("competition_weight", 0.8)
    frame["is_friendly"] = frame["is_friendly"].map(_bool_float)
    frame["is_qualifier"] = frame["is_qualifier"].map(_bool_float)
    frame["is_major_tournament"] = frame["is_major_tournament"].map(_bool_float)
    return frame.sort_values(["match_date_parsed", "match_id"]).reset_index(drop=True)


def split_temporally(dataset: pd.DataFrame) -> dict[str, pd.DataFrame]:
    splits = {
        "train": dataset[dataset["year"] < 2010].copy(),
        "validation": dataset[(dataset["year"] >= 2010) & (dataset["year"] < 2018)].copy(),
        "test": dataset[dataset["year"] >= 2018].copy(),
    }
    if any(value.empty for value in splits.values()):
        raise ValueError("Goal model requires non-empty temporal splits.")
    return splits


def design_matrix(frame: pd.DataFrame, means: np.ndarray, stds: np.ndarray) -> np.ndarray:
    raw = frame[FEATURES].fillna(0.0).to_numpy(dtype=float)
    normalized = (raw - means) / stds
    return np.concatenate([np.ones((len(normalized), 1)), normalized], axis=1)


def fit_poisson_irls(x: np.ndarray, y: np.ndarray, *, l2: float, max_iterations: int, tolerance: float = 1e-8) -> np.ndarray:
    beta = np.zeros(x.shape[1], dtype=float)
    beta[0] = math.log(max(float(y.mean()), 0.05))
    penalty = np.eye(x.shape[1]) * l2
    penalty[0, 0] = 0.0
    for _ in range(max_iterations):
        eta = np.clip(x @ beta, -5.0, 3.5)
        mu = np.exp(eta)
        gradient_ascent = x.T @ (y - mu) - penalty @ beta
        hessian_positive = x.T @ (x * mu[:, None]) + penalty
        step = np.linalg.solve(hessian_positive + np.eye(x.shape[1]) * 1e-8, gradient_ascent)
        if np.linalg.norm(step) > 2.0:
            step *= 2.0 / np.linalg.norm(step)
        beta += step
        if float(np.max(np.abs(step))) < tolerance:
            break
    return beta


def predict_lambdas(
    frame: pd.DataFrame,
    means: np.ndarray,
    stds: np.ndarray,
    beta_home: np.ndarray,
    beta_away: np.ndarray,
) -> tuple[np.ndarray, np.ndarray]:
    x = design_matrix(frame, means, stds)
    return np.exp(np.clip(x @ beta_home, -3.0, 2.0)), np.exp(np.clip(x @ beta_away, -3.0, 2.0))


def scoreline_matrix(lambda_home: float, lambda_away: float, max_goals: int = 10) -> np.ndarray:
    home = np.array([poisson_pmf(goal, lambda_home) for goal in range(max_goals + 1)])
    away = np.array([poisson_pmf(goal, lambda_away) for goal in range(max_goals + 1)])
    matrix = np.outer(home, away)
    return matrix / matrix.sum()


def predict_goal_distribution(lambda_home: float, lambda_away: float, max_goals: int = 10) -> dict[str, Any]:
    matrix = scoreline_matrix(lambda_home, lambda_away, max_goals=max_goals)
    p_home = float(np.tril(matrix, k=-1).sum())
    p_draw = float(np.trace(matrix))
    p_away = float(np.triu(matrix, k=1).sum())
    flat = []
    for home_goal in range(max_goals + 1):
        for away_goal in range(max_goals + 1):
            flat.append({"home_goals": home_goal, "away_goals": away_goal, "probability": float(matrix[home_goal, away_goal])})
    return {
        "expected_goals_home": float(lambda_home),
        "expected_goals_away": float(lambda_away),
        "scoreline_matrix": flat,
        "p_home_win": p_home,
        "p_draw": p_draw,
        "p_away_win": p_away,
    }


def poisson_pmf(goals: int, rate: float) -> float:
    return math.exp(-rate) * rate**goals / math.factorial(goals)


def distribution_rows(
    frame: pd.DataFrame,
    lambdas_home: np.ndarray,
    lambdas_away: np.ndarray,
    model: str,
    split: str,
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for idx, (_, match) in enumerate(frame.iterrows()):
        home_lambda = float(lambdas_home[idx])
        away_lambda = float(lambdas_away[idx])
        distribution = predict_goal_distribution(home_lambda, away_lambda)
        over_25 = sum(item["probability"] for item in distribution["scoreline_matrix"] if item["home_goals"] + item["away_goals"] >= 3)
        rows.append(
            {
                "model": model,
                "split": split,
                "match_id": int(match["match_id"]),
                "match_date": str(match["match_date"]),
                "home_team": str(match["home_team"]),
                "away_team": str(match["away_team"]),
                "home_score": int(match["home_score"]),
                "away_score": int(match["away_score"]),
                "actual_result": str(match["result"]),
                "expected_goals_home": home_lambda,
                "expected_goals_away": away_lambda,
                "prob_home_win": distribution["p_home_win"],
                "prob_draw": distribution["p_draw"],
                "prob_away_win": distribution["p_away_win"],
                "prob_over_2_5": over_25,
            }
        )
    return rows


def goal_metrics(rows: list[dict[str, Any]]) -> dict[str, Any]:
    if not rows:
        return {"evaluated_matches": 0}
    home_errors = []
    away_errors = []
    log_likelihoods = []
    totals_brier = []
    for row in rows:
        home_error = float(row["expected_goals_home"]) - int(row["home_score"])
        away_error = float(row["expected_goals_away"]) - int(row["away_score"])
        home_errors.append(home_error)
        away_errors.append(away_error)
        log_likelihoods.append(
            poisson_log_pmf(int(row["home_score"]), float(row["expected_goals_home"]))
            + poisson_log_pmf(int(row["away_score"]), float(row["expected_goals_away"]))
        )
        actual_over = int(int(row["home_score"]) + int(row["away_score"]) >= 3)
        totals_brier.append((float(row["prob_over_2_5"]) - actual_over) ** 2)
    probability = probability_metrics(rows)
    errors = np.array(home_errors + away_errors, dtype=float)
    return {
        **probability,
        "goal_log_likelihood_per_match": round(float(np.mean(log_likelihoods)), 6),
        "goal_rmse": round(float(np.sqrt(np.mean(errors**2))), 6),
        "goal_mae": round(float(np.mean(np.abs(errors))), 6),
        "totals_over_2_5_brier": round(float(np.mean(totals_brier)), 6),
    }


def poisson_log_pmf(goals: int, rate: float) -> float:
    return -rate + goals * math.log(max(rate, 1e-12)) - math.lgamma(goals + 1)


def v31_baseline_rows(frame: pd.DataFrame, split: str) -> list[dict[str, Any]]:
    try:
        from backend.services.model_service import ENSEMBLE_V31_MODEL_VERSION, get_poisson_model

        model = get_poisson_model(ENSEMBLE_V31_MODEL_VERSION)
    except Exception:
        return []
    rows: list[dict[str, Any]] = []
    for _, match in frame.iterrows():
        try:
            prediction = _v31_predict_cached(model, str(match["home_team"]), str(match["away_team"]))
        except Exception:
            continue
        rows.append(
            {
                "model": "poisson_v3_1_current_snapshot",
                "split": split,
                "match_id": int(match["match_id"]),
                "match_date": str(match["match_date"]),
                "home_team": str(match["home_team"]),
                "away_team": str(match["away_team"]),
                "home_score": int(match["home_score"]),
                "away_score": int(match["away_score"]),
                "actual_result": str(match["result"]),
                "expected_goals_home": float(prediction["expected_goals_team_a"]),
                "expected_goals_away": float(prediction["expected_goals_team_b"]),
                "prob_home_win": float(prediction["prob_team_a_win"]),
                "prob_draw": float(prediction["prob_draw"]),
                "prob_away_win": float(prediction["prob_team_b_win"]),
                "prob_over_2_5": _over_25_from_v31(prediction),
            }
        )
    return rows


def _v31_predict_cached(model: Any, home: str, away: str) -> dict[str, Any]:
    return model.predict(home, away)


def _over_25_from_v31(prediction: dict[str, Any]) -> float:
    return float(
        sum(
            float(item.get("probability", 0.0))
            for item in prediction.get("score_matrix", [])
            if int(item.get("team_a_goals", 0)) + int(item.get("team_b_goals", 0)) >= 3
        )
    )


def goal_promotion_decision(metrics: pd.DataFrame) -> dict[str, Any]:
    checks: dict[str, bool] = {}
    for split in ("validation", "test"):
        scoped = metrics[(metrics["split"] == split) & (metrics["scope"] == "common_with_v31")].set_index("model")
        if not {"goal_model_p1a", "poisson_v3_1_current_snapshot"}.issubset(scoped.index):
            checks[f"{split}_available"] = False
            continue
        checks[f"{split}_goal_log_likelihood"] = bool(scoped.loc["goal_model_p1a", "goal_log_likelihood_per_match"] > scoped.loc["poisson_v3_1_current_snapshot", "goal_log_likelihood_per_match"])
        checks[f"{split}_goal_rmse"] = bool(scoped.loc["goal_model_p1a", "goal_rmse"] < scoped.loc["poisson_v3_1_current_snapshot", "goal_rmse"])
        checks[f"{split}_1x2_log_loss"] = bool(scoped.loc["goal_model_p1a", "log_loss"] < scoped.loc["poisson_v3_1_current_snapshot", "log_loss"])
        checks[f"{split}_1x2_brier"] = bool(scoped.loc["goal_model_p1a", "brier_score"] < scoped.loc["poisson_v3_1_current_snapshot", "brier_score"])
    benchmark_passed = bool(checks) and all(checks.values())
    return {
        "benchmark_passed": benchmark_passed,
        "checks": checks,
        "decision": "offline_candidate_only_not_default",
        "reason": "Poisson v3.1 uses current snapshot ratings and is not a leakage-safe historical baseline; integration also requires the v4.2 1X2 gate, which did not pass.",
    }


def write_outputs(result: dict[str, Any], args: argparse.Namespace) -> None:
    for directory in (OUTPUT_DIR, REPORT_DIR, MODEL_DIR):
        directory.mkdir(parents=True, exist_ok=True)
    result["metrics"].to_csv(METRICS_PATH, index=False, encoding="utf-8")
    result["predictions"].to_csv(PREDICTIONS_PATH, index=False, encoding="utf-8")
    model = {
        "model_version": "goal_model_p1a_independent_poisson_v1",
        "feature_set_version": "p1a_asof_v1",
        "model_family": "independent_poisson_regression",
        "features": FEATURES,
        "means": result["means"].tolist(),
        "stds": result["stds"].tolist(),
        "beta_home": result["beta_home"].tolist(),
        "beta_away": result["beta_away"].tolist(),
        "max_scoreline_goals": 10,
        "training": {"l2": args.l2, "max_iterations": args.max_iterations, "split": "train < 2010"},
        "promotion": result["comparison"],
        "p1a_candidate": True,
        "default": False,
    }
    MODEL_PATH.write_text(json.dumps(model, indent=2, ensure_ascii=False), encoding="utf-8")
    payload = {
        "feature_store": FEATURE_STORE_PATH.relative_to(PROJECT_ROOT).as_posix(),
        "metrics": result["metrics"].to_dict("records"),
        "promotion": result["comparison"],
        "model_artifact": MODEL_PATH.relative_to(PROJECT_ROOT).as_posix(),
    }
    REPORT_JSON.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    REPORT_MD.write_text(render_markdown(result), encoding="utf-8")
    for path in (METRICS_PATH, PREDICTIONS_PATH, MODEL_PATH, REPORT_JSON, REPORT_MD):
        print(f"written: {path.relative_to(PROJECT_ROOT).as_posix()}")


def render_markdown(result: dict[str, Any]) -> str:
    metrics = result["metrics"]
    lines = [
        "# P1A — comparación del modelo de goles",
        "",
        "El candidato es una regresión Poisson independiente entrenada sobre features estrictamente prepartido. Poisson v3.1 se incluye como referencia operativa, pero sus ratings son un snapshot actual: su fila histórica no es leakage-safe y no constituye un benchmark ex ante limpio.",
        "",
        "| Modelo | Split | Scope | N | Goal log-lik./match | RMSE goles | MAE goles | Log loss 1X2 | Brier 1X2 | O2.5 Brier |",
        "|---|---|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for row in metrics[metrics["split"].isin(["validation", "test"])].to_dict("records"):
        lines.append(
            f"| {row['model']} | {row['split']} | {row['scope']} | {int(row.get('evaluated_matches', 0))} | {row.get('goal_log_likelihood_per_match', float('nan')):.4f} | {row.get('goal_rmse', float('nan')):.4f} | {row.get('goal_mae', float('nan')):.4f} | {row.get('log_loss', float('nan')):.4f} | {row.get('brier_score', float('nan')):.4f} | {row.get('totals_over_2_5_brier', float('nan')):.4f} |"
        )
    lines.extend(
        [
            "",
            "## Decisión",
            "",
            f"`{result['comparison']['decision']}`.",
            "",
            result["comparison"]["reason"],
            "",
            "No se implementó Dixon–Coles en P1A: el baseline mínimo entrenado ya permite medir el salto frente a lambdas heurísticos sin añadir otra capa antes de validar el modelo independiente.",
        ]
    )
    return "\n".join(lines) + "\n"


def _bool_float(value: Any) -> float:
    if isinstance(value, bool):
        return float(value)
    return 1.0 if str(value).strip().casefold() in {"true", "1", "yes"} else 0.0


if __name__ == "__main__":
    main()
