"""Validate a custom World Cup 2026 scenario CSV."""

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
from src.scenario_builder import (  # noqa: E402
    normalize_scenario_df,
    validate_scenario_against_ratings,
    validate_scenario_format,
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--scenario-path",
        type=Path,
        default=SCENARIOS_DATA_DIR / "sample_world_cup_2026_48_teams.csv",
    )
    return parser.parse_args()


def _load_best_ratings() -> pd.DataFrame | None:
    for filename in (
        "team_model_ratings_v2.csv",
        "team_model_ratings_with_fifa.csv",
        "team_model_ratings.csv",
    ):
        path = RATINGS_DATA_DIR / filename
        if path.exists():
            return pd.read_csv(path, encoding=DEFAULT_ENCODING)
    return None


def main() -> int:
    args = parse_args()
    if not args.scenario_path.exists():
        raise FileNotFoundError(f"Scenario file not found: {args.scenario_path}")

    scenario = normalize_scenario_df(pd.read_csv(args.scenario_path, encoding=DEFAULT_ENCODING))
    format_validation = validate_scenario_format(scenario)

    print(f"scenario path: {args.scenario_path}")
    print(f"is_valid: {format_validation['is_valid']}")
    print(f"team_count: {format_validation['team_count']}")
    print(f"group_count: {format_validation['group_count']}")
    print(f"teams_per_group: {format_validation['teams_per_group']}")
    print(f"errors: {format_validation['errors'] or 'None'}")
    print(f"warnings: {format_validation['warnings'] or 'None'}")

    ratings = _load_best_ratings()
    if ratings is not None:
        quality = validate_scenario_against_ratings(scenario, ratings)
        print(f"teams_missing: {quality['teams_missing'] or 'None'}")
        print(f"non_model_eligible_teams: {quality['non_model_eligible_teams'] or 'None'}")
        print(f"very_low_sample_teams: {quality['very_low_sample_teams'] or 'None'}")
        print(f"fifa_enhanced_count: {quality['fifa_enhanced_count']}")
        print(f"historical_fallback_teams: {quality['historical_fallback_teams'] or 'None'}")
    else:
        print("ratings: unavailable")

    return 0 if format_validation["is_valid"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
