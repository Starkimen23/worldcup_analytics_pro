"""API-Football live update foundation for WC2026 data."""

from __future__ import annotations

import argparse
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd
from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.config import DEFAULT_ENCODING  # noqa: E402
from src.data_ingestion.api_football_client import (  # noqa: E402
    ApiFootballClient,
    normalize_fixtures_to_matches,
    normalize_standings,
    save_api_football_raw,
)
from src.paths import API_FOOTBALL_EXTERNAL_DIR, LIVE_DATA_DIR, ensure_directories  # noqa: E402

MEXICO_TZ = ZoneInfo("America/Mexico_City")


def load_script_env() -> None:
    """Load project env files only when this script is executed."""
    load_dotenv(PROJECT_ROOT / ".env", override=False)
    load_dotenv(PROJECT_ROOT / "backend" / ".env", override=False)


def main() -> None:
    load_script_env()
    parser = argparse.ArgumentParser(description="Update live World Cup data from API-Football with request budgeting.")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--date", default=None)
    parser.add_argument("--league", type=int, default=int(os.getenv("API_FOOTBALL_WORLD_CUP_LEAGUE_ID", "1")))
    parser.add_argument("--season", type=int, default=int(os.getenv("API_FOOTBALL_WORLD_CUP_SEASON", "2026")))
    parser.add_argument("--since-hours", type=int, default=24)
    parser.add_argument("--max-requests", type=int, default=5)
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()

    ensure_directories()
    client = ApiFootballClient(max_requests=args.max_requests, dry_run=args.dry_run)
    match_date = args.date or datetime.now(MEXICO_TZ).date().isoformat()
    params = {"date": match_date, "league": args.league, "season": args.season}
    standings_params = {"league": args.league, "season": args.season}
    print("API-Football live update")
    print(f"dry_run: {args.dry_run}")
    print(f"date: {match_date}")
    print(f"league: {args.league}")
    print(f"season: {args.season}")
    print(f"max_requests: {args.max_requests}")
    print("planned endpoints: /fixtures, /standings")

    fixtures_payload = client.fetch_fixtures(**params)
    try:
        standings_payload = client.fetch_standings(**standings_params)
    except Exception as error:
        print(f"standings_warning: {error}")
        standings_payload = {"response": []}
    if args.dry_run:
        print("No files written in dry-run.")
        print(f"planned_requests: {client.planned_requests}")
        return

    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    fixtures_raw_path = API_FOOTBALL_EXTERNAL_DIR / f"fixtures_{timestamp}.json"
    standings_raw_path = API_FOOTBALL_EXTERNAL_DIR / f"standings_{timestamp}.json"
    save_api_football_raw(fixtures_payload, fixtures_raw_path)
    save_api_football_raw(standings_payload, standings_raw_path)
    matches = normalize_fixtures_to_matches(fixtures_payload)
    standings = normalize_standings(standings_payload)
    LIVE_DATA_DIR.mkdir(parents=True, exist_ok=True)
    matches_path = LIVE_DATA_DIR / "live_matches.csv"
    standings_path = LIVE_DATA_DIR / "live_group_standings.csv"
    status_path = LIVE_DATA_DIR / "live_provider_status.csv"
    matches.to_csv(matches_path, index=False, encoding=DEFAULT_ENCODING)
    standings.to_csv(standings_path, index=False, encoding=DEFAULT_ENCODING)
    pd.DataFrame(
        [
            {
                "checked_at": datetime.now(timezone.utc).isoformat(),
                "date": match_date,
                "league": args.league,
                "season": args.season,
                "fixtures_results": fixtures_payload.get("results") if isinstance(fixtures_payload, dict) else None,
                "fixtures_errors": fixtures_payload.get("errors") if isinstance(fixtures_payload, dict) else None,
                "standings_results": standings_payload.get("results") if isinstance(standings_payload, dict) else None,
                "standings_errors": standings_payload.get("errors") if isinstance(standings_payload, dict) else None,
            }
        ]
    ).to_csv(status_path, index=False, encoding=DEFAULT_ENCODING)
    empty_goals_path = LIVE_DATA_DIR / "live_goals.csv"
    if not empty_goals_path.exists():
        pd.DataFrame(columns=["fixture_id", "team_name", "player_name", "event_type", "minute", "source"]).to_csv(
            empty_goals_path,
            index=False,
            encoding=DEFAULT_ENCODING,
        )
    print(f"written: {fixtures_raw_path}")
    print(f"written: {standings_raw_path}")
    print(f"written: {matches_path}")
    print(f"written: {standings_path}")
    print(f"written: {status_path}")


if __name__ == "__main__":
    main()
