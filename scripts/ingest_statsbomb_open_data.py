"""Ingest real xG and event data from StatsBomb Open Data."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.data_ingestion.statsbomb_open_data import ingest_statsbomb_world_cup  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description="Ingest men's FIFA World Cup xG/events from StatsBomb Open Data.")
    parser.add_argument("--season", action="append", dest="seasons", help="Season name, e.g. 2022. Can be repeated.")
    parser.add_argument("--max-matches", type=int, default=None)
    parser.add_argument("--refresh", action="store_true")
    args = parser.parse_args()
    summary = ingest_statsbomb_world_cup(
        seasons=set(args.seasons) if args.seasons else None,
        max_matches=args.max_matches,
        refresh=args.refresh,
    )
    print(json.dumps(summary.__dict__, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
