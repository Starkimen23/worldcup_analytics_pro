"""Refresh real injuries/suspensions from API-Football when an API key exists."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.config import DEFAULT_ENCODING  # noqa: E402
from src.data_ingestion.api_football_client import ApiFootballClient, normalize_injuries_and_suspensions  # noqa: E402
from src.data_provenance import build_provenance_record, save_provenance  # noqa: E402
from src.paths import ENRICHMENT_DATA_DIR  # noqa: E402

OUTPUT_PATH = ENRICHMENT_DATA_DIR / "injuries_suspensions.csv"


def main() -> None:
    parser = argparse.ArgumentParser(description="Fetch injuries and suspensions from API-Football.")
    parser.add_argument("--league", type=int)
    parser.add_argument("--season", type=int)
    parser.add_argument("--team", type=int)
    parser.add_argument("--fixture", type=int)
    parser.add_argument("--date")
    parser.add_argument("--ids")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--max-requests", type=int, default=2)
    args = parser.parse_args()

    params = {
        key: value
        for key, value in {
            "league": args.league,
            "season": args.season,
            "team": args.team,
            "fixture": args.fixture,
            "date": args.date,
            "ids": args.ids,
        }.items()
        if value is not None
    }
    if not params:
        raise SystemExit("Provide at least one API-Football injuries parameter.")

    client = ApiFootballClient(dry_run=args.dry_run, max_requests=args.max_requests)
    payload = client.fetch_injuries(**params)
    if args.dry_run:
        print(json.dumps(payload, indent=2, ensure_ascii=True))
        return

    rows = normalize_injuries_and_suspensions(payload)
    _write_non_empty(rows, OUTPUT_PATH)
    provenance_path = save_provenance(
        [
            build_provenance_record(
                dataset="injuries_suspensions",
                source="API-Football",
                source_detail="https://www.api-football.com/documentation-v3#tag/Injuries",
                df=rows,
                value_column="player_id",
                limitations="Requires API_FOOTBALL_KEY and at least one query parameter; free plan is request-limited and coverage starts from April 2021.",
            )
        ]
    )
    print(
        json.dumps(
            {
                "rows": len(rows),
                "output": str(OUTPUT_PATH) if OUTPUT_PATH.exists() else None,
                "provenance": str(provenance_path),
                "params": params,
            },
            indent=2,
            ensure_ascii=True,
        )
    )


def _write_non_empty(df: pd.DataFrame, output_path: Path) -> None:
    if df.empty:
        if output_path.exists():
            output_path.unlink()
        return
    output_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(output_path, index=False, encoding=DEFAULT_ENCODING)


if __name__ == "__main__":
    main()
