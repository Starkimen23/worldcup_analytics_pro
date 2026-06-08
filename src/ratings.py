"""Internal team rating builders for DraftAnalytica WC2026."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd

from src.config import DEFAULT_ENCODING
from src.paths import PROCESSED_DATA_DIR, ensure_directories

FEATURES_DATA_DIR = PROCESSED_DATA_DIR / "features"
RATINGS_DATA_DIR = PROCESSED_DATA_DIR / "ratings"

TEAM_INTERNAL_RATING_COLUMNS = [
    "team_id",
    "team_name",
    "matches_played",
    "historical_strength_score",
    "attack_rating",
    "defense_rating",
    "experience_rating",
    "penalty_rating",
    "tournament_success_rating",
    "power_rating",
    "rating_tier",
    "rating_notes",
]

INTERNAL_RATING_NOTE = (
    "Internal DraftAnalytica WC2026 rating based only on historical World Cup "
    "features; not external rank, external points, or Elo."
)


def min_max_scale(
    series: pd.Series,
    higher_is_better: bool = True,
) -> pd.Series:
    """Scale numeric values to 0-100 while handling NaN and constants."""
    numeric_series = pd.to_numeric(series, errors="coerce")
    result = pd.Series(0.0, index=series.index, dtype="float64")
    valid_mask = numeric_series.notna()

    if not valid_mask.any():
        return result

    valid_values = numeric_series[valid_mask]
    minimum = valid_values.min()
    maximum = valid_values.max()

    if minimum == maximum:
        result.loc[valid_mask] = 50.0
        return result

    scaled_values = ((valid_values - minimum) / (maximum - minimum)) * 100
    if not higher_is_better:
        scaled_values = 100 - scaled_values

    result.loc[valid_mask] = scaled_values
    return result


def safe_rate(numerator: Any, denominator: Any) -> float:
    """Return numerator / denominator, with zero for invalid denominators."""
    try:
        if pd.isna(numerator) or pd.isna(denominator) or float(denominator) == 0:
            return 0.0
        return float(numerator) / float(denominator)
    except (TypeError, ValueError):
        return 0.0


def assign_rating_tier(power_rating: float) -> str:
    """Classify an internal power rating into a readable tier."""
    if power_rating is None or pd.isna(power_rating):
        return "Unrated"

    if power_rating >= 85:
        return "Elite"
    if power_rating >= 70:
        return "Strong"
    if power_rating >= 55:
        return "Competitive"
    if power_rating >= 40:
        return "Developing"
    return "Long Shot"


def _empty_ratings_table() -> pd.DataFrame:
    return pd.DataFrame(columns=TEAM_INTERNAL_RATING_COLUMNS)


def _numeric_column(df: pd.DataFrame, column: str, default: float = 0.0) -> pd.Series:
    if column not in df.columns:
        return pd.Series([default] * len(df), index=df.index, dtype="float64")

    return pd.to_numeric(df[column], errors="coerce").fillna(default)


def _text_column(df: pd.DataFrame, column: str) -> pd.Series:
    if column not in df.columns:
        return pd.Series([None] * len(df), index=df.index, dtype="object")

    return df[column]


def _weighted_sum(parts: list[tuple[pd.Series, float]]) -> pd.Series:
    if not parts:
        return pd.Series(dtype="float64")

    result = pd.Series(0.0, index=parts[0][0].index, dtype="float64")
    for values, weight in parts:
        result = result + (values * weight)

    return result


def build_internal_team_ratings(features_df: pd.DataFrame) -> pd.DataFrame:
    """Build internal, explainable team ratings from historical features."""
    if features_df.empty:
        return _empty_ratings_table()

    features = features_df.copy()

    matches_played = _numeric_column(features, "matches_played")
    goals_for = _numeric_column(features, "goals_for")
    goals_against = _numeric_column(features, "goals_against")
    goal_difference = _numeric_column(features, "goal_difference")
    avg_goals_for = _numeric_column(features, "avg_goals_for")
    avg_goals_against = _numeric_column(features, "avg_goals_against")
    win_rate = _numeric_column(features, "win_rate")
    tournaments_played = _numeric_column(features, "tournaments_played")
    penalty_conversion_rate = _numeric_column(features, "penalty_conversion_rate")
    penalty_shootout_wins = _numeric_column(features, "penalty_shootout_wins")
    penalty_kicks_taken = _numeric_column(features, "penalty_kicks_taken")
    titles = _numeric_column(features, "titles")
    runner_up_finishes = _numeric_column(features, "runner_up_finishes")
    third_place_finishes = _numeric_column(features, "third_place_finishes")
    fourth_place_finishes = _numeric_column(features, "fourth_place_finishes")

    attack_rating = _weighted_sum(
        [
            (min_max_scale(avg_goals_for), 0.65),
            (min_max_scale(goals_for), 0.35),
        ]
    )
    defense_rating = _weighted_sum(
        [
            (min_max_scale(avg_goals_against, higher_is_better=False), 0.65),
            (min_max_scale(goals_against, higher_is_better=False), 0.35),
        ]
    )
    experience_rating = _weighted_sum(
        [
            (min_max_scale(matches_played), 0.65),
            (min_max_scale(tournaments_played), 0.35),
        ]
    )

    penalty_rating = pd.Series(50.0, index=features.index, dtype="float64")
    has_penalty_data = penalty_kicks_taken > 0
    if has_penalty_data.any():
        penalty_component = _weighted_sum(
            [
                (min_max_scale(penalty_conversion_rate), 0.70),
                (min_max_scale(penalty_shootout_wins), 0.30),
            ]
        )
        penalty_rating.loc[has_penalty_data] = penalty_component.loc[has_penalty_data]

    tournament_success_raw = (
        (titles * 4.0)
        + (runner_up_finishes * 2.5)
        + (third_place_finishes * 1.5)
        + (fourth_place_finishes * 1.0)
    )
    tournament_success_rating = min_max_scale(tournament_success_raw)

    historical_strength_score = _weighted_sum(
        [
            (min_max_scale(win_rate), 0.45),
            (min_max_scale(goal_difference), 0.30),
            (min_max_scale(tournaments_played), 0.15),
            (min_max_scale(matches_played), 0.10),
        ]
    )

    power_rating = _weighted_sum(
        [
            (historical_strength_score, 0.30),
            (attack_rating, 0.20),
            (defense_rating, 0.20),
            (experience_rating, 0.15),
            (penalty_rating, 0.05),
            (tournament_success_rating, 0.10),
        ]
    )

    ratings = pd.DataFrame(
        {
            "team_id": _text_column(features, "team_id"),
            "team_name": _text_column(features, "team_name"),
            "matches_played": matches_played.astype(int),
            "historical_strength_score": historical_strength_score.round(2),
            "attack_rating": attack_rating.round(2),
            "defense_rating": defense_rating.round(2),
            "experience_rating": experience_rating.round(2),
            "penalty_rating": penalty_rating.round(2),
            "tournament_success_rating": tournament_success_rating.round(2),
            "power_rating": power_rating.round(2),
        }
    )
    ratings["rating_tier"] = ratings["power_rating"].map(assign_rating_tier)
    ratings["rating_notes"] = INTERNAL_RATING_NOTE

    return ratings.sort_values(
        ["power_rating", "team_name"],
        ascending=[False, True],
    ).reset_index(drop=True)[TEAM_INTERNAL_RATING_COLUMNS]


def save_team_ratings(
    ratings_df: pd.DataFrame,
    output_path: Path | None = None,
) -> Path:
    """Save internal team ratings and return the output path."""
    ensure_directories()
    resolved_output_path = output_path or (
        RATINGS_DATA_DIR / "team_internal_ratings.csv"
    )
    resolved_output_path.parent.mkdir(parents=True, exist_ok=True)
    ratings_df.to_csv(resolved_output_path, index=False, encoding=DEFAULT_ENCODING)
    return resolved_output_path
