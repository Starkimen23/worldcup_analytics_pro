"""Build v4 rest/travel/context schema for WC2026 fixtures."""

from __future__ import annotations

import argparse
import itertools
import sys
from pathlib import Path

import pandas as pd

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from common import DEFAULT_ENCODING, PROCESSED_V4_DIR, PROJECT_ROOT, ensure_v4_dirs, rel, write_csv, write_metadata  # noqa: E402

OUTPUT_PATH = PROCESSED_V4_DIR / "wc2026_context_features.csv"
GROUPS_PATH = PROJECT_ROOT / "data" / "external" / "fifa" / "world_cup_2026_groups_official.csv"


def main() -> None:
    parser = argparse.ArgumentParser(description="Build WC2026 rest/travel context scaffold.")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--source", default="local_official_groups", choices=["local_official_groups"])
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()

    ensure_v4_dirs()
    if OUTPUT_PATH.exists() and not args.force and not args.dry_run:
        print(f"exists: {rel(OUTPUT_PATH)} (use --force to overwrite)")
        return
    groups = pd.read_csv(GROUPS_PATH, encoding=DEFAULT_ENCODING)
    rows = []
    for group_name, group_df in groups.groupby("group_name"):
        teams = group_df.sort_values("draw_position")["team_name"].tolist()
        for team_a, team_b in itertools.combinations(teams, 2):
            rows.append(
                {
                    "match_id": pd.NA,
                    "match_date": pd.NA,
                    "group_name": group_name,
                    "team_a": team_a,
                    "team_b": team_b,
                    "venue": pd.NA,
                    "country_host": pd.NA,
                    "city": pd.NA,
                    "altitude": pd.NA,
                    "estimated_temperature_if_available": pd.NA,
                    "humidity_if_available": pd.NA,
                    "team_a_travel_distance_proxy": pd.NA,
                    "team_b_travel_distance_proxy": pd.NA,
                    "rest_days_team_a": pd.NA,
                    "rest_days_team_b": pd.NA,
                    "host_advantage": pd.NA,
                    "regional_advantage": pd.NA,
                    "time_zone_shift_proxy": pd.NA,
                    "context_status": "pending_official_match_schedule_venue_geocode",
                }
            )
    df = pd.DataFrame(rows)
    write_csv(df, OUTPUT_PATH, dry_run=args.dry_run)
    write_metadata(
        "wc2026_context_features",
        OUTPUT_PATH,
        args.source,
        rel(GROUPS_PATH),
        args.dry_run,
        len(df),
        "Group pair scaffold. Real rest/travel features require official match dates, venues, team bases, and verified geocoding.",
    )


if __name__ == "__main__":
    main()
