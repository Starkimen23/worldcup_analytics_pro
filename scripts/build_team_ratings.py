"""Build internal team ratings from historical team features."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.competition_scope import normalize_competition_scope  # noqa: E402
from src.config import DEFAULT_ENCODING  # noqa: E402
from src.config import DEFAULT_COMPETITION_SCOPE  # noqa: E402
from src.features import FEATURES_DATA_DIR  # noqa: E402
from src.ratings import build_internal_team_ratings, save_team_ratings  # noqa: E402


def _load_team_features() -> pd.DataFrame:
    input_path = FEATURES_DATA_DIR / "team_historical_features.csv"
    if not input_path.exists():
        raise FileNotFoundError(
            "Team historical features not found. "
            "Run python scripts/build_team_features.py first."
        )

    return pd.read_csv(input_path, encoding=DEFAULT_ENCODING)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Build internal team ratings from historical team features."
    )
    parser.add_argument(
        "--scope",
        default=DEFAULT_COMPETITION_SCOPE,
        help="Competition scope used to rebuild canonical tables and features.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    scope = normalize_competition_scope(args.scope)
    features = _load_team_features()
    ratings = build_internal_team_ratings(features)
    output_path = save_team_ratings(ratings)

    print("Internal team ratings generated")
    print(f"Competition scope: {scope}")
    print(f"Teams processed: {len(ratings)}")
    print(f"Columns generated: {len(ratings.columns)}")
    print("Top 20 teams by internal power_rating:")
    if ratings.empty:
        print("  None")
    else:
        print(
            ratings[
                [
                    "team_name",
                    "matches_played",
                    "power_rating",
                    "rating_tier",
                ]
            ]
            .head(20)
            .to_string(index=False)
        )

    print("Rating tier distribution:")
    if ratings.empty:
        print("  None")
    else:
        tier_counts = ratings["rating_tier"].value_counts().sort_index()
        print(tier_counts.to_string())

    print(f"Output file: {output_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
