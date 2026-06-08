"""Predict a single match with the baseline Poisson goal model."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.config import DEFAULT_ENCODING  # noqa: E402
from src.models.poisson import PoissonGoalModel  # noqa: E402
from src.ratings import RATINGS_DATA_DIR  # noqa: E402


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Predict one match with the Poisson goal baseline model."
    )
    parser.add_argument("--team-a", required=True, help="First team name.")
    parser.add_argument("--team-b", required=True, help="Second team name.")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    ratings_path = RATINGS_DATA_DIR / "team_model_ratings.csv"
    if not ratings_path.exists():
        raise FileNotFoundError(
            "Model team ratings not found. Run scripts/build_model_team_ratings.py first."
        )

    ratings = pd.read_csv(ratings_path, encoding=DEFAULT_ENCODING)
    model = PoissonGoalModel().fit(ratings)
    prediction = model.predict(args.team_a, args.team_b)

    print(f"{prediction['team_a']} vs {prediction['team_b']}")
    print("Expected goals:")
    print(f"  {prediction['team_a']}: {prediction['expected_goals_team_a']:.4f}")
    print(f"  {prediction['team_b']}: {prediction['expected_goals_team_b']:.4f}")
    print(f"  Total: {prediction['total_expected_goals']:.4f}")
    print("1X2 probabilities:")
    print(f"  {prediction['team_a']} win: {prediction['prob_team_a_win']:.4f}")
    print(f"  Draw: {prediction['prob_draw']:.4f}")
    print(f"  {prediction['team_b']} win: {prediction['prob_team_b_win']:.4f}")
    print(f"Most likely score: {prediction['most_likely_score']}")
    print("Top 5 scorelines:")
    for scoreline in prediction["top_scorelines"]:
        print(f"  {scoreline['scoreline']}: {scoreline['probability']:.4f}")

    print(f"Methodology: {prediction['methodology_note']}")
    print(f"Calibration: {prediction['calibration_note']}")
    if prediction["warnings"]:
        print("Warnings:")
        for warning in prediction["warnings"]:
            print(f"  {warning}")
    print(f"Disclaimer: {prediction['disclaimer']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
