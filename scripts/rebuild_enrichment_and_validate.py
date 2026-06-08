"""Rebuild optional enrichment features and refresh FIFA-dominant model v3."""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.config import DEFAULT_ENCODING  # noqa: E402
from src.elo_ratings import ELO_OUTPUT_PATH  # noqa: E402
from src.enrichment_features.market_value_features import (  # noqa: E402
    build_market_value_features,
    load_market_value_inputs,
    save_market_value_features,
)
from src.enrichment_features.xg_features import build_xg_features, load_xg_input, save_xg_features  # noqa: E402
from src.fifa_ranking import load_fifa_ranking  # noqa: E402
from src.model_ratings_v3 import FIFA_WEIGHT, SUPPORTING_DATA_WEIGHT, build_model_ratings_v3  # noqa: E402
from src.paths import DIAGNOSTICS_DATA_DIR, PROCESSED_DATA_DIR, ensure_directories  # noqa: E402
from src.wc2026_official_data import load_team_aliases  # noqa: E402

RATINGS_DIR = PROCESSED_DATA_DIR / "ratings"
V2_PATH = RATINGS_DIR / "team_model_ratings_v2.csv"
V3_PATH = RATINGS_DIR / "team_model_ratings_v3.csv"


def main() -> None:
    ensure_directories()
    xg_features = build_xg_features(load_xg_input())
    market_player, market_squad = load_market_value_inputs()
    market_features = build_market_value_features(market_player, market_squad)
    xg_path = save_xg_features(xg_features)
    market_path = save_market_value_features(market_features)

    ratings_v2 = pd.read_csv(V2_PATH, encoding=DEFAULT_ENCODING)
    fifa = load_fifa_ranking()
    elo = pd.read_csv(ELO_OUTPUT_PATH, encoding=DEFAULT_ENCODING) if ELO_OUTPUT_PATH.exists() else pd.DataFrame()
    aliases = load_team_aliases()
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

    diagnostics = pd.DataFrame(
        [
            {"metric": "fifa_weight", "value": FIFA_WEIGHT},
            {"metric": "supporting_data_weight", "value": SUPPORTING_DATA_WEIGHT},
            {"metric": "teams", "value": len(ratings_v3)},
            {"metric": "teams_with_xg", "value": int(ratings_v3["recent_xg_score"].notna().sum())},
            {"metric": "teams_with_market_value", "value": int(ratings_v3["market_value_score"].notna().sum())},
        ]
    )
    diagnostics_path = DIAGNOSTICS_DATA_DIR / "enrichment_validation_report.csv"
    diagnostics.to_csv(diagnostics_path, index=False, encoding=DEFAULT_ENCODING)
    print("Enrichment rebuilt")
    print(f"xg_features: {xg_path}")
    print(f"market_value_features: {market_path}")
    print(f"ratings_v3: {V3_PATH}")
    print(f"diagnostics: {diagnostics_path}")
    print(diagnostics.to_string(index=False))


if __name__ == "__main__":
    main()
