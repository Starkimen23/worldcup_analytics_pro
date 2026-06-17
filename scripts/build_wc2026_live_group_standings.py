"""Build live WC2026 group standings and matchday labels from parsed results."""

from __future__ import annotations

import argparse
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.config import DEFAULT_ENCODING  # noqa: E402
from src.paths import FIFA_EXTERNAL_DIR, LIVE_DATA_DIR, ensure_directories  # noqa: E402

LIVE_RESULTS_PATH = LIVE_DATA_DIR / "live_worldcup_open_results.csv"
OFFICIAL_GROUPS_PATH = FIFA_EXTERNAL_DIR / "world_cup_2026_groups_official.csv"
STANDINGS_OUTPUT_PATH = LIVE_DATA_DIR / "live_worldcup_group_standings.csv"
MATCHDAY_OUTPUT_PATH = LIVE_DATA_DIR / "live_worldcup_matchdays.csv"


def main() -> int:
    parser = argparse.ArgumentParser(description="Build live WC2026 group standings from current results.")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()

    ensure_directories()
    if not LIVE_RESULTS_PATH.exists() or LIVE_RESULTS_PATH.stat().st_size == 0:
        raise FileNotFoundError(f"Missing live results: {LIVE_RESULTS_PATH}")
    if not OFFICIAL_GROUPS_PATH.exists():
        raise FileNotFoundError(f"Missing official groups: {OFFICIAL_GROUPS_PATH}")

    results = pd.read_csv(LIVE_RESULTS_PATH, encoding=DEFAULT_ENCODING, low_memory=False)
    groups = pd.read_csv(OFFICIAL_GROUPS_PATH, encoding=DEFAULT_ENCODING, low_memory=False)
    matchdays = build_matchdays(results)
    standings = build_group_standings(groups, results)

    print(f"live result rows={len(results)}")
    print(f"standings rows={len(standings)}")
    print(f"matchday rows={len(matchdays)}")
    if args.dry_run:
        print(f"dry-run: would write {STANDINGS_OUTPUT_PATH}")
        print(f"dry-run: would write {MATCHDAY_OUTPUT_PATH}")
        return 0
    if not args.force and (STANDINGS_OUTPUT_PATH.exists() or MATCHDAY_OUTPUT_PATH.exists()):
        raise SystemExit("Use --force to overwrite live standings outputs.")
    standings.to_csv(STANDINGS_OUTPUT_PATH, index=False, encoding=DEFAULT_ENCODING)
    matchdays.to_csv(MATCHDAY_OUTPUT_PATH, index=False, encoding=DEFAULT_ENCODING)
    print(f"written: {STANDINGS_OUTPUT_PATH}")
    print(f"written: {MATCHDAY_OUTPUT_PATH}")
    return 0


def build_matchdays(results: pd.DataFrame) -> pd.DataFrame:
    if results.empty:
        return pd.DataFrame()
    frame = results.copy()
    frame["match_date_sort"] = pd.to_datetime(frame["match_date"], errors="coerce")
    frame = frame.sort_values(["group_name", "match_date_sort", "match_id"]).reset_index(drop=True)
    played: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    rows: list[dict[str, Any]] = []
    for row in frame.to_dict("records"):
        group = str(row.get("group_name") or "")
        home = str(row.get("home_team") or "")
        away = str(row.get("away_team") or "")
        matchday = max(played[group][home], played[group][away]) + 1
        home_score = int(float(row["home_score"]))
        away_score = int(float(row["away_score"]))
        home_points, away_points = _points(home_score, away_score)
        rows.append(
            {
                "match_id": row.get("match_id"),
                "group_name": group,
                "matchday_in_group": matchday,
                "match_date": row.get("match_date"),
                "home_team": home,
                "away_team": away,
                "home_score": home_score,
                "away_score": away_score,
                "home_points": home_points,
                "away_points": away_points,
                "venue": row.get("venue"),
                "home_scorers": row.get("home_scorers"),
                "away_scorers": row.get("away_scorers"),
            }
        )
        played[group][home] += 1
        played[group][away] += 1
    return pd.DataFrame(rows)


def build_group_standings(groups: pd.DataFrame, results: pd.DataFrame) -> pd.DataFrame:
    standings: dict[tuple[str, str], dict[str, Any]] = {}
    for row in groups.to_dict("records"):
        group = str(row.get("group_name") or "")
        team = str(row.get("team_name") or "")
        standings[(group, team)] = _empty_team_row(group, team)

    for row in results.dropna(subset=["home_team", "away_team", "home_score", "away_score"]).to_dict("records"):
        group = str(row.get("group_name") or "")
        home = str(row.get("home_team") or "")
        away = str(row.get("away_team") or "")
        home_score = int(float(row["home_score"]))
        away_score = int(float(row["away_score"]))
        _apply_result(standings.setdefault((group, home), _empty_team_row(group, home)), home_score, away_score)
        _apply_result(standings.setdefault((group, away), _empty_team_row(group, away)), away_score, home_score)

    table = pd.DataFrame(standings.values())
    table["goal_difference"] = table["goals_for"] - table["goals_against"]
    table = table.sort_values(
        ["group_name", "points", "goal_difference", "goals_for", "team_name"],
        ascending=[True, False, False, False, True],
    ).reset_index(drop=True)
    table["group_rank"] = table.groupby("group_name").cumcount() + 1
    table["current_status"] = table["group_rank"].map(
        lambda rank: "top_2_current" if rank <= 2 else "third_current" if rank == 3 else "bottom_current"
    )
    return table[
        [
            "group_name",
            "group_rank",
            "team_name",
            "played",
            "wins",
            "draws",
            "losses",
            "goals_for",
            "goals_against",
            "goal_difference",
            "points",
            "current_status",
        ]
    ]


def _empty_team_row(group_name: str, team_name: str) -> dict[str, Any]:
    return {
        "group_name": group_name,
        "team_name": team_name,
        "played": 0,
        "wins": 0,
        "draws": 0,
        "losses": 0,
        "goals_for": 0,
        "goals_against": 0,
        "points": 0,
    }


def _apply_result(row: dict[str, Any], goals_for: int, goals_against: int) -> None:
    points, _ = _points(goals_for, goals_against)
    row["played"] += 1
    row["wins"] += int(points == 3)
    row["draws"] += int(points == 1)
    row["losses"] += int(points == 0)
    row["goals_for"] += goals_for
    row["goals_against"] += goals_against
    row["points"] += points


def _points(goals_a: int, goals_b: int) -> tuple[int, int]:
    if goals_a > goals_b:
        return 3, 0
    if goals_a < goals_b:
        return 0, 3
    return 1, 1


if __name__ == "__main__":
    raise SystemExit(main())
