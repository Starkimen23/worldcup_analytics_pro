"""Build FIFA ranking snapshots for the v4 as-of pipeline."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

import pandas as pd

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from common import (  # noqa: E402
    DEFAULT_ENCODING,
    PROCESSED_V4_DIR,
    PROJECT_ROOT,
    ensure_v4_dirs,
    normalize_team,
    rel,
    write_csv,
    write_metadata,
)

OUTPUT_PATH = PROCESSED_V4_DIR / "fifa_rankings_asof.csv"
LOCAL_CURRENT_PATH = PROJECT_ROOT / "data" / "external" / "fifa" / "fifa_mens_ranking_latest.csv"
DATO_FUTBOL_URL = "https://raw.githubusercontent.com/Dato-Futbol/fifa-ranking/master/ranking_fifa_historical.csv"


def main() -> None:
    parser = argparse.ArgumentParser(description="Prepare FIFA ranking as-of snapshots for v4.")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--source", default="local_current_snapshot", choices=["local_current_snapshot", "local_file", "dato_futbol_github"])
    parser.add_argument("--source-path", help="Local CSV with ranking_date/team/rank/points.")
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()

    ensure_v4_dirs()
    if OUTPUT_PATH.exists() and not args.force and not args.dry_run:
        print(f"exists: {rel(OUTPUT_PATH)} (use --force to overwrite)")
        return
    if args.dry_run:
        print(
            {
                "dry_run": True,
                "source": args.source,
                "output": rel(OUTPUT_PATH),
                "source_path": args.source_path,
                "would_download": args.source == "dato_futbol_github",
                "limitation": "local_current_snapshot is forecast-only for historical backtests.",
            }
        )
        return

    if args.source == "local_current_snapshot":
        raw = pd.read_csv(LOCAL_CURRENT_PATH, encoding=DEFAULT_ENCODING, low_memory=False)
        df = normalize_current_snapshot(raw)
        source_url = rel(LOCAL_CURRENT_PATH)
        notes = "Current FIFA snapshot only. Do not use as leakage-free feature for historical backtests."
    else:
        if args.source == "dato_futbol_github":
            import requests

            response = requests.get(DATO_FUTBOL_URL, timeout=30)
            response.raise_for_status()
            raw_path = PROJECT_ROOT / "data" / "raw" / "v4" / "ranking_fifa_historical_dato_futbol.csv"
            raw_path.parent.mkdir(parents=True, exist_ok=True)
            raw_path.write_text(response.text, encoding=DEFAULT_ENCODING)
            df = normalize_historical_file(pd.read_csv(raw_path, encoding=DEFAULT_ENCODING, low_memory=False))
            source_url = DATO_FUTBOL_URL
            notes = "Dato-Futbol historical FIFA ranking CSV; covers official scraped ranking snapshots through its latest maintained date."
        else:
            if not args.source_path:
                raise SystemExit("--source-path is required for --source=local_file")
            df = normalize_historical_file(pd.read_csv(args.source_path, encoding=DEFAULT_ENCODING, low_memory=False))
            source_url = args.source_path
            notes = "Operator-supplied historical FIFA ranking snapshots."

    write_csv(df, OUTPUT_PATH)
    write_metadata(
        dataset="fifa_rankings_asof",
        output_path=OUTPUT_PATH,
        source=args.source,
        source_url=source_url,
        dry_run=False,
        rows=len(df),
        notes=notes,
        extra={"complete_historical_asof": bool(args.source != "local_current_snapshot")},
    )


def normalize_current_snapshot(raw: pd.DataFrame) -> pd.DataFrame:
    fallback_date = pd.Timestamp.now(tz="UTC").date().isoformat()
    ranking_date = raw.get("fifa_last_updated", pd.Series([""] * len(raw))).fillna("").replace("", fallback_date)
    df = pd.DataFrame(
        {
            "ranking_date": ranking_date,
            "team": raw.get("fifa_team_name", raw.get("team", pd.Series(dtype=str))),
            "rank": raw.get("fifa_rank", raw.get("rank", pd.Series(dtype=int))),
            "points": raw.get("fifa_points", raw.get("points", pd.Series(dtype=float))),
            "confederation": raw.get("fifa_confederation", raw.get("confederation", pd.Series(dtype=str))),
            "source": "local_current_fifa_snapshot",
            "asof_completeness": "current_snapshot_only",
        }
    )
    df["team_normalized"] = df["team"].map(normalize_team)
    return df.dropna(subset=["team"])[["ranking_date", "team", "rank", "points", "confederation", "source", "team_normalized", "asof_completeness"]]


def normalize_historical_file(raw: pd.DataFrame) -> pd.DataFrame:
    df = raw.rename(
        columns={
            "date": "ranking_date",
            "rank_date": "ranking_date",
            "fifa_rank": "rank",
            "fifa_points": "points",
            "total_points": "points",
            "fifa_team_name": "team",
            "country_full": "team",
            "country_abrv": "country_code",
        }
    ).copy()
    for column in ("ranking_date", "team", "rank", "points", "confederation"):
        if column not in df.columns:
            df[column] = pd.NA
    df["ranking_date"] = pd.to_datetime(df["ranking_date"], errors="coerce").dt.date.astype(str)
    df["team_normalized"] = df["team"].map(normalize_team)
    df["source"] = "local_historical_fifa_file"
    df["asof_completeness"] = "historical_snapshots"
    return df.dropna(subset=["ranking_date", "team"])[["ranking_date", "team", "rank", "points", "confederation", "source", "team_normalized", "asof_completeness"]]


def get_fifa_asof(rankings: pd.DataFrame, team: str, match_date: str) -> dict[str, Any] | None:
    team_key = normalize_team(team)
    date = pd.to_datetime(match_date, errors="coerce")
    if pd.isna(date) or rankings.empty:
        return None
    frame = rankings.copy()
    frame["ranking_date_parsed"] = pd.to_datetime(frame["ranking_date"], errors="coerce")
    candidates = frame[(frame["team_normalized"] == team_key) & (frame["ranking_date_parsed"] <= date)]
    if candidates.empty:
        return None
    row = candidates.sort_values("ranking_date_parsed").iloc[-1]
    return row.to_dict()


def join_fifa_asof(matches: pd.DataFrame, rankings: pd.DataFrame) -> pd.DataFrame:
    output = matches.copy()
    home_rows = []
    away_rows = []
    for row in output.itertuples(index=False):
        home_rows.append(get_fifa_asof(rankings, getattr(row, "home_team"), getattr(row, "match_date")) or {})
        away_rows.append(get_fifa_asof(rankings, getattr(row, "away_team"), getattr(row, "match_date")) or {})
    output["fifa_home_rank_asof"] = [item.get("rank") for item in home_rows]
    output["fifa_away_rank_asof"] = [item.get("rank") for item in away_rows]
    output["fifa_home_points_asof"] = [item.get("points") for item in home_rows]
    output["fifa_away_points_asof"] = [item.get("points") for item in away_rows]
    return output


if __name__ == "__main__":
    main()
