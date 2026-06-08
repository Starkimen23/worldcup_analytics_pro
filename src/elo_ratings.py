"""Historical Elo ratings built from World Cup match results."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd

from src.config import DEFAULT_ENCODING
from src.paths import PROCESSED_DATA_DIR
from src.ratings import min_max_scale

ELO_OUTPUT_PATH = PROCESSED_DATA_DIR / "ratings" / "team_elo_ratings.csv"


def load_matches_for_elo(matches_df: pd.DataFrame) -> pd.DataFrame:
    """Prepare match rows for Elo calculation from flexible match schemas."""
    matches = matches_df.copy()
    team_a = _coalesce_first(matches, ["home_team_name", "team_1_name", "team1_name", "team_a", "home_team"])
    team_b = _coalesce_first(matches, ["away_team_name", "team_2_name", "team2_name", "team_b", "away_team"])
    score_a = _coalesce_first(matches, ["home_team_score", "team_1_score", "team1_score", "score_a", "home_score"])
    score_b = _coalesce_first(matches, ["away_team_score", "team_2_score", "team2_score", "score_b", "away_score"])
    missing = []
    if team_a is None:
        missing.append("home/team_a name")
    if team_b is None:
        missing.append("away/team_b name")
    if score_a is None:
        missing.append("home/team_a score")
    if score_b is None:
        missing.append("away/team_b score")
    if missing:
        raise ValueError("matches_df missing required Elo fields: " + ", ".join(missing))

    matches["match_date"] = pd.to_datetime(_coalesce_first(matches, ["match_date", "date", "start_date"]), errors="coerce")
    matches["year"] = matches["match_date"].dt.year
    if matches["year"].isna().all() and "year" in matches.columns:
        matches["year"] = pd.to_numeric(matches["year"], errors="coerce")
    matches["team_a"] = team_a
    matches["team_b"] = team_b
    matches["score_a"] = pd.to_numeric(score_a, errors="coerce")
    matches["score_b"] = pd.to_numeric(score_b, errors="coerce")
    matches["neutral_site"] = True
    columns = ["match_date", "year", "team_a", "team_b", "score_a", "score_b", "tournament_id", "tournament_name", "neutral_site"]
    for column in columns:
        if column not in matches.columns:
            matches[column] = None
    matches = matches.dropna(subset=["team_a", "team_b", "score_a", "score_b"]).copy()
    return matches[columns].sort_values(["match_date", "tournament_id"], na_position="last").reset_index(drop=True)


def expected_result(rating_a: float, rating_b: float) -> float:
    """Return Elo expected result for team A."""
    return 1 / (1 + 10 ** ((rating_b - rating_a) / 400))


def compute_match_outcome(score_a: int, score_b: int) -> float:
    """Return 1/0.5/0 outcome for team A."""
    if score_a > score_b:
        return 1.0
    if score_a == score_b:
        return 0.5
    return 0.0


def update_elo(
    rating_a: float,
    rating_b: float,
    score_a: int,
    score_b: int,
    k_factor: float = 40,
    goal_diff_multiplier: bool = True,
) -> tuple[float, float]:
    """Update Elo ratings for one match."""
    expected_a = expected_result(rating_a, rating_b)
    actual_a = compute_match_outcome(score_a, score_b)
    multiplier = _goal_diff_multiplier(abs(int(score_a) - int(score_b))) if goal_diff_multiplier else 1.0
    delta = k_factor * multiplier * (actual_a - expected_a)
    return rating_a + delta, rating_b - delta


def build_elo_ratings(
    matches_df: pd.DataFrame,
    initial_rating: float = 1500,
    k_factor: float = 40,
) -> pd.DataFrame:
    """Build final team Elo ratings from chronological match rows."""
    matches = load_matches_for_elo(matches_df)
    ratings: dict[str, float] = {}
    counts: dict[str, int] = {}
    last_year: dict[str, int | None] = {}
    for row in matches.itertuples(index=False):
        team_a = str(row.team_a)
        team_b = str(row.team_b)
        rating_a = ratings.get(team_a, initial_rating)
        rating_b = ratings.get(team_b, initial_rating)
        new_a, new_b = update_elo(rating_a, rating_b, int(row.score_a), int(row.score_b), k_factor=k_factor)
        ratings[team_a] = new_a
        ratings[team_b] = new_b
        counts[team_a] = counts.get(team_a, 0) + 1
        counts[team_b] = counts.get(team_b, 0) + 1
        last_year[team_a] = _safe_year(row.year)
        last_year[team_b] = _safe_year(row.year)
    elo = pd.DataFrame(
        [
            {
                "team_name": team_name,
                "elo_rating": round(rating, 2),
                "matches_count": counts.get(team_name, 0),
                "last_match_year": last_year.get(team_name),
                "elo_status": "rated" if counts.get(team_name, 0) > 0 else "unrated",
            }
            for team_name, rating in ratings.items()
        ]
    )
    if elo.empty:
        return pd.DataFrame(columns=["team_name", "elo_rating", "elo_rank", "matches_count", "last_match_year", "elo_status", "elo_score_0_100"])
    elo = normalize_elo_scores(elo)
    elo = elo.sort_values(["elo_rating", "team_name"], ascending=[False, True]).reset_index(drop=True)
    elo["elo_rank"] = range(1, len(elo) + 1)
    return elo[["team_name", "elo_rating", "elo_rank", "matches_count", "last_match_year", "elo_status", "elo_score_0_100"]]


def normalize_elo_scores(elo_df: pd.DataFrame) -> pd.DataFrame:
    """Add normalized 0-100 Elo score."""
    elo = elo_df.copy()
    elo["elo_score_0_100"] = min_max_scale(pd.to_numeric(elo["elo_rating"], errors="coerce")).round(2)
    return elo


def save_elo_ratings(elo_df: pd.DataFrame, output_path: Path | None = None) -> Path:
    """Save Elo ratings to processed ratings directory."""
    path = output_path or ELO_OUTPUT_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    elo_df.to_csv(path, index=False, encoding=DEFAULT_ENCODING)
    return path


def _goal_diff_multiplier(goal_diff: int) -> float:
    if goal_diff <= 1:
        return 1.0
    if goal_diff == 2:
        return 1.25
    return 1.5


def _safe_year(value: Any) -> int | None:
    try:
        if pd.isna(value):
            return None
        return int(value)
    except (TypeError, ValueError):
        return None


def _coalesce_first(df: pd.DataFrame, columns: list[str]) -> pd.Series | None:
    existing = [column for column in columns if column in df.columns]
    if not existing:
        return None
    if len(existing) == 1:
        return df[existing[0]]
    return df[existing].bfill(axis=1).iloc[:, 0]
