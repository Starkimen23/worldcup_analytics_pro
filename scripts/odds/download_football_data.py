"""Download historical football-data.co.uk domestic-league CSV odds files.

This script only downloads public historical CSVs. It does not connect to
bookmaker APIs and does not place or automate bets.

Important: football-data.co.uk league CSVs are domestic-club oriented. They are
useful for structural testing of the P2A odds engine, but they are not the
primary source for World Cup or national-team edge analysis.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import requests

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


BASE_URL = "https://www.football-data.co.uk/mmz4281/{season_code}/{league}.csv"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Download football-data.co.uk CSVs.")
    parser.add_argument("--leagues", required=True, help="Comma-separated league codes, e.g. E0,SP1,I1.")
    parser.add_argument("--seasons", required=True, help="Comma-separated start years or season codes, e.g. 2018,2019 or 1819.")
    parser.add_argument("--output", default="data/raw/odds/football_data")
    parser.add_argument("--force", default="false", help="true/false; overwrite existing files.")
    parser.add_argument("--timeout-seconds", type=int, default=30)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    output_dir = (PROJECT_ROOT / args.output).resolve() if not Path(args.output).is_absolute() else Path(args.output)
    output_dir.mkdir(parents=True, exist_ok=True)
    force = str(args.force).strip().casefold() in {"1", "true", "yes", "y"}
    leagues = [item.strip().upper() for item in args.leagues.split(",") if item.strip()]
    seasons = [item.strip() for item in args.seasons.split(",") if item.strip()]
    manifest: list[dict[str, object]] = []

    for league in leagues:
        for season in seasons:
            season_code = football_data_season_code(season)
            start_year = season_start_year(season)
            url = BASE_URL.format(season_code=season_code, league=league)
            target = output_dir / f"{league}_{start_year}.csv"
            if target.exists() and not force:
                manifest.append(
                    {
                        "league": league,
                        "season": start_year,
                        "season_code": season_code,
                        "url": url,
                        "path": str(target),
                        "status": "exists_skipped",
                    }
                )
                continue
            try:
                response = requests.get(url, timeout=args.timeout_seconds)
                response.raise_for_status()
            except requests.RequestException as error:
                manifest.append(
                    {
                        "league": league,
                        "season": start_year,
                        "season_code": season_code,
                        "url": url,
                        "path": str(target),
                        "status": "download_failed",
                        "error": str(error),
                    }
                )
                continue
            target.write_bytes(response.content)
            manifest.append(
                {
                    "league": league,
                    "season": start_year,
                    "season_code": season_code,
                    "url": url,
                    "path": str(target),
                    "status": "downloaded",
                    "bytes": len(response.content),
                }
            )

    manifest_path = output_dir / "download_manifest.json"
    manifest_path.write_text(
        json.dumps(
            {
                "generated_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
                "base_url": BASE_URL,
                "items": manifest,
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    print(f"written: {manifest_path}")
    downloaded = sum(1 for item in manifest if item["status"] == "downloaded")
    failed = sum(1 for item in manifest if item["status"] == "download_failed")
    print(f"downloaded={downloaded} failed={failed} total={len(manifest)}")
    return 0 if failed == 0 else 1


def football_data_season_code(value: str) -> str:
    """Convert 2018 or 2018-2019 to football-data season code 1819."""
    text = value.strip()
    if len(text) == 4 and text.isdigit() and int(text) < 3000:
        start = int(text)
        return f"{start % 100:02d}{(start + 1) % 100:02d}"
    compact = text.replace("-", "").replace("/", "")
    if len(compact) == 8 and compact.isdigit():
        start = int(compact[:4])
        return f"{start % 100:02d}{(start + 1) % 100:02d}"
    if len(compact) == 4 and compact.isdigit():
        return compact
    raise ValueError(f"Unsupported football-data season format: {value}")


def season_start_year(value: str) -> str:
    """Return canonical season start year label."""
    text = value.strip()
    if len(text) == 4 and text.isdigit() and int(text) >= 1900:
        return text
    compact = text.replace("-", "").replace("/", "")
    if len(compact) == 8 and compact.isdigit():
        return compact[:4]
    if len(compact) == 4 and compact.isdigit():
        start = int(compact[:2])
        return str(2000 + start if start < 70 else 1900 + start)
    raise ValueError(f"Unsupported season format: {value}")


if __name__ == "__main__":
    raise SystemExit(main())
