"""Diagnose FIFA-strict calibration for one matchup."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.services.model_service import get_poisson_model
from src.simulation.poisson_probability_cache import build_match_probability_cache, get_match_package_from_cache


def diagnose_matchup(
    team_a: str,
    team_b: str,
    model_version: str = "ensemble_v3",
    calibration_mode: str = "fifa_strict",
    max_goals: int = 10,
) -> dict:
    """Return diagnostic payload for one calibrated matchup."""
    model = get_poisson_model(model_version)
    uncalibrated = build_match_probability_cache(
        [team_a, team_b],
        model_version=model_version,
        max_goals=max_goals,
        calibration_mode="balanced",
    )
    calibrated = build_match_probability_cache(
        [team_a, team_b],
        model_version=model_version,
        max_goals=max_goals,
        calibration_mode=calibration_mode,
    )
    package_before = get_match_package_from_cache(uncalibrated, team_a, team_b)
    package_after = get_match_package_from_cache(calibrated, team_a, team_b)
    gap = package_after["competitive_gap"]
    return {
        "team_a": package_after["team_a"],
        "team_b": package_after["team_b"],
        "model_version": model.model_version,
        "calibration_mode": calibration_mode,
        "rating_column_used": package_after.get("rating_column_used"),
        "fifa_rank_a": gap.get("fifa_rank_a"),
        "fifa_rank_b": gap.get("fifa_rank_b"),
        "fifa_points_a": gap.get("fifa_points_a"),
        "fifa_points_b": gap.get("fifa_points_b"),
        "elo_a": gap.get("elo_a"),
        "elo_b": gap.get("elo_b"),
        "model_score_a": gap.get("model_score_a"),
        "model_score_b": gap.get("model_score_b"),
        "competitive_gap": {
            "fifa_rank_gap": gap.get("fifa_rank_gap"),
            "fifa_points_gap": gap.get("fifa_points_gap"),
            "elo_gap": gap.get("elo_gap"),
            "model_score_gap": gap.get("model_score_gap"),
            "dominance_score": gap.get("dominance_score"),
            "dominance_label": gap.get("dominance_label"),
            "favorite": gap.get("favorite"),
            "underdog": gap.get("underdog"),
        },
        "lambdas_original": {
            "team_a": package_after["original_lambda_a"],
            "team_b": package_after["original_lambda_b"],
        },
        "lambdas_adjusted": {
            "team_a": package_after["lambda_a"],
            "team_b": package_after["lambda_b"],
        },
        "probabilities_before_90": _probabilities(package_before),
        "probabilities_after_90": _probabilities(package_after),
        "advance_probabilities": package_after["advance_probabilities"],
        "draw_suppression_applied": package_after["draw_probability"] < package_before["draw_probability"],
        "most_likely_before": package_before["most_likely_scoreline"],
        "most_likely_after": package_after["most_likely_scoreline"],
        "warnings": gap.get("warnings", []),
    }


def _probabilities(package: dict) -> dict:
    return {
        "team_a_win_probability": package["team_a_win_probability"],
        "draw_probability": package["draw_probability"],
        "team_b_win_probability": package["team_b_win_probability"],
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--team-a", required=True)
    parser.add_argument("--team-b", required=True)
    parser.add_argument("--model-version", default="ensemble_v3")
    parser.add_argument("--calibration-mode", default="fifa_strict")
    parser.add_argument("--max-goals", type=int, default=10)
    args = parser.parse_args()
    payload = diagnose_matchup(
        args.team_a,
        args.team_b,
        model_version=args.model_version,
        calibration_mode=args.calibration_mode,
        max_goals=args.max_goals,
    )
    print(json.dumps(payload, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
