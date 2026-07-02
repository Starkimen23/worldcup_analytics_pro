"""Build dynamic international Elo ratings as-of each match."""

from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path
from typing import Any

import pandas as pd

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from common import (  # noqa: E402
    PROCESSED_V4_DIR,
    importance_k_factor,
    normalize_team,
    result_label,
    safe_float,
    write_csv,
    write_metadata,
    ensure_v4_dirs,
    rel,
)

INPUT_PATH = PROCESSED_V4_DIR / "international_matches_clean.csv"
OUTPUT_PATH = PROCESSED_V4_DIR / "team_dynamic_elo_asof.csv"
CURRENT_OUTPUT_PATH = PROCESSED_V4_DIR / "team_current_elo.csv"
DEFAULT_ELO_RATING = 1500.0


def main() -> None:
    parser = argparse.ArgumentParser(description="Build v4 dynamic Elo as-of table.")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--source", default="international_matches_clean", choices=["international_matches_clean"])
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()

    ensure_v4_dirs()
    if args.dry_run:
        print(
            {
                "dry_run": True,
                "input": rel(INPUT_PATH),
                "output": rel(OUTPUT_PATH),
                "current_output": rel(CURRENT_OUTPUT_PATH),
                "input_exists": INPUT_PATH.exists(),
            }
        )
        return
    if OUTPUT_PATH.exists() and not args.force:
        print(f"exists: {rel(OUTPUT_PATH)} (use --force to overwrite)")
        return
    if not INPUT_PATH.exists():
        raise FileNotFoundError(f"Missing input: {INPUT_PATH}")
    matches = pd.read_csv(INPUT_PATH, low_memory=False)
    elo = build_dynamic_elo(matches)
    write_csv(elo, OUTPUT_PATH)
    current = derive_current_elo(elo)
    write_csv(current, CURRENT_OUTPUT_PATH)
    write_metadata(
        "team_dynamic_elo_asof",
        OUTPUT_PATH,
        args.source,
        rel(INPUT_PATH),
        False,
        len(elo),
        "Dynamic Elo is leakage-aware for the supplied match universe because pre-match ratings are recorded before each update.",
        extra={"current_elo_output_path": rel(CURRENT_OUTPUT_PATH)},
    )
    write_metadata(
        "team_current_elo",
        CURRENT_OUTPUT_PATH,
        args.source,
        rel(OUTPUT_PATH),
        False,
        len(current),
        "Current team Elo state derived from the latest post-match dynamic Elo row for each team.",
    )


def build_dynamic_elo(
    matches: pd.DataFrame,
    initial_ratings: dict[str, float] | None = None,
    start_index: int = 1,
) -> pd.DataFrame:
    ratings: dict[str, float] = dict(initial_ratings or {})
    names: dict[str, str] = {}
    rows = []
    ordered = prepare_matches_for_elo(matches)
    for idx, match in enumerate(ordered.itertuples(index=False), start=start_index):
        home = str(match.home_team)
        away = str(match.away_team)
        home_key = normalize_team(home)
        away_key = normalize_team(away)
        names[home_key] = home
        names[away_key] = away
        home_pre = ratings.get(home_key, 1500.0)
        away_pre = ratings.get(away_key, 1500.0)
        neutral = parse_bool(getattr(match, "neutral", True), default=True)
        home_advantage = 0.0 if neutral else 50.0
        expected_home = 1.0 / (1.0 + 10.0 ** (-((home_pre + home_advantage) - away_pre) / 400.0))
        home_score = int(match.home_score)
        away_score = int(match.away_score)
        outcome_home = 1.0 if home_score > away_score else 0.5 if home_score == away_score else 0.0
        margin = abs(home_score - away_score)
        margin_multiplier = 1.0 if margin <= 1 else 1.25 if margin == 2 else 1.5
        importance = str(getattr(match, "match_importance", "other"))
        k = importance_k_factor(importance) * margin_multiplier
        change = k * (outcome_home - expected_home)
        home_post = home_pre + change
        away_post = away_pre - change
        ratings[home_key] = home_post
        ratings[away_key] = away_post
        rows.append(
            {
                "match_index": idx,
                "match_key": str(match.match_key),
                "match_date": match.match_date,
                "home_team": home,
                "away_team": away,
                "home_score": home_score,
                "away_score": away_score,
                "actual_result": result_label(home_score, away_score),
                "match_importance": importance,
                "neutral": neutral,
                "home_advantage_points": home_advantage,
                "elo_pre_home": round(home_pre, 4),
                "elo_pre_away": round(away_pre, 4),
                "elo_diff_pre": round((home_pre + home_advantage) - away_pre, 4),
                "expected_home_result": round(expected_home, 6),
                "k_factor": round(k, 4),
                "elo_change_home": round(change, 4),
                "elo_post_home": round(home_post, 4),
                "elo_post_away": round(away_post, 4),
                "team_name_normalized_home": home_key,
                "team_name_normalized_away": away_key,
                "leakage_safe_feature": True,
            }
        )
    return pd.DataFrame(rows)


def prepare_matches_for_elo(matches: pd.DataFrame) -> pd.DataFrame:
    """Normalize source matches and add a stable key/sort order for Elo."""
    required = {"match_date", "home_team", "away_team", "home_score", "away_score"}
    missing = sorted(required - set(matches.columns))
    if missing:
        raise ValueError(f"Missing required Elo match columns: {missing}")

    ordered = matches.copy()
    ordered["match_date_parsed"] = pd.to_datetime(ordered["match_date"], errors="coerce")
    ordered["home_score"] = pd.to_numeric(ordered["home_score"], errors="coerce")
    ordered["away_score"] = pd.to_numeric(ordered["away_score"], errors="coerce")
    ordered = ordered.dropna(
        subset=["match_date_parsed", "home_team", "away_team", "home_score", "away_score"]
    ).copy()
    ordered["home_score"] = ordered["home_score"].astype(int)
    ordered["away_score"] = ordered["away_score"].astype(int)
    ordered["team_name_normalized_home"] = ordered["home_team"].map(normalize_team)
    ordered["team_name_normalized_away"] = ordered["away_team"].map(normalize_team)
    if "match_key" not in ordered.columns:
        ordered["match_key"] = pd.NA
    missing_key = ordered["match_key"].isna() | ordered["match_key"].astype(str).str.strip().eq("")
    if missing_key.any():
        ordered.loc[missing_key, "match_key"] = ordered.loc[missing_key].apply(
            lambda row: build_match_key(
                row["match_date"],
                row["home_team"],
                row["away_team"],
                row["home_score"],
                row["away_score"],
            ),
            axis=1,
        )
    ordered["match_key"] = ordered["match_key"].astype(str)
    ordered = ordered.drop_duplicates("match_key", keep="last")
    return ordered.sort_values(
        ["match_date_parsed", "home_team", "away_team", "match_key"]
    ).reset_index(drop=True)


def build_match_key(
    match_date: Any,
    home_team: Any,
    away_team: Any,
    home_score: Any,
    away_score: Any,
) -> str:
    return (
        f"{match_date}|{normalize_team(home_team)}|{normalize_team(away_team)}|"
        f"{int(home_score)}|{int(away_score)}"
    )


def ensure_elo_match_keys(elo: pd.DataFrame) -> pd.DataFrame:
    """Return Elo history with match_key populated for legacy artifacts."""
    history = elo.copy()
    if history.empty:
        return history
    if "match_key" not in history.columns:
        history["match_key"] = pd.NA
    missing_key = history["match_key"].isna() | history["match_key"].astype(str).str.strip().eq("")
    if missing_key.any():
        history.loc[missing_key, "match_key"] = history.loc[missing_key].apply(
            lambda row: build_match_key(
                row["match_date"],
                row["home_team"],
                row["away_team"],
                row["home_score"],
                row["away_score"],
            ),
            axis=1,
        )
    history["match_key"] = history["match_key"].astype(str)
    return history


def derive_rating_state(
    elo_history: pd.DataFrame,
) -> tuple[dict[str, float], dict[str, str], dict[str, int], dict[str, str], dict[str, int]]:
    ratings: dict[str, float] = {}
    names: dict[str, str] = {}
    counts: dict[str, int] = {}
    last_match_date: dict[str, str] = {}
    last_match_index: dict[str, int] = {}
    for row in sort_elo_history(ensure_elo_match_keys(elo_history)).to_dict("records"):
        home = str(row["home_team"])
        away = str(row["away_team"])
        home_key = normalize_team(home)
        away_key = normalize_team(away)
        ratings[home_key] = safe_float(row.get("elo_post_home"), DEFAULT_ELO_RATING)
        ratings[away_key] = safe_float(row.get("elo_post_away"), DEFAULT_ELO_RATING)
        names[home_key] = home
        names[away_key] = away
        counts[home_key] = counts.get(home_key, 0) + 1
        counts[away_key] = counts.get(away_key, 0) + 1
        match_date = str(row.get("match_date"))
        match_index = int(safe_float(row.get("match_index"), 0.0))
        last_match_date[home_key] = match_date
        last_match_date[away_key] = match_date
        last_match_index[home_key] = match_index
        last_match_index[away_key] = match_index
    return ratings, names, counts, last_match_date, last_match_index


def derive_current_elo(elo_history: pd.DataFrame) -> pd.DataFrame:
    ratings, names, counts, last_match_date, last_match_index = derive_rating_state(elo_history)
    rows = [
        {
            "team_name": names.get(team_key, team_key),
            "team_normalized": team_key,
            "elo_rating": round(rating, 4),
            "matches_count": counts.get(team_key, 0),
            "last_match_date": last_match_date.get(team_key),
            "last_match_index": last_match_index.get(team_key),
            "elo_status": "rated" if counts.get(team_key, 0) > 0 else "unrated",
        }
        for team_key, rating in ratings.items()
    ]
    current = pd.DataFrame(rows)
    if current.empty:
        return pd.DataFrame(
            columns=[
                "team_name",
                "team_normalized",
                "elo_rating",
                "elo_rank",
                "elo_score_0_100",
                "matches_count",
                "last_match_date",
                "last_match_index",
                "elo_status",
            ]
        )
    current = current.sort_values(["elo_rating", "team_name"], ascending=[False, True]).reset_index(drop=True)
    current["elo_rank"] = range(1, len(current) + 1)
    current["elo_score_0_100"] = min_max_elo_score(current["elo_rating"])
    return current[
        [
            "team_name",
            "team_normalized",
            "elo_rating",
            "elo_rank",
            "elo_score_0_100",
            "matches_count",
            "last_match_date",
            "last_match_index",
            "elo_status",
        ]
    ]


def min_max_elo_score(values: pd.Series) -> pd.Series:
    ratings = pd.to_numeric(values, errors="coerce")
    min_rating = ratings.min()
    max_rating = ratings.max()
    if pd.isna(min_rating) or pd.isna(max_rating):
        return pd.Series([0.0] * len(ratings), index=ratings.index)
    if min_rating == max_rating:
        return pd.Series([50.0] * len(ratings), index=ratings.index)
    return (((ratings - min_rating) / (max_rating - min_rating)) * 100.0).round(2)


def sort_elo_history(elo_history: pd.DataFrame) -> pd.DataFrame:
    history = elo_history.copy()
    if history.empty:
        return history
    history["match_date_parsed"] = pd.to_datetime(history["match_date"], errors="coerce")
    if "match_index" not in history.columns:
        history["match_index"] = range(1, len(history) + 1)
    history["match_index"] = pd.to_numeric(history["match_index"], errors="coerce")
    return history.sort_values(
        ["match_index", "match_date_parsed", "home_team", "away_team", "match_key"],
        na_position="last",
    ).reset_index(drop=True)


def validate_no_temporal_leakage(elo_history: pd.DataFrame, tolerance: float = 0.001) -> None:
    """Validate every pre-match Elo equals the state before that row is applied."""
    required = {
        "match_date",
        "home_team",
        "away_team",
        "home_score",
        "away_score",
        "elo_pre_home",
        "elo_pre_away",
        "elo_post_home",
        "elo_post_away",
    }
    missing = sorted(required - set(elo_history.columns))
    if missing:
        raise ValueError(f"Missing dynamic Elo columns: {missing}")

    history = sort_elo_history(ensure_elo_match_keys(elo_history))
    if history["match_key"].duplicated().any():
        duplicated = history.loc[history["match_key"].duplicated(), "match_key"].head(5).tolist()
        raise ValueError(f"Duplicate dynamic Elo match_key values detected: {duplicated}")

    ratings: dict[str, float] = {}
    for row in history.to_dict("records"):
        home_key = normalize_team(row["home_team"])
        away_key = normalize_team(row["away_team"])
        expected_home_pre = ratings.get(home_key, DEFAULT_ELO_RATING)
        expected_away_pre = ratings.get(away_key, DEFAULT_ELO_RATING)
        home_pre = safe_float(row.get("elo_pre_home"), DEFAULT_ELO_RATING)
        away_pre = safe_float(row.get("elo_pre_away"), DEFAULT_ELO_RATING)
        if abs(home_pre - expected_home_pre) > tolerance:
            raise ValueError(
                "Temporal leakage/inconsistent home Elo pre-state for "
                f"{row.get('match_key')}: expected {expected_home_pre}, found {home_pre}"
            )
        if abs(away_pre - expected_away_pre) > tolerance:
            raise ValueError(
                "Temporal leakage/inconsistent away Elo pre-state for "
                f"{row.get('match_key')}: expected {expected_away_pre}, found {away_pre}"
            )
        ratings[home_key] = safe_float(row.get("elo_post_home"), home_pre)
        ratings[away_key] = safe_float(row.get("elo_post_away"), away_pre)


def parse_bool(value: object, default: bool = True) -> bool:
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return default
    if isinstance(value, bool):
        return value
    text = str(value).strip().casefold()
    if text in {"true", "1", "yes", "y"}:
        return True
    if text in {"false", "0", "no", "n"}:
        return False
    return default


if __name__ == "__main__":
    main()
