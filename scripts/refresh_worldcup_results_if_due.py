"""Refresh WC2026 open results when the 12-hour window has elapsed."""

from __future__ import annotations

import argparse
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from scripts.update_worldcup_results_from_open_data import (
    REFRESH_INTERVAL_HOURS,
    STATUS_PATH,
    update_open_results,
)
from src.config import DEFAULT_ENCODING


def main() -> None:
    parser = argparse.ArgumentParser(description="Refresh WC2026 results from open data every 12 hours.")
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--interval-hours", type=int, default=REFRESH_INTERVAL_HOURS)
    args = parser.parse_args()

    last_checked = _last_checked_at()
    due_at = last_checked + timedelta(hours=args.interval_hours) if last_checked else None
    is_due = args.force or last_checked is None or datetime.now(timezone.utc) >= due_at

    if args.dry_run:
        print(
            {
                "dry_run": True,
                "is_due": is_due,
                "last_checked_at": last_checked.isoformat() if last_checked else None,
                "next_due_at": due_at.isoformat() if due_at else None,
                "interval_hours": args.interval_hours,
            }
        )
        return

    if not is_due:
        print(f"skip: last update {last_checked.isoformat()} next due {due_at.isoformat()}")
        return

    result = update_open_results()
    print(f"updated: {result['output_path']} rows={result['rows']}")
    print(f"status: {result['status_path']}")


def _last_checked_at() -> datetime | None:
    if not STATUS_PATH.exists() or STATUS_PATH.stat().st_size == 0:
        return None
    status = pd.read_csv(STATUS_PATH, encoding=DEFAULT_ENCODING)
    if status.empty or "checked_at" not in status.columns:
        return None
    parsed = pd.to_datetime(status.tail(1)["checked_at"].iloc[0], errors="coerce", utc=True)
    if pd.isna(parsed):
        return None
    return parsed.to_pydatetime()


if __name__ == "__main__":
    main()
