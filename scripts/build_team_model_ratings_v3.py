"""Build professional ensemble_v3 team ratings."""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.config import DEFAULT_ENCODING  # noqa: E402
from src.elo_ratings import ELO_OUTPUT_PATH, build_elo_ratings, save_elo_ratings  # noqa: E402
from src.fifa_ranking import load_fifa_ranking  # noqa: E402
from src.model_ratings_v3 import build_model_ratings_v3  # noqa: E402
from src.model_ratings_v3 import FIFA_WEIGHT, SUPPORTING_DATA_WEIGHT  # noqa: E402
from src.paths import PROCESSED_DATA_DIR  # noqa: E402
from src.wc2026_official_data import load_team_aliases  # noqa: E402
from src.worldcup_data_loader import load_worldcup_csv  # noqa: E402
from src.enrichment_features.market_value_features import MARKET_VALUE_FEATURES_PATH  # noqa: E402
from src.enrichment_features.xg_features import XG_FEATURES_PATH  # noqa: E402

RATINGS_DIR = PROCESSED_DATA_DIR / "ratings"
V2_PATH = RATINGS_DIR / "team_model_ratings_v2.csv"
V3_PATH = RATINGS_DIR / "team_model_ratings_v3.csv"


def main() -> None:
    ratings_v2 = pd.read_csv(V2_PATH, encoding=DEFAULT_ENCODING)
    fifa = load_fifa_ranking()
    if not ELO_OUTPUT_PATH.exists():
        elo = build_elo_ratings(load_worldcup_csv("matches"))
        save_elo_ratings(elo, ELO_OUTPUT_PATH)
    elo = pd.read_csv(ELO_OUTPUT_PATH, encoding=DEFAULT_ENCODING)
    aliases = load_team_aliases()
    xg_features = _load_optional_features(XG_FEATURES_PATH)
    market_features = _load_optional_features(MARKET_VALUE_FEATURES_PATH)
    ratings_v3 = build_model_ratings_v3(
        ratings_v2,
        fifa_df=fifa,
        elo_df=elo,
        aliases_df=aliases,
        xg_features_df=xg_features,
        market_value_features_df=market_features,
    )
    V3_PATH.parent.mkdir(parents=True, exist_ok=True)
    ratings_v3.to_csv(V3_PATH, index=False, encoding=DEFAULT_ENCODING)
    print("team_model_ratings_v3 built")
    print(f"formula: {FIFA_WEIGHT:.2f}*fifa_component + {SUPPORTING_DATA_WEIGHT:.2f}*supporting_data_component")
    print(f"teams: {len(ratings_v3)}")
    print(f"fifa_dominant_full_data: {int((ratings_v3['model_score_v3_status'] == 'fifa_dominant_full_data').sum())}")
    print(f"fifa_dominant_full_enrichment: {int((ratings_v3['model_score_v3_status'] == 'fifa_dominant_full_enrichment').sum())}")
    print(f"teams with recent_xg_score: {int(ratings_v3['recent_xg_score'].notna().sum())}")
    print(f"teams with market_value_score: {int(ratings_v3['market_value_score'].notna().sum())}")
    print(f"insufficient_fifa_data: {int((ratings_v3['model_score_v3_status'] == 'insufficient_fifa_data').sum())}")
    print(f"output: {V3_PATH}")
    print(
        ratings_v3[
            [
                "team_name",
                "model_score_v3_rank",
                "model_score_v3",
                "fifa_rank",
                "fifa_points",
                "fifa_component",
                "supporting_data_component",
                "model_score_v3_status",
            ]
        ]
        .head(20)
        .to_string(index=False)
    )


def _load_optional_features(path: Path) -> pd.DataFrame:
    if not path.exists():
        return pd.DataFrame()
    return pd.read_csv(path, encoding=DEFAULT_ENCODING)


if __name__ == "__main__":
    main()
