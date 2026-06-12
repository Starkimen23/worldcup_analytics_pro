"""Safe API-Football pre-match/live ingestion scaffold for v4."""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path
from typing import Any

import pandas as pd
from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[2]
SCRIPT_DIR = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from common import DEFAULT_ENCODING, PROCESSED_V4_DIR, ensure_v4_dirs, now_utc, rel, write_csv, write_metadata  # noqa: E402
from src.data_ingestion.api_football_client import ApiFootballClient  # noqa: E402

STATUS_PATH = PROCESSED_V4_DIR / "api_football_pre_match_status.csv"
INJURIES_PATH = PROCESSED_V4_DIR / "injuries_suspensions_latest.csv"
LINEUPS_PATH = PROCESSED_V4_DIR / "lineups_latest.csv"
FIXTURES_PATH = PROCESSED_V4_DIR / "fixtures_latest.csv"
ODDS_PATH = PROCESSED_V4_DIR / "odds_latest.csv"


def load_script_env() -> None:
    """Load project env files only when this script is executed."""
    load_dotenv(PROJECT_ROOT / ".env", override=False)
    load_dotenv(PROJECT_ROOT / "backend" / ".env", override=False)


def main() -> None:
    load_script_env()
    parser = argparse.ArgumentParser(description="Ingest API-Football v4 pre-match/live data safely.")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--source", default="api_football", choices=["api_football"])
    parser.add_argument("--league", type=int)
    parser.add_argument("--season", type=int, default=2026)
    parser.add_argument("--date")
    parser.add_argument("--fixture", type=int)
    parser.add_argument("--max-requests", type=int, default=4)
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()

    ensure_v4_dirs()
    api_key_configured = bool(os.getenv("API_FOOTBALL_KEY"))
    planned = [
        "/fixtures",
        "/fixtures/lineups",
        "/injuries",
        "/odds",
    ]
    if args.dry_run:
        print(
            {
                "dry_run": True,
                "source": args.source,
                "api_key_configured": api_key_configured,
                "planned_endpoints": planned,
                "max_requests": args.max_requests,
                "no_keys_printed": True,
            }
        )
        return

    if not api_key_configured:
        status = status_frame(
            api_key_configured=False,
            planned=planned,
            message="API_FOOTBALL_KEY not configured in process environment. No external requests executed.",
        )
        write_csv(status, STATUS_PATH)
        write_empty_outputs()
        write_metadata(
            dataset="api_football_pre_match_status",
            output_path=STATUS_PATH,
            source=args.source,
            source_url="https://www.api-football.com/documentation",
            dry_run=False,
            rows=len(status),
            notes="Missing API key; this is a safe diagnostic, not a failure.",
        )
        return

    client = ApiFootballClient(dry_run=False, max_requests=args.max_requests)
    params = {key: value for key, value in {"league": args.league, "season": args.season, "date": args.date}.items() if value is not None}
    fixture_params = {"fixture": args.fixture} if args.fixture else params
    payloads: dict[str, Any] = {}
    errors: list[str] = []
    for label, endpoint, endpoint_params in (
        ("fixtures", "/fixtures", params),
        ("lineups", "/fixtures/lineups", fixture_params),
        ("injuries", "/injuries", fixture_params),
        ("odds", "/odds", params),
    ):
        try:
            payloads[label] = client.request(endpoint, endpoint_params)
        except Exception as exc:  # pragma: no cover - depends on provider
            errors.append(f"{label}: {exc}")

    write_csv(status_frame(True, planned, "; ".join(errors) or "Requests completed within configured budget."), STATUS_PATH)
    # Full normalization can be expanded once provider payload coverage is known.
    write_empty_outputs()
    write_metadata(
        dataset="api_football_pre_match_status",
        output_path=STATUS_PATH,
        source=args.source,
        source_url="https://www.api-football.com/documentation",
        dry_run=False,
        rows=1,
        notes="Provider requests were attempted; payload normalization remains endpoint-specific.",
        extra={"errors": errors, "request_count": client.request_count, "planned_requests": client.planned_requests},
    )


def status_frame(api_key_configured: bool, planned: list[str], message: str) -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "checked_at": now_utc(),
                "source": "API-Football / API-Sports",
                "api_key_configured": api_key_configured,
                "planned_endpoints": ";".join(planned),
                "safe_update_frequency": "3-4 times per day during tournament; shorter only for live fixtures if plan allows",
                "message": message,
            }
        ]
    )


def write_empty_outputs() -> None:
    schemas = {
        INJURIES_PATH: ["fixture_id", "fixture_date", "team_name", "player_name", "availability_type", "reason", "source", "updated_at", "reliability"],
        LINEUPS_PATH: ["fixture_id", "team_name", "player_name", "lineup_type", "availability_time", "is_pre_match", "source", "updated_at"],
        FIXTURES_PATH: ["fixture_id", "match_date", "home_team", "away_team", "venue", "status", "source", "updated_at"],
        ODDS_PATH: ["fixture_id", "bookmaker", "market", "home_odds", "draw_odds", "away_odds", "is_closing", "source", "updated_at"],
    }
    for path, columns in schemas.items():
        if not path.exists():
            write_csv(pd.DataFrame(columns=columns), path)


if __name__ == "__main__":
    main()
