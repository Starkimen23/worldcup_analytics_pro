"""Backtest ensemble_v3 against ensemble_v3_1 and report acceptance."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.services.model_service import ENSEMBLE_POISSON_PARAMETERS  # noqa: E402
from src.backtesting.poisson_backtest import run_poisson_backtest  # noqa: E402
from src.config import DEFAULT_ENCODING  # noqa: E402
from src.models.poisson import PoissonGoalModel  # noqa: E402
from src.paths import DIAGNOSTICS_DATA_DIR, PROCESSED_DATA_DIR  # noqa: E402
from src.worldcup_data_loader import load_worldcup_csv  # noqa: E402

V3_PATH = PROCESSED_DATA_DIR / "ratings" / "team_model_ratings_v3.csv"
V31_PATH = PROCESSED_DATA_DIR / "ratings" / "team_model_ratings_v31.csv"
OUTPUT_PATH = DIAGNOSTICS_DATA_DIR / "model_v31_backtest_summary.json"


def main() -> None:
    matches = load_worldcup_csv("matches")
    ratings_v3 = pd.read_csv(V3_PATH, encoding=DEFAULT_ENCODING)
    ratings_v31 = pd.read_csv(V31_PATH, encoding=DEFAULT_ENCODING)
    _, v3 = run_poisson_backtest(
        matches,
        ratings_v3,
        model=_model("model_score_v3", "ensemble_v3"),
    )
    _, v31 = run_poisson_backtest(
        matches,
        ratings_v31,
        model=_model("model_score_v31", "ensemble_v3_1"),
    )
    comparison = {
        "v3": _compact(v3),
        "v31": _compact(v31),
        "accepted": _accepted(v3, v31),
        "acceptance_rule": "Accept v3.1 only when calibration_error <= v3 + 0.02 and log_loss <= v3 + 0.03.",
    }
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_PATH.write_text(json.dumps(comparison, indent=2), encoding="utf-8")
    print(json.dumps(comparison, indent=2))
    print(f"written: {OUTPUT_PATH}")


def _model(rating_column: str, model_version: str) -> PoissonGoalModel:
    return PoissonGoalModel(
        **ENSEMBLE_POISSON_PARAMETERS,
        rating_column=rating_column,
        fallback_rating_columns=["model_score_v3", "model_score_v2", "ranking_score", "adjusted_power_rating"],
        model_version=model_version,
    )


def _compact(summary: dict) -> dict:
    return {
        "evaluated_matches": summary["evaluated_matches"],
        "skipped_matches": summary["skipped_matches"],
        "accuracy": summary["accuracy"],
        "log_loss": summary["log_loss"],
        "brier_score": summary["brier_score"],
        "calibration_error": summary["calibration_error"],
    }


def _accepted(v3: dict, v31: dict) -> bool:
    return (
        float(v31["calibration_error"]) <= float(v3["calibration_error"]) + 0.02
        and float(v31["log_loss"]) <= float(v3["log_loss"]) + 0.03
    )


if __name__ == "__main__":
    main()
