"""Backtest the P1A.2 candidate through MatchDistribution serving code."""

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

from common import probability_metrics  # noqa: E402
from backend.services.prediction_pipeline import (  # noqa: E402
    predict_match_distribution,
    predict_match_distribution_p1a2_shadow,
)
from src.prediction_modes import CANONICAL_MATCH_1X2_MODEL_VERSION, PredictionMode  # noqa: E402

FEATURE_STORE_PATH = PROJECT_ROOT / "data" / "processed" / "v4_2" / "match_feature_store_p1a_asof.csv"
REPORT_DIR = PROJECT_ROOT / "reports" / "p1a_2"
OUTPUT_DIR = PROJECT_ROOT / "data" / "processed" / "p1a_2"
REPORT_MD = REPORT_DIR / "served_1x2g_backtest.md"
REPORT_JSON = REPORT_DIR / "served_1x2g_backtest.json"
OUTPUT_CSV = OUTPUT_DIR / "served_1x2g_backtest_predictions.csv"


def main() -> None:
    parser = argparse.ArgumentParser(description="Backtest P1A.2 through MatchDistribution.")
    parser.add_argument("--sample-size", type=int, default=250)
    parser.add_argument("--full", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    if args.dry_run:
        print({"dry_run": True, "mode": "full" if args.full else "sample", "sample_size": args.sample_size, "prediction_mode": PredictionMode.HISTORICAL_REPLAY_ASOF.value})
        return
    store = pd.read_csv(FEATURE_STORE_PATH, low_memory=False)
    result = run_served_backtest(store, sample_size=None if args.full else args.sample_size)
    write_outputs(result, full=args.full)


def run_served_backtest(store: pd.DataFrame, sample_size: int | None = 250) -> dict[str, Any]:
    frame = store.copy()
    frame["match_date_parsed"] = pd.to_datetime(frame["match_date"], errors="coerce")
    frame = frame[frame["match_date_parsed"].dt.year >= 2018].sort_values(["match_date_parsed", "match_id"]).reset_index(drop=True)
    if sample_size is not None and sample_size < len(frame):
        indices = np.linspace(0, len(frame) - 1, max(1, sample_size), dtype=int)
        frame = frame.iloc[indices].reset_index(drop=True)
    rows = []
    for match in frame.to_dict("records"):
        kwargs = {
            "prediction_mode": PredictionMode.HISTORICAL_REPLAY_ASOF.value,
            "as_of": str(match["match_date"]),
            "neutral": _as_bool(match.get("neutral")),
            "match_importance": str(match.get("match_importance") or "other"),
            "live_overlay_enabled": False,
        }
        production = predict_match_distribution(
            str(match["home_team"]),
            str(match["away_team"]),
            model_version=CANONICAL_MATCH_1X2_MODEL_VERSION,
            **kwargs,
        )
        candidate = predict_match_distribution_p1a2_shadow(
            str(match["home_team"]),
            str(match["away_team"]),
            internal_authorized=True,
            allow_fallback=False,
            **kwargs,
        )
        actual_result = str(match["result"])
        actual_score_probability = next(
            (
                float(item["probability"])
                for item in candidate.scoreline_matrix
                if int(item["team_a_goals"]) == int(match["home_score"])
                and int(item["team_b_goals"]) == int(match["away_score"])
            ),
            1e-12,
        )
        rows.extend(
            [
                base_row(match, production, actual_result, "production_v4_1", actual_score_probability=None),
                base_row(match, candidate, actual_result, "p1a2_shadow", actual_score_probability=actual_score_probability),
            ]
        )
    predictions = pd.DataFrame(rows)
    metrics = []
    for model, group in predictions.groupby("served_model"):
        probability = probability_metrics(group.to_dict("records"))
        row = {"served_model": model, **probability}
        goal_rows = group.dropna(subset=["expected_goals_home", "expected_goals_away"])
        if not goal_rows.empty:
            errors = np.concatenate(
                [
                    goal_rows["expected_goals_home"].to_numpy(float) - goal_rows["home_score"].to_numpy(float),
                    goal_rows["expected_goals_away"].to_numpy(float) - goal_rows["away_score"].to_numpy(float),
                ]
            )
            row["goal_rmse"] = float(np.sqrt(np.mean(errors**2)))
            row["goal_mae"] = float(np.mean(np.abs(errors)))
        score_rows = group.dropna(subset=["actual_score_probability"])
        if not score_rows.empty:
            row["scoreline_log_loss"] = float(-np.log(np.maximum(score_rows["actual_score_probability"].to_numpy(float), 1e-12)).mean())
        metrics.append(row)
    return {"predictions": predictions, "metrics": metrics, "sample_size": len(frame), "mode": "full" if sample_size is None else "sample"}


def base_row(match: dict[str, Any], distribution: Any, actual_result: str, served_model: str, actual_score_probability: float | None) -> dict[str, Any]:
    return {
        "served_model": served_model,
        "match_id": int(match["match_id"]),
        "match_date": str(match["match_date"]),
        "home_team": str(match["home_team"]),
        "away_team": str(match["away_team"]),
        "home_score": int(match["home_score"]),
        "away_score": int(match["away_score"]),
        "actual_result": actual_result,
        "prob_home_win": distribution.p_home_win,
        "prob_draw": distribution.p_draw,
        "prob_away_win": distribution.p_away_win,
        "expected_goals_home": distribution.expected_goals_home,
        "expected_goals_away": distribution.expected_goals_away,
        "actual_score_probability": actual_score_probability,
        "model_version": distribution.model_version,
        "one_x_two_model_version": distribution.sources.get("one_x_two_model_version") or distribution.sources.get("1x2_model_version"),
        "scoreline_model_version": distribution.sources.get("scoreline_model_version"),
        "promotion_status": distribution.sources.get("promotion_status"),
        "fallback_used": bool(distribution.sources.get("fallback_used", False)),
        "matrix_sum": sum(float(item["probability"]) for item in distribution.scoreline_matrix) if distribution.scoreline_matrix else None,
    }


def write_outputs(result: dict[str, Any], *, full: bool) -> None:
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    result["predictions"].to_csv(OUTPUT_CSV, index=False, encoding="utf-8")
    payload = {
        "mode": result["mode"],
        "sample_size": result["sample_size"],
        "prediction_mode": PredictionMode.HISTORICAL_REPLAY_ASOF.value,
        "metrics": result["metrics"],
        "csv": OUTPUT_CSV.relative_to(PROJECT_ROOT).as_posix(),
        "production_scoreline_note": "Historical replay correctly omits Poisson v3.1 scorelines because v3.1 has no temporal snapshot.",
    }
    REPORT_JSON.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    REPORT_MD.write_text(render_markdown(payload), encoding="utf-8")
    for path in (OUTPUT_CSV, REPORT_JSON, REPORT_MD):
        print(f"written: {path.relative_to(PROJECT_ROOT).as_posix()}")


def render_markdown(payload: dict[str, Any]) -> str:
    lines = [
        "# P1A.2 — backtest servido 1X2G",
        "",
        f"Modo `{payload['mode']}`, N={payload['sample_size']}, ejecutado mediante `MatchDistribution` con `historical_replay_asof`.",
        "",
        "| Modelo servido | N | Accuracy | Balanced | Log Loss | Brier | RPS | ECE | Draw F1 | Goal RMSE | Scoreline LL |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for row in payload["metrics"]:
        lines.append(
            f"| {row['served_model']} | {row['evaluated_matches']} | {row['accuracy']:.4f} | {row['balanced_accuracy']:.4f} | {row['log_loss']:.4f} | {row['brier_score']:.4f} | {row['ranked_probability_score']:.4f} | {row['ece']:.4f} | {row['draw_f1']:.4f} | {row.get('goal_rmse', float('nan')):.4f} | {row.get('scoreline_log_loss', float('nan')):.4f} |"
        )
    lines.extend(["", payload["production_scoreline_note"], "", "Este backtest no cambia ni invoca una selección pública del candidato; usa la entrada interna shadow del mismo pipeline."])
    return "\n".join(lines) + "\n"


def _as_bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    return str(value).strip().casefold() in {"true", "1", "yes"}


if __name__ == "__main__":
    main()
