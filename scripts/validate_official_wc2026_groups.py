"""Validate official WC2026 group CSV and local ratings coverage."""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.config import DEFAULT_ENCODING  # noqa: E402
from src.paths import PROCESSED_DATA_DIR  # noqa: E402
from src.wc2026_official_data import (  # noqa: E402
    compare_official_teams_against_ratings,
    load_official_groups,
    validate_official_groups,
)


def main() -> None:
    groups = load_official_groups()
    validation = validate_official_groups(groups)
    ratings_path = PROCESSED_DATA_DIR / "ratings" / "team_model_ratings_v3.csv"
    if not ratings_path.exists():
        ratings_path = PROCESSED_DATA_DIR / "ratings" / "team_model_ratings_v2.csv"
    ratings = pd.read_csv(ratings_path, encoding=DEFAULT_ENCODING)
    coverage = compare_official_teams_against_ratings(groups, ratings)
    print("Official WC2026 groups validation")
    print(f"is_valid: {validation['is_valid']}")
    print(f"teams: {validation['team_count']}")
    print(f"groups: {validation['group_count']}")
    print(f"errors: {validation['errors']}")
    print(f"warnings: {validation['warnings']}")
    print(f"coverage_rate: {coverage['coverage_rate']:.2%}")
    print(f"teams_missing: {coverage['teams_missing']}")


if __name__ == "__main__":
    main()
