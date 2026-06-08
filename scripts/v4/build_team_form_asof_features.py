"""Build rolling team form and strength-of-schedule features as-of each match."""

from __future__ import annotations

import argparse
import sys
from collections import defaultdict
from pathlib import Path

import pandas as pd

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from common import (  # noqa: E402
    PROCESSED_V4_DIR,
    ensure_v4_dirs,
    normalize_team,
    points_for,
    rel,
    write_csv,
    write_metadata,
)

MATCHES_PATH = PROCESSED_V4_DIR / "international_matches_clean.csv"
ELO_PATH = PROCESSED_V4_DIR / "team_dynamic_elo_asof.csv"
OUTPUT_PATH = PROCESSED_V4_DIR / "team_form_asof_features.csv"


def main() -> None:
    parser = argparse.ArgumentParser(description="Build v4 rolling team form features as-of.")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--source", default="international_matches_clean", choices=["international_matches_clean"])
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()

    ensure_v4_dirs()
    if args.dry_run:
        print({"dry_run": True, "input": rel(MATCHES_PATH), "output": rel(OUTPUT_PATH), "input_exists": MATCHES_PATH.exists()})
        return
    if OUTPUT_PATH.exists() and not args.force:
        print(f"exists: {rel(OUTPUT_PATH)} (use --force to overwrite)")
        return
    matches = pd.read_csv(MATCHES_PATH, low_memory=False)
    elo = pd.read_csv(ELO_PATH, low_memory=False) if ELO_PATH.exists() else pd.DataFrame()
    features = build_form_features(matches, elo)
    write_csv(features, OUTPUT_PATH)
    write_metadata(
        "team_form_asof_features",
        OUTPUT_PATH,
        args.source,
        rel(MATCHES_PATH),
        False,
        len(features),
        "Rolling form uses only prior matches in the supplied match universe.",
    )


def build_form_features(matches: pd.DataFrame, elo: pd.DataFrame) -> pd.DataFrame:
    history: dict[str, list[dict[str, float | str]]] = defaultdict(list)
    last_date: dict[str, pd.Timestamp] = {}
    rows: list[dict[str, object]] = []
    ordered = matches.copy()
    ordered["match_date_parsed"] = pd.to_datetime(ordered["match_date"], errors="coerce")
    ordered = ordered.dropna(subset=["match_date_parsed"]).sort_values(["match_date_parsed", "home_team", "away_team"]).reset_index(drop=True)
    elo_lookup = {}
    if not elo.empty:
        for row in elo.to_dict("records"):
            key = (str(row.get("match_date")), normalize_team(row.get("home_team")), normalize_team(row.get("away_team")))
            elo_lookup[key] = row
    for match in ordered.to_dict("records"):
        date = pd.to_datetime(match["match_date"])
        home = str(match["home_team"])
        away = str(match["away_team"])
        home_key = normalize_team(home)
        away_key = normalize_team(away)
        elo_row = elo_lookup.get((str(match["match_date"]), home_key, away_key), {})
        rows.append(feature_row(match, home, away, "home", history[home_key], last_date.get(home_key), elo_row.get("elo_pre_away")))
        rows.append(feature_row(match, away, home, "away", history[away_key], last_date.get(away_key), elo_row.get("elo_pre_home")))
        home_score = int(match["home_score"])
        away_score = int(match["away_score"])
        importance = str(match.get("match_importance", "other"))
        history[home_key].append(
            {
                "date": str(match["match_date"]),
                "points": points_for(home_score, away_score),
                "goals_for": home_score,
                "goals_against": away_score,
                "opponent": away,
                "opponent_elo": float(elo_row.get("elo_pre_away", 1500.0) or 1500.0),
                "importance": importance,
            }
        )
        history[away_key].append(
            {
                "date": str(match["match_date"]),
                "points": points_for(away_score, home_score),
                "goals_for": away_score,
                "goals_against": home_score,
                "opponent": home,
                "opponent_elo": float(elo_row.get("elo_pre_home", 1500.0) or 1500.0),
                "importance": importance,
            }
        )
        last_date[home_key] = date
        last_date[away_key] = date
    return pd.DataFrame(rows)


def feature_row(match: dict[str, object], team: str, opponent: str, side: str, history: list[dict[str, object]], last_seen: pd.Timestamp | None, opponent_elo: object) -> dict[str, object]:
    last5 = history[-5:]
    last10 = history[-10:]
    last20 = history[-20:]
    date = pd.to_datetime(match["match_date"])
    return {
        "match_date": match["match_date"],
        "home_team": match["home_team"],
        "away_team": match["away_team"],
        "team": team,
        "opponent": opponent,
        "side": side,
        "team_normalized": normalize_team(team),
        "last_5_points": sum(float(row["points"]) for row in last5),
        "last_10_points": sum(float(row["points"]) for row in last10),
        "last_20_points": sum(float(row["points"]) for row in last20),
        "goals_for_last_10": sum(float(row["goals_for"]) for row in last10),
        "goals_against_last_10": sum(float(row["goals_against"]) for row in last10),
        "goal_diff_last_10": sum(float(row["goals_for"]) - float(row["goals_against"]) for row in last10),
        "win_rate_last_10": ratio(sum(1 for row in last10 if float(row["points"]) == 3.0), len(last10)),
        "clean_sheet_rate_last_10": ratio(sum(1 for row in last10 if float(row["goals_against"]) == 0.0), len(last10)),
        "opponent_adjusted_points_last_10": sum(float(row["points"]) * (float(row.get("opponent_elo", 1500.0)) / 1500.0) for row in last10),
        "opponent_adjusted_goal_diff_last_10": sum((float(row["goals_for"]) - float(row["goals_against"])) * (float(row.get("opponent_elo", 1500.0)) / 1500.0) for row in last10),
        "average_opponent_elo_last_10": average([float(row.get("opponent_elo", 1500.0)) for row in last10]),
        "days_since_last_match": int((date - last_seen).days) if last_seen is not None else pd.NA,
        "competitive_match_form": sum(float(row["points"]) for row in last10 if row.get("importance") != "friendly"),
        "friendly_form": sum(float(row["points"]) for row in last10 if row.get("importance") == "friendly"),
        "major_tournament_form": sum(float(row["points"]) for row in last10 if row.get("importance") == "major_tournament"),
        "matches_available_before_match": len(history),
        "opponent_elo_pre_match": opponent_elo,
        "leakage_safe_feature": True,
    }


def ratio(num: int, den: int) -> float:
    return round(num / den, 6) if den else 0.0


def average(values: list[float]) -> float:
    return round(sum(values) / len(values), 6) if values else 0.0


if __name__ == "__main__":
    main()
