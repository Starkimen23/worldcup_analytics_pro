"""Ingest men's international results for the v4 as-of pipeline.

Default source is a local World Cup-only seed because it is already present in
the repo and safe. A complete international source can be supplied later without
changing production v3.1.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

import pandas as pd
import requests

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from common import (  # noqa: E402
    DEFAULT_ENCODING,
    PROCESSED_V4_DIR,
    PROJECT_ROOT,
    classify_match_importance,
    ensure_v4_dirs,
    normalize_team,
    rel,
    write_csv,
    write_metadata,
)

OUTPUT_PATH = PROCESSED_V4_DIR / "international_matches_clean.csv"
MARTJ42_RESULTS_URL = "https://raw.githubusercontent.com/martj42/international_results/master/results.csv"
FACT_MATCHES_PATH = PROJECT_ROOT / "data" / "processed" / "canonical" / "fact_matches.csv"
LIVE_WORLDCUP_OPEN_RESULTS_PATH = PROJECT_ROOT / "data" / "processed" / "live" / "live_worldcup_open_results.csv"


def main() -> None:
    parser = argparse.ArgumentParser(description="Ingest v4 international results safely.")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--source", default="local_worldcup_seed", choices=["local_worldcup_seed", "local_file", "martj42_github"])
    parser.add_argument("--source-path", help="Local CSV path when --source=local_file.")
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
                "would_download": args.source == "martj42_github",
                "source_path": args.source_path,
            }
        )
        return

    if args.source == "local_worldcup_seed":
        df = build_from_local_worldcup_seed()
        source_url = rel(FACT_MATCHES_PATH)
        notes = "World Cup-only local seed. Not complete international football; suitable for pipeline scaffolding only."
    elif args.source == "local_file":
        if not args.source_path:
            raise SystemExit("--source-path is required for --source=local_file")
        df = normalize_results(pd.read_csv(args.source_path, encoding=DEFAULT_ENCODING, low_memory=False), source="local_file")
        source_url = args.source_path
        notes = "Local external international results file supplied by operator."
    else:
        response = requests.get(MARTJ42_RESULTS_URL, timeout=30)
        response.raise_for_status()
        raw_path = PROJECT_ROOT / "data" / "raw" / "v4" / "martj42_results.csv"
        raw_path.parent.mkdir(parents=True, exist_ok=True)
        raw_path.write_text(response.text, encoding=DEFAULT_ENCODING)
        df = normalize_results(pd.read_csv(raw_path, encoding=DEFAULT_ENCODING, low_memory=False), source="martj42_github")
        source_url = MARTJ42_RESULTS_URL
        notes = "Complete martj42 international_results source; verify latest license/source before production."

    df = append_live_worldcup_results(df)
    validate_clean_matches(df)
    write_csv(df, OUTPUT_PATH)
    write_metadata(
        dataset="international_matches_clean",
        output_path=OUTPUT_PATH,
        source=args.source,
        source_url=source_url,
        dry_run=False,
        rows=len(df),
        notes=notes,
        extra={"force": args.force},
    )


def build_from_local_worldcup_seed() -> pd.DataFrame:
    if not FACT_MATCHES_PATH.exists():
        raise FileNotFoundError(f"Missing local seed: {FACT_MATCHES_PATH}")
    fact = pd.read_csv(FACT_MATCHES_PATH, encoding=DEFAULT_ENCODING, low_memory=False)
    df = pd.DataFrame(
        {
            "match_date": fact["match_date"],
            "home_team": fact["home_team_name"],
            "away_team": fact["away_team_name"],
            "home_score": fact["home_team_score"],
            "away_score": fact["away_team_score"],
            "tournament": fact["tournament_name"],
            "neutral": pd.NA,
            "country": fact.get("country_name", pd.Series([pd.NA] * len(fact))),
            "city": fact.get("city_name", pd.Series([pd.NA] * len(fact))),
            "source": "local_worldcup_canonical_seed",
        }
    )
    return normalize_results(df, source="local_worldcup_seed")


def normalize_results(raw: pd.DataFrame, source: str) -> pd.DataFrame:
    rename_map = {
        "date": "match_date",
        "home_team": "home_team",
        "away_team": "away_team",
        "home_score": "home_score",
        "away_score": "away_score",
        "tournament": "tournament",
        "neutral": "neutral",
        "country": "country",
        "city": "city",
    }
    df = raw.rename(columns={key: value for key, value in rename_map.items() if key in raw.columns}).copy()
    required = ["match_date", "home_team", "away_team", "home_score", "away_score", "tournament", "neutral", "country", "city"]
    for column in required:
        if column not in df.columns:
            df[column] = pd.NA
    df["match_date"] = pd.to_datetime(df["match_date"], errors="coerce").dt.date.astype(str)
    df["home_score"] = pd.to_numeric(df["home_score"], errors="coerce").astype("Int64")
    df["away_score"] = pd.to_numeric(df["away_score"], errors="coerce").astype("Int64")
    df = df.dropna(subset=["match_date", "home_team", "away_team", "home_score", "away_score"]).copy()
    df["source"] = source
    df["match_importance"] = df["tournament"].map(classify_match_importance)
    df["is_friendly"] = df["match_importance"].eq("friendly")
    df["is_qualifier"] = df["match_importance"].eq("qualifier")
    df["is_major_tournament"] = df["match_importance"].eq("major_tournament")
    df["team_name_normalized_home"] = df["home_team"].map(normalize_team)
    df["team_name_normalized_away"] = df["away_team"].map(normalize_team)
    df["match_key"] = (
        df["match_date"].astype(str)
        + "|"
        + df["team_name_normalized_home"].astype(str)
        + "|"
        + df["team_name_normalized_away"].astype(str)
        + "|"
        + df["home_score"].astype(str)
        + "|"
        + df["away_score"].astype(str)
    )
    df = df.drop_duplicates("match_key").sort_values(["match_date", "home_team", "away_team"]).reset_index(drop=True)
    return df[
        [
            "match_date",
            "home_team",
            "away_team",
            "home_score",
            "away_score",
            "tournament",
            "neutral",
            "country",
            "city",
            "source",
            "match_importance",
            "is_friendly",
            "is_qualifier",
            "is_major_tournament",
            "team_name_normalized_home",
            "team_name_normalized_away",
            "match_key",
        ]
    ]


def append_live_worldcup_results(df: pd.DataFrame) -> pd.DataFrame:
    """Append current WC2026 open-data scores when available."""
    if not LIVE_WORLDCUP_OPEN_RESULTS_PATH.exists() or LIVE_WORLDCUP_OPEN_RESULTS_PATH.stat().st_size == 0:
        return df
    live = pd.read_csv(LIVE_WORLDCUP_OPEN_RESULTS_PATH, encoding=DEFAULT_ENCODING, low_memory=False)
    if live.empty:
        return df
    required = {"match_date", "home_team", "away_team", "home_score", "away_score"}
    if not required.issubset(live.columns):
        return df
    live_raw = pd.DataFrame(
        {
            "match_date": live["match_date"],
            "home_team": live["home_team"],
            "away_team": live["away_team"],
            "home_score": live["home_score"],
            "away_score": live["away_score"],
            "tournament": live.get("tournament", pd.Series(["FIFA World Cup"] * len(live))),
            "neutral": True,
            "country": pd.NA,
            "city": pd.NA,
        }
    )
    live_clean = normalize_results(live_raw, source="wikipedia_wc2026_open_results")
    combined = pd.concat([df, live_clean], ignore_index=True)
    return combined.drop_duplicates("match_key", keep="last").sort_values(["match_date", "home_team", "away_team"]).reset_index(drop=True)


def validate_clean_matches(df: pd.DataFrame) -> None:
    missing = [column for column in ("match_date", "home_team", "away_team", "home_score", "away_score") if column not in df.columns]
    if missing:
        raise ValueError(f"Missing columns: {missing}")
    if df["match_key"].duplicated().any():
        raise ValueError("Duplicate match_key values detected.")
    if pd.to_datetime(df["match_date"], errors="coerce").isna().any():
        raise ValueError("Invalid match_date values detected.")
    if (pd.to_numeric(df["home_score"], errors="coerce") < 0).any() or (pd.to_numeric(df["away_score"], errors="coerce") < 0).any():
        raise ValueError("Negative scores detected.")


if __name__ == "__main__":
    main()
