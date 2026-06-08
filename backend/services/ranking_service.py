"""Ranking service functions."""

from __future__ import annotations

import pandas as pd

from src.config import DEFAULT_ENCODING
from src.ratings import RATINGS_DATA_DIR

RANKING_COLUMNS = [
    "team_name",
    "model_team_name",
    "matches_played",
    "sample_size_label",
    "is_model_eligible",
    "model_score_v3",
    "model_score_v3_rank",
    "model_score_v3_status",
    "model_score_v31",
    "model_score_v31_rank",
    "model_score_v31_status",
    "advanced_signal_component",
    "recent_xg_score",
    "market_value_score",
    "xg_for_per_match",
    "xg_against_per_match",
    "xg_diff_per_match",
    "shots_for_per_match",
    "goals_for_per_match",
    "xg_matches",
    "squad_market_value_eur",
    "top26_market_value_eur",
    "avg_player_market_value_eur",
    "median_player_market_value_eur",
    "players_with_market_value",
    "xg_source",
    "market_source",
    "fifa_component",
    "elo_component",
    "historical_component",
    "reliability_component",
    "data_quality_component",
    "elo_rating",
    "elo_rank",
    "model_score_v2",
    "model_tier_v2",
    "model_score_v2_status",
    "fifa_current_strength_score",
    "historical_strength_score",
    "power_rating",
    "reliability_score",
    "adjusted_power_rating",
    "ranking_score",
    "rating_tier",
    "fifa_rank",
    "fifa_points",
    "fifa_team_name",
    "fifa_match_status",
]


def get_model_rankings(limit: int = 50, eligible_only: bool = True) -> list[dict]:
    """Return internal model rankings as JSON-friendly records."""
    ratings = _load_rankings_source().copy()
    if eligible_only and "is_model_eligible" in ratings.columns:
        ratings = ratings[ratings["is_model_eligible"].fillna(False).astype(bool)].copy()

    if "model_score_v31" in ratings.columns:
        ratings["model_score_v31"] = pd.to_numeric(ratings["model_score_v31"], errors="coerce")
        ratings = ratings.sort_values(
            ["model_score_v31", "model_score_v3", "model_score_v2", "ranking_score", "model_team_name"],
            ascending=[False, False, False, False, True],
            na_position="last",
        )
    elif "model_score_v3" in ratings.columns:
        ratings["model_score_v3"] = pd.to_numeric(ratings["model_score_v3"], errors="coerce")
        ratings = ratings.sort_values(
            ["model_score_v3", "model_score_v2", "ranking_score", "model_team_name"],
            ascending=[False, False, False, True],
            na_position="last",
        )
    elif "model_score_v2" in ratings.columns:
        ratings["model_score_v2"] = pd.to_numeric(ratings["model_score_v2"], errors="coerce")
        ratings = ratings.sort_values(
            ["model_score_v2", "ranking_score", "model_team_name"],
            ascending=[False, False, True],
            na_position="last",
        )
    elif "ranking_score" in ratings.columns:
        ratings["ranking_score"] = pd.to_numeric(ratings["ranking_score"], errors="coerce")
        ratings = ratings.sort_values(
            ["ranking_score", "adjusted_power_rating", "model_team_name"],
            ascending=[False, False, True],
            na_position="last",
        )

    columns = [column for column in RANKING_COLUMNS if column in ratings.columns]
    result = ratings[columns].head(limit)
    return _records(result)


def has_fifa_ranking_data() -> bool:
    """Return whether the ranking source includes FIFA fields."""

    ratings = _load_rankings_source()
    if not {"fifa_rank", "fifa_points", "fifa_match_status"}.issubset(ratings.columns):
        return False
    return bool((ratings["fifa_match_status"] == "matched").any())


def _load_rankings_source() -> pd.DataFrame:
    v31_path = RATINGS_DATA_DIR / "team_model_ratings_v31.csv"
    v3_path = RATINGS_DATA_DIR / "team_model_ratings_v3.csv"
    v2_path = RATINGS_DATA_DIR / "team_model_ratings_v2.csv"
    with_fifa_path = RATINGS_DATA_DIR / "team_model_ratings_with_fifa.csv"
    default_path = RATINGS_DATA_DIR / "team_model_ratings.csv"
    if v31_path.exists():
        path = v31_path
    elif v3_path.exists():
        path = v3_path
    elif v2_path.exists():
        path = v2_path
    elif with_fifa_path.exists():
        path = with_fifa_path
    else:
        path = default_path
    if not path.exists():
        raise FileNotFoundError(
            "Model ratings not found. Run scripts/build_model_team_ratings.py first."
        )
    return pd.read_csv(path, encoding=DEFAULT_ENCODING)


def _records(df: pd.DataFrame) -> list[dict]:
    cleaned = df.where(pd.notna(df), None)
    return cleaned.to_dict("records")
