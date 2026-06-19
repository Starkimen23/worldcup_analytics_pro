"""Sample served-path backtest for the flag-gated P1A.4 scoreline candidate."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.services.prediction_pipeline import (  # noqa: E402
    predict_match_distribution,
    predict_match_distribution_p1a4_reconciled,
)
from src.prediction_modes import CANONICAL_MATCH_1X2_MODEL_VERSION, PredictionMode  # noqa: E402

FEATURE_STORE_PATH = PROJECT_ROOT / "data" / "processed" / "v4_2" / "match_feature_store_p1a_asof.csv"
REPORT_DIR = PROJECT_ROOT / "reports" / "p1a_4"
REPORT_JSON = REPORT_DIR / "served_reconciled_backtest_sample.json"
REPORT_MD = REPORT_DIR / "served_reconciled_backtest_sample.md"


def main() -> None:
    parser = argparse.ArgumentParser(description="Backtest P1A.4 through MatchDistribution.")
    parser.add_argument("--sample-size", type=int, default=250)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    if args.dry_run:
        print(
            {
                "dry_run": True,
                "sample_size": args.sample_size,
                "requires": "ENABLE_RECONCILED_GOAL_MODEL=true",
                "outputs": [
                    REPORT_JSON.relative_to(PROJECT_ROOT).as_posix(),
                    REPORT_MD.relative_to(PROJECT_ROOT).as_posix(),
                ],
            }
        )
        return
    frame = pd.read_csv(FEATURE_STORE_PATH, low_memory=False)
    result = run_served_backtest(frame, sample_size=args.sample_size)
    write_outputs(result)


def run_served_backtest(store: pd.DataFrame, sample_size: int = 250) -> dict[str, Any]:
    frame = store.copy()
    frame["match_date_parsed"] = pd.to_datetime(frame["match_date"], errors="coerce")
    frame = frame[frame["match_date_parsed"].dt.year >= 2018].sort_values(
        ["match_date_parsed", "match_id"]
    ).reset_index(drop=True)
    if sample_size < len(frame):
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
        candidate = predict_match_distribution_p1a4_reconciled(
            str(match["home_team"]),
            str(match["away_team"]),
            internal_authorized=True,
            allow_fallback=False,
            **kwargs,
        )
        scorelines = sorted(
            candidate.scoreline_matrix,
            key=lambda row: float(row["probability"]),
            reverse=True,
        )
        actual = f"{int(match['home_score'])}-{int(match['away_score'])}"
        rows.append(
            {
                "match_id": int(match["match_id"]),
                "home_score": int(match["home_score"]),
                "away_score": int(match["away_score"]),
                "max_1x2_abs_diff": max(
                    abs(production.p_home_win - candidate.p_home_win),
                    abs(production.p_draw - candidate.p_draw),
                    abs(production.p_away_win - candidate.p_away_win),
                ),
                "matrix_sum": sum(float(item["probability"]) for item in candidate.scoreline_matrix),
                "expected_goals_home": float(candidate.expected_goals_home),
                "expected_goals_away": float(candidate.expected_goals_away),
                "top1_hit": actual == str(scorelines[0]["scoreline"]),
                "top3_hit": actual in {str(item["scoreline"]) for item in scorelines[:3]},
                "one_x_two_model_version": candidate.sources["one_x_two_model_version"],
                "scoreline_model_version": candidate.sources["scoreline_model_version"],
                "fallback_used": bool(candidate.sources["fallback_used"]),
            }
        )
    predictions = pd.DataFrame(rows)
    errors = np.concatenate(
        [
            predictions["expected_goals_home"].to_numpy(float) - predictions["home_score"].to_numpy(float),
            predictions["expected_goals_away"].to_numpy(float) - predictions["away_score"].to_numpy(float),
        ]
    )
    return {
        "sample_size": len(predictions),
        "max_1x2_abs_diff": float(predictions["max_1x2_abs_diff"].max()),
        "max_matrix_sum_abs_error": float(np.max(np.abs(predictions["matrix_sum"] - 1.0))),
        "goal_rmse": float(np.sqrt(np.mean(errors**2))),
        "goal_mae": float(np.mean(np.abs(errors))),
        "scoreline_top1_accuracy": float(predictions["top1_hit"].mean()),
        "scoreline_top3_accuracy": float(predictions["top3_hit"].mean()),
        "fallback_count": int(predictions["fallback_used"].sum()),
        "one_x_two_model_versions": sorted(predictions["one_x_two_model_version"].unique().tolist()),
        "scoreline_model_versions": sorted(predictions["scoreline_model_version"].unique().tolist()),
    }


def write_outputs(result: dict[str, Any]) -> None:
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    REPORT_JSON.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    lines = [
        "# P1A.4 — served reconciled scoreline sample",
        "",
        f"N={result['sample_size']}; max 1X2 diff={result['max_1x2_abs_diff']:.3e}; max matrix error={result['max_matrix_sum_abs_error']:.3e}.",
        "",
        f"Goal RMSE={result['goal_rmse']:.6f}; Goal MAE={result['goal_mae']:.6f}; top-1={result['scoreline_top1_accuracy']:.6f}; top-3={result['scoreline_top3_accuracy']:.6f}.",
        "",
        "This is an internal flag-gated sample, not evidence for DEFAULT_SCORELINE_READY.",
    ]
    REPORT_MD.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"written: {REPORT_JSON.relative_to(PROJECT_ROOT).as_posix()}")
    print(f"written: {REPORT_MD.relative_to(PROJECT_ROOT).as_posix()}")


def _as_bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    return str(value).strip().casefold() in {"true", "1", "yes"}


if __name__ == "__main__":
    main()
