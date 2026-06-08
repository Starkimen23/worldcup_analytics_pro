"""Search conservative v3.1 weights against v3 using historical backtest."""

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
from src.enrichment_features.team_enrichment_features import TEAM_ENRICHMENT_FEATURES_PATH  # noqa: E402
from src.model_ratings_v31 import build_model_ratings_v31  # noqa: E402
from src.models.poisson import PoissonGoalModel  # noqa: E402
from src.paths import DIAGNOSTICS_DATA_DIR, PROCESSED_DATA_DIR  # noqa: E402
from src.worldcup_data_loader import load_worldcup_csv  # noqa: E402

RATINGS_DIR = PROCESSED_DATA_DIR / "ratings"
V3_PATH = RATINGS_DIR / "team_model_ratings_v3.csv"
V31_PATH = RATINGS_DIR / "team_model_ratings_v31.csv"
WEIGHT_SEARCH_PATH = DIAGNOSTICS_DATA_DIR / "model_v31_weight_search.csv"
SELECTED_CONFIG_PATH = DIAGNOSTICS_DATA_DIR / "model_v31_selected_config.json"


def main() -> None:
    matches = load_worldcup_csv("matches")
    ratings_v3 = pd.read_csv(V3_PATH, encoding=DEFAULT_ENCODING)
    enrichment = pd.read_csv(TEAM_ENRICHMENT_FEATURES_PATH, encoding=DEFAULT_ENCODING)
    _, v3_summary = run_poisson_backtest(matches, ratings_v3, model=_model("model_score_v3", "ensemble_v3"))
    rows = []
    candidates = _candidates()
    built_ratings: dict[str, pd.DataFrame] = {}
    for candidate in candidates:
        ratings = build_model_ratings_v31(
            ratings_v3,
            team_enrichment_features_df=enrichment,
            base_v3_weight=candidate["base_v3_weight"],
            xg_weight=candidate["xg_weight"],
            market_weight=candidate["market_weight"],
        )
        built_ratings[candidate["name"]] = ratings
        _, summary = run_poisson_backtest(matches, ratings, model=_model("model_score_v31", "ensemble_v3_1"))
        row = {
            **candidate,
            **_compact(summary),
            "accepted": _accepted(v3_summary, summary),
            "coverage_enriched": int((ratings["model_score_v31_status"] != "fallback_v3_no_advanced_coverage").sum()),
            "coverage_fallback": int((ratings["model_score_v31_status"] == "fallback_v3_no_advanced_coverage").sum()),
            "calibration_buckets_json": json.dumps(summary.get("accuracy_by_confidence_bucket", {}), ensure_ascii=True),
        }
        rows.append(row)
    results = pd.DataFrame(rows)
    selected = _select(results)
    selected_ratings = built_ratings[str(selected["name"])]
    V31_PATH.parent.mkdir(parents=True, exist_ok=True)
    selected_ratings.to_csv(V31_PATH, index=False, encoding=DEFAULT_ENCODING)
    WEIGHT_SEARCH_PATH.parent.mkdir(parents=True, exist_ok=True)
    results.to_csv(WEIGHT_SEARCH_PATH, index=False, encoding=DEFAULT_ENCODING)
    config = {
        "selected_variant": selected["name"],
        "family": selected["family"],
        "weights": {
            "base_v3_weight": float(selected["base_v3_weight"]),
            "xg_weight": float(selected["xg_weight"]),
            "market_weight": float(selected["market_weight"]),
        },
        "metrics": {key: _json_float(selected[key]) for key in ["accuracy", "log_loss", "brier_score", "calibration_error"]},
        "baseline_v3": _compact(v3_summary),
        "accepted": bool(selected["accepted"]),
        "selection_rule": "Lowest log_loss among accepted variants, then brier_score and calibration_error.",
        "rationale": "Selected only from variants that keep calibration/log-loss/Brier within conservative acceptance thresholds versus v3.",
        "coverage": {
            "enriched": int(selected["coverage_enriched"]),
            "fallback": int(selected["coverage_fallback"]),
        },
    }
    SELECTED_CONFIG_PATH.write_text(json.dumps(config, indent=2), encoding=DEFAULT_ENCODING)
    print(json.dumps({"selected": config, "results": str(WEIGHT_SEARCH_PATH), "ratings": str(V31_PATH)}, indent=2))


def _candidates() -> list[dict]:
    candidates = [
        {"name": "A_conservative", "family": "A", "base_v3_weight": 0.92, "xg_weight": 0.04, "market_weight": 0.04},
        {"name": "B_balanced", "family": "B", "base_v3_weight": 0.80, "xg_weight": 0.10, "market_weight": 0.10},
    ]
    for base, xg, market in [
        (0.90, 0.07, 0.03),
        (0.88, 0.08, 0.04),
        (0.86, 0.09, 0.05),
        (0.84, 0.10, 0.06),
        (0.82, 0.12, 0.06),
        (0.80, 0.12, 0.08),
        (0.78, 0.14, 0.08),
    ]:
        candidates.append(
            {
                "name": f"C_data_driven_{base:.2f}_{xg:.2f}_{market:.2f}",
                "family": "C",
                "base_v3_weight": base,
                "xg_weight": xg,
                "market_weight": market,
            }
        )
    return candidates


def _model(rating_column: str, model_version: str) -> PoissonGoalModel:
    return PoissonGoalModel(
        **ENSEMBLE_POISSON_PARAMETERS,
        rating_column=rating_column,
        fallback_rating_columns=["model_score_v3", "model_score_v2", "ranking_score", "adjusted_power_rating"],
        model_version=model_version,
    )


def _compact(summary: dict) -> dict:
    return {
        "evaluated_matches": int(summary["evaluated_matches"]),
        "skipped_matches": int(summary["skipped_matches"]),
        "accuracy": float(summary["accuracy"]),
        "log_loss": float(summary["log_loss"]),
        "brier_score": float(summary["brier_score"]),
        "calibration_error": float(summary["calibration_error"]),
    }


def _accepted(v3: dict, candidate: dict) -> bool:
    return (
        float(candidate["calibration_error"]) <= float(v3["calibration_error"]) + 0.02
        and float(candidate["log_loss"]) <= float(v3["log_loss"]) + 0.03
        and float(candidate["brier_score"]) <= float(v3["brier_score"]) + 0.03
    )


def _select(results: pd.DataFrame) -> pd.Series:
    accepted = results[results["accepted"].astype(bool)].copy()
    if accepted.empty:
        raise RuntimeError("No v3.1 weight variant satisfied acceptance thresholds.")
    return accepted.sort_values(["log_loss", "brier_score", "calibration_error"], ascending=True).iloc[0]


def _json_float(value: object) -> float:
    return round(float(value), 6)


if __name__ == "__main__":
    main()
