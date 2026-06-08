"""Build model-ready team ratings with team lineage calibration."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.config import DEFAULT_ENCODING  # noqa: E402
from src.features import FEATURES_DATA_DIR  # noqa: E402
from src.ratings import RATINGS_DATA_DIR  # noqa: E402
from src.team_lineage import (  # noqa: E402
    apply_team_lineage,
    build_model_team_ratings,
    save_model_team_ratings,
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Build model-ready team ratings after lineage consolidation."
    )
    parser.add_argument(
        "--include-legacy",
        action="store_true",
        help="Include legacy teams that are excluded by default.",
    )
    return parser.parse_args()


def _load_csv(path: Path, missing_message: str) -> pd.DataFrame:
    if not path.exists():
        raise FileNotFoundError(missing_message)

    return pd.read_csv(path, encoding=DEFAULT_ENCODING)


def main() -> int:
    args = parse_args()
    features_path = FEATURES_DATA_DIR / "team_historical_features.csv"
    ratings_path = RATINGS_DATA_DIR / "team_internal_ratings.csv"

    features = _load_csv(
        features_path,
        "Team historical features not found. Run scripts/build_team_features.py first.",
    )
    ratings = _load_csv(
        ratings_path,
        "Internal team ratings not found. Run scripts/build_team_ratings.py first.",
    )

    lined_features = apply_team_lineage(features)
    legacy_names = sorted(
        lined_features.loc[
            lined_features["team_status"] == "legacy",
            "historical_team_name",
        ]
        .dropna()
        .unique()
    )
    model_ratings = build_model_team_ratings(
        features,
        ratings,
        exclude_legacy=not args.include_legacy,
    )
    output_path = save_model_team_ratings(model_ratings)

    print("Model-ready team ratings generated")
    print(f"Historical teams read: {len(features)}")
    print(f"Modelable teams generated: {len(model_ratings)}")
    if args.include_legacy:
        print("Legacy teams excluded: 0")
    else:
        print(f"Legacy teams excluded: {len(legacy_names)}")
        if legacy_names:
            print("  " + ", ".join(legacy_names))

    eligible = model_ratings[model_ratings["is_model_eligible"]]
    not_eligible = model_ratings[~model_ratings["is_model_eligible"]]
    print(f"Model eligible teams: {len(eligible)}")
    print(f"Not eligible teams: {len(not_eligible)}")

    print("Top 20 teams by ranking_score:")
    if eligible.empty:
        print("  None")
    else:
        print(
            eligible[
                [
                    "model_team_name",
                    "matches_played",
                    "sample_size_label",
                    "power_rating",
                    "reliability_score",
                    "adjusted_power_rating",
                    "ranking_score",
                    "rating_tier",
                ]
            ]
            .head(20)
            .to_string(index=False)
        )

    print("Not eligible teams with highest adjusted_power_rating:")
    if not_eligible.empty:
        print("  None")
    else:
        print(
            not_eligible.sort_values(
                ["adjusted_power_rating", "matches_played", "model_team_name"],
                ascending=[False, False, True],
            )[
                [
                    "model_team_name",
                    "matches_played",
                    "sample_size_label",
                    "adjusted_power_rating",
                    "rating_tier",
                ]
            ]
            .head(10)
            .to_string(index=False)
        )

    print(f"Output file: {output_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
