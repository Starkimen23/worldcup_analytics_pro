"""Build canonical team enrichment table from real xG and market-value datasets."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.config import DEFAULT_ENCODING  # noqa: E402
from src.enrichment_features.market_value_features import MARKET_VALUE_FEATURES_PATH, PLAYER_MARKET_VALUE_NORMALIZED_PATH  # noqa: E402
from src.enrichment_features.team_enrichment_features import save_team_enrichment_features  # noqa: E402
from src.enrichment_features.team_enrichment_features import build_team_enrichment_features  # noqa: E402
from src.enrichment_features.xg_features import XG_FEATURES_PATH  # noqa: E402
from src.paths import ENRICHMENT_DATA_DIR, PROCESSED_DATA_DIR  # noqa: E402
from src.wc2026_official_data import load_team_aliases  # noqa: E402

RATINGS_DIR = PROCESSED_DATA_DIR / "ratings"
RATINGS_CANDIDATES = [
    RATINGS_DIR / "team_model_ratings_v31.csv",
    RATINGS_DIR / "team_model_ratings_v3.csv",
    RATINGS_DIR / "team_model_ratings_v2.csv",
]
STATSBOMB_SHOTS_XG_PATH = ENRICHMENT_DATA_DIR / "statsbomb_shots_xg.csv"


def main() -> None:
    ratings = _read_first_existing(RATINGS_CANDIDATES)
    xg = _read_optional(XG_FEATURES_PATH)
    shots = _read_optional(STATSBOMB_SHOTS_XG_PATH)
    market = _read_optional(MARKET_VALUE_FEATURES_PATH)
    player_market = _read_optional(PLAYER_MARKET_VALUE_NORMALIZED_PATH)
    result = build_team_enrichment_features(
        ratings,
        xg_features_df=xg,
        shots_xg_df=shots,
        team_market_value_df=market,
        player_market_value_df=player_market,
        aliases_df=load_team_aliases(),
    )
    features_path, unmatched_path = save_team_enrichment_features(result.features, result.unmatched)
    summary = {
        "rows": len(result.features),
        "with_xg": int(result.features["has_xg"].sum()),
        "with_market_value": int(result.features["has_market_value"].sum()),
        "with_both": int((result.features["has_xg"] & result.features["has_market_value"]).sum()),
        "fallback_without_enrichment": int((~result.features["has_xg"] & ~result.features["has_market_value"]).sum()),
        "unmatched_rows": len(result.unmatched),
        "features_path": str(features_path),
        "unmatched_path": str(unmatched_path),
    }
    print(json.dumps(summary, indent=2, ensure_ascii=True))


def _read_first_existing(paths: list[Path]) -> pd.DataFrame:
    for path in paths:
        if path.exists():
            return pd.read_csv(path, encoding=DEFAULT_ENCODING)
    raise FileNotFoundError("No model ratings file found for team enrichment build.")


def _read_optional(path: Path) -> pd.DataFrame:
    if not path.exists():
        return pd.DataFrame()
    df = pd.read_csv(path, encoding=DEFAULT_ENCODING)
    return df if not df.empty else pd.DataFrame()


if __name__ == "__main__":
    main()
