"""Merge standardized FIFA ranking fields with internal model ratings."""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.config import DEFAULT_ENCODING  # noqa: E402
from src.fifa_ranking import load_fifa_ranking_csv, merge_fifa_with_model_ratings  # noqa: E402
from src.paths import FIFA_EXTERNAL_DIR, ensure_directories  # noqa: E402
from src.ratings import RATINGS_DATA_DIR  # noqa: E402


def main() -> int:
    ensure_directories()
    model_path = RATINGS_DATA_DIR / "team_model_ratings.csv"
    fifa_path = FIFA_EXTERNAL_DIR / "fifa_mens_ranking_latest.csv"
    output_path = RATINGS_DATA_DIR / "team_model_ratings_with_fifa.csv"

    if not model_path.exists():
        raise FileNotFoundError(
            "team_model_ratings.csv not found. Run scripts/build_model_team_ratings.py first."
        )
    if not fifa_path.exists():
        raise FileNotFoundError(
            "fifa_mens_ranking_latest.csv not found. Run scripts/update_fifa_ranking.py first."
        )

    model_df = pd.read_csv(model_path, encoding=DEFAULT_ENCODING)
    fifa_df = load_fifa_ranking_csv(fifa_path)
    merged_df = merge_fifa_with_model_ratings(model_df, fifa_df)
    merged_df.to_csv(output_path, index=False, encoding=DEFAULT_ENCODING)

    matched_count = int((merged_df["fifa_match_status"] == "matched").sum())
    unmatched_count = int((merged_df["fifa_match_status"] == "unmatched").sum())
    unmatched = merged_df.loc[
        merged_df["fifa_match_status"] == "unmatched",
        "model_team_name",
    ].head(15)

    print(f"model teams count: {len(model_df)}")
    print(f"fifa rows count: {len(fifa_df)}")
    print(f"matched count: {matched_count}")
    print(f"unmatched count: {unmatched_count}")
    print("top unmatched teams:")
    for team_name in unmatched:
        print(f"  {team_name}")
    print(f"output path: {output_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
