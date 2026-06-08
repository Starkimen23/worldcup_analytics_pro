"""Football-Data.co.uk odds benchmark scaffold for v4.

This source is treated as a club-football market benchmark, not as direct
national-team model training data.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd
import requests

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from common import DEFAULT_ENCODING, PROCESSED_V4_DIR, ensure_v4_dirs, rel, write_csv, write_metadata  # noqa: E402

OUTPUT_PATH = PROCESSED_V4_DIR / "football_data_odds_benchmark.csv"


def main() -> None:
    parser = argparse.ArgumentParser(description="Ingest Football-Data.co.uk benchmark odds safely.")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--source", default="not_configured", choices=["not_configured", "local_file", "url"])
    parser.add_argument("--source-path")
    parser.add_argument("--url")
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()

    ensure_v4_dirs()
    if args.dry_run:
        print(
            {
                "dry_run": True,
                "source": args.source,
                "output": rel(OUTPUT_PATH),
                "note": "Football-Data.co.uk is useful as a market benchmark for club leagues, not direct WC2026 national-team training.",
            }
        )
        return
    if OUTPUT_PATH.exists() and not args.force:
        print(f"exists: {rel(OUTPUT_PATH)} (use --force to overwrite)")
        return
    if args.source == "not_configured":
        df = pd.DataFrame(columns=["match_date", "home_team", "away_team", "home_odds", "draw_odds", "away_odds", "league", "source"])
        notes = "No Football-Data file configured; placeholder benchmark schema only."
        source_url = "https://www.football-data.co.uk/data"
    elif args.source == "local_file":
        if not args.source_path:
            raise SystemExit("--source-path required for local_file")
        df = normalize_football_data(pd.read_csv(args.source_path, encoding=DEFAULT_ENCODING, low_memory=False), "local_file")
        notes = "Local Football-Data CSV normalized as benchmark odds."
        source_url = args.source_path
    else:
        if not args.url:
            raise SystemExit("--url required for source=url")
        response = requests.get(args.url, timeout=30)
        response.raise_for_status()
        raw_path = OUTPUT_PATH.with_suffix(".raw.csv")
        raw_path.write_text(response.text, encoding=DEFAULT_ENCODING)
        df = normalize_football_data(pd.read_csv(raw_path, encoding=DEFAULT_ENCODING, low_memory=False), args.url)
        notes = "Downloaded Football-Data CSV normalized as benchmark odds."
        source_url = args.url
    write_csv(df, OUTPUT_PATH)
    write_metadata("football_data_odds_benchmark", OUTPUT_PATH, args.source, source_url, False, len(df), notes)


def normalize_football_data(raw: pd.DataFrame, source: str) -> pd.DataFrame:
    df = raw.copy()
    columns = {column.casefold(): column for column in df.columns}
    out = pd.DataFrame(
        {
            "match_date": df.get(columns.get("date", ""), pd.Series(dtype=str)),
            "home_team": df.get(columns.get("hometeam", ""), pd.Series(dtype=str)),
            "away_team": df.get(columns.get("awayteam", ""), pd.Series(dtype=str)),
            "home_odds": df.get(columns.get("b365h", ""), df.get(columns.get("avgh", ""), pd.Series(dtype=float))),
            "draw_odds": df.get(columns.get("b365d", ""), df.get(columns.get("avgd", ""), pd.Series(dtype=float))),
            "away_odds": df.get(columns.get("b365a", ""), df.get(columns.get("avga", ""), pd.Series(dtype=float))),
            "league": df.get(columns.get("div", ""), pd.Series(dtype=str)),
            "source": source,
        }
    )
    out["match_date"] = pd.to_datetime(out["match_date"], errors="coerce").dt.date.astype(str)
    return out.dropna(subset=["home_team", "away_team"]).reset_index(drop=True)


if __name__ == "__main__":
    main()
