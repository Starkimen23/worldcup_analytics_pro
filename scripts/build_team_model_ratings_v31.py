"""Build conservative ensemble_v3_1 ratings."""

from __future__ import annotations

import sys
from pathlib import Path
import json

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.config import DEFAULT_ENCODING  # noqa: E402
from src.enrichment_features.market_value_features import MARKET_VALUE_FEATURES_PATH  # noqa: E402
from src.enrichment_features.team_enrichment_features import TEAM_ENRICHMENT_FEATURES_PATH  # noqa: E402
from src.enrichment_features.xg_features import XG_FEATURES_PATH  # noqa: E402
from src.model_ratings_v31 import build_model_ratings_v31  # noqa: E402
from src.paths import DIAGNOSTICS_DATA_DIR, PROCESSED_DATA_DIR  # noqa: E402

RATINGS_DIR = PROCESSED_DATA_DIR / "ratings"
V3_PATH = RATINGS_DIR / "team_model_ratings_v3.csv"
V31_PATH = RATINGS_DIR / "team_model_ratings_v31.csv"
SELECTED_CONFIG_PATH = DIAGNOSTICS_DATA_DIR / "model_v31_selected_config.json"


def main() -> None:
    ratings_v3 = pd.read_csv(V3_PATH, encoding=DEFAULT_ENCODING)
    team_enrichment = _read_optional(TEAM_ENRICHMENT_FEATURES_PATH)
    xg = _read_optional(XG_FEATURES_PATH)
    market = _read_optional(MARKET_VALUE_FEATURES_PATH)
    weights = _read_selected_weights()
    ratings_v31 = build_model_ratings_v31(
        ratings_v3,
        xg,
        market,
        team_enrichment_features_df=team_enrichment,
        base_v3_weight=weights["base_v3_weight"],
        xg_weight=weights["xg_weight"],
        market_weight=weights["market_weight"],
    )
    V31_PATH.parent.mkdir(parents=True, exist_ok=True)
    ratings_v31.to_csv(V31_PATH, index=False, encoding=DEFAULT_ENCODING)
    advanced_rows = int((ratings_v31["model_score_v31_status"] != "fallback_v3_no_advanced_coverage").sum())
    print("team_model_ratings_v31 built")
    print(f"teams: {len(ratings_v31)}")
    print(f"advanced_rows: {advanced_rows}")
    print(f"fallback_rows: {len(ratings_v31) - advanced_rows}")
    print(f"weights: {weights}")
    print(f"output: {V31_PATH}")


def _read_optional(path: Path) -> pd.DataFrame:
    if not path.exists():
        return pd.DataFrame()
    df = pd.read_csv(path, encoding=DEFAULT_ENCODING)
    return df if not df.empty else pd.DataFrame()


def _read_selected_weights() -> dict[str, float]:
    defaults = {"base_v3_weight": 0.90, "xg_weight": 0.05, "market_weight": 0.05}
    if not SELECTED_CONFIG_PATH.exists():
        return defaults
    try:
        payload = json.loads(SELECTED_CONFIG_PATH.read_text(encoding=DEFAULT_ENCODING))
    except Exception:
        return defaults
    weights = payload.get("weights", payload)
    return {
        "base_v3_weight": float(weights.get("base_v3_weight", defaults["base_v3_weight"])),
        "xg_weight": float(weights.get("xg_weight", defaults["xg_weight"])),
        "market_weight": float(weights.get("market_weight", defaults["market_weight"])),
    }


if __name__ == "__main__":
    main()
