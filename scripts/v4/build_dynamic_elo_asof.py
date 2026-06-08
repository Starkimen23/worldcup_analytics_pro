"""Build dynamic international Elo ratings as-of each match."""

from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path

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


def main() -> None:
    parser = argparse.ArgumentParser(description="Build v4 dynamic Elo as-of table.")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--source", default="international_matches_clean", choices=["international_matches_clean"])
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()

    ensure_v4_dirs()
    if args.dry_run:
        print({"dry_run": True, "input": rel(INPUT_PATH), "output": rel(OUTPUT_PATH), "input_exists": INPUT_PATH.exists()})
        return
    if OUTPUT_PATH.exists() and not args.force:
        print(f"exists: {rel(OUTPUT_PATH)} (use --force to overwrite)")
        return
    if not INPUT_PATH.exists():
        raise FileNotFoundError(f"Missing input: {INPUT_PATH}")
    matches = pd.read_csv(INPUT_PATH, low_memory=False)
    elo = build_dynamic_elo(matches)
    write_csv(elo, OUTPUT_PATH)
    write_metadata(
        "team_dynamic_elo_asof",
        OUTPUT_PATH,
        args.source,
        rel(INPUT_PATH),
        False,
        len(elo),
        "Dynamic Elo is leakage-aware for the supplied match universe because pre-match ratings are recorded before each update.",
    )


def build_dynamic_elo(matches: pd.DataFrame) -> pd.DataFrame:
    ratings: dict[str, float] = {}
    names: dict[str, str] = {}
    rows = []
    ordered = matches.copy()
    ordered["match_date_parsed"] = pd.to_datetime(ordered["match_date"], errors="coerce")
    ordered = ordered.dropna(subset=["match_date_parsed"]).sort_values(["match_date_parsed", "home_team", "away_team"])
    for idx, match in enumerate(ordered.itertuples(index=False), start=1):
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
