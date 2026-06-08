"""Inspect scenario team quality against model-ready ratings."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.config import DEFAULT_ENCODING  # noqa: E402
from src.paths import SCENARIOS_DATA_DIR  # noqa: E402
from src.ratings import RATINGS_DATA_DIR  # noqa: E402
from src.scenarios import (  # noqa: E402
    load_scenario,
    suggest_replacement_teams,
    validate_scenario_teams_against_ratings,
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Inspect scenario quality against model-ready team ratings."
    )
    parser.add_argument(
        "--scenario-path",
        type=Path,
        default=SCENARIOS_DATA_DIR / "sample_world_cup_2026_48_teams.csv",
    )
    return parser.parse_args()


def _load_ratings() -> pd.DataFrame:
    ratings_path = RATINGS_DATA_DIR / "team_model_ratings.csv"
    if not ratings_path.exists():
        raise FileNotFoundError(
            "team_model_ratings.csv not found. Run scripts/build_model_team_ratings.py first."
        )

    return pd.read_csv(ratings_path, encoding=DEFAULT_ENCODING)


def _print_list(label: str, values: list[str]) -> None:
    print(f"{label}:")
    if values:
        for value in values:
            print(f"  - {value}")
    else:
        print("  None")


def main() -> int:
    args = parse_args()
    ratings = _load_ratings()
    scenario = load_scenario(args.scenario_path)
    validation = validate_scenario_teams_against_ratings(scenario, ratings)
    suggestions = suggest_replacement_teams(scenario, ratings)

    print("Scenario quality inspection complete")
    print(f"Scenario path: {args.scenario_path}")
    print(f"Total teams: {validation['total_teams']}")
    print(f"Teams found in ratings: {len(validation['teams_found_in_ratings'])}")
    _print_list("Missing teams", validation["teams_missing_from_ratings"])
    _print_list("Non model eligible teams", validation["non_model_eligible_teams"])
    _print_list("Very low sample teams", validation["very_low_sample_teams"])
    _print_list("Duplicate teams", validation["duplicate_teams"])
    print(f"is_clean: {validation['is_clean']}")

    if not validation["is_clean"]:
        print("Replacement suggestions:")
        if suggestions.empty:
            print("  None available from current model-eligible ratings.")
        else:
            columns = [
                column
                for column in (
                    "model_team_name",
                    "ranking_score",
                    "matches_played",
                    "sample_size_label",
                    "rating_tier",
                )
                if column in suggestions.columns
            ]
            print(suggestions[columns].to_string(index=False))

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
