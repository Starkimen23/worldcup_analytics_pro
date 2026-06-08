"""Build model ratings v2 with official FIFA points as a strong current signal."""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.config import DEFAULT_ENCODING  # noqa: E402
from src.model_ratings_v2 import (  # noqa: E402
    DEFAULT_FIFA_WEIGHT,
    DEFAULT_HISTORICAL_WEIGHT,
    DEFAULT_RELIABILITY_WEIGHT,
    MODEL_SCORE_V2_FORMULA,
    build_team_model_ratings_v2,
)
from src.paths import ensure_directories  # noqa: E402
from src.ratings import RATINGS_DATA_DIR  # noqa: E402


def main() -> int:
    ensure_directories()
    input_path = RATINGS_DATA_DIR / "team_model_ratings_with_fifa.csv"
    output_path = RATINGS_DATA_DIR / "team_model_ratings_v2.csv"
    if not input_path.exists():
        raise FileNotFoundError(
            "team_model_ratings_with_fifa.csv not found. Run scripts/merge_fifa_rankings.py first."
        )

    ratings_with_fifa = pd.read_csv(input_path, encoding=DEFAULT_ENCODING)
    ratings_v2 = build_team_model_ratings_v2(ratings_with_fifa)
    ratings_v2.to_csv(output_path, index=False, encoding=DEFAULT_ENCODING)

    fifa_enhanced_count = int((ratings_v2["model_score_v2_status"] == "fifa_enhanced").sum())
    fallback_count = int((ratings_v2["model_score_v2_status"] == "historical_fallback_no_fifa").sum())

    print(f"formula: {MODEL_SCORE_V2_FORMULA}")
    print(
        "weights used: "
        f"fifa={DEFAULT_FIFA_WEIGHT}, "
        f"historical={DEFAULT_HISTORICAL_WEIGHT}, "
        f"reliability={DEFAULT_RELIABILITY_WEIGHT}"
    )
    print(f"total teams: {len(ratings_v2)}")
    print(f"fifa_enhanced count: {fifa_enhanced_count}")
    print(f"historical_fallback count: {fallback_count}")
    print("top 25 by model_score_v2:")
    columns = [
        "model_team_name",
        "model_score_v2",
        "model_tier_v2",
        "fifa_rank",
        "fifa_points",
        "ranking_score",
        "model_score_v2_status",
    ]
    print(ratings_v2[columns].head(25).to_string(index=False))
    print(f"output path: {output_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
