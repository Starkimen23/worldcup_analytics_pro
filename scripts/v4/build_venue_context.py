"""Build the v4 WC2026 venue context scaffold."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from common import PROCESSED_V4_DIR, ensure_v4_dirs, rel, write_csv, write_metadata  # noqa: E402

OUTPUT_PATH = PROCESSED_V4_DIR / "wc2026_venue_context.csv"


VENUES = [
    ("Vancouver", "Canada", "BC Place"),
    ("Toronto", "Canada", "BMO Field"),
    ("Mexico City", "Mexico", "Estadio Azteca / Mexico City Stadium"),
    ("Guadalajara", "Mexico", "Estadio Akron / Estadio Guadalajara"),
    ("Monterrey", "Mexico", "Estadio BBVA / Monterrey Stadium"),
    ("Atlanta", "United States", "Mercedes-Benz Stadium"),
    ("Boston", "United States", "Gillette Stadium / Boston Stadium"),
    ("Dallas", "United States", "AT&T Stadium / Dallas Stadium"),
    ("Houston", "United States", "NRG Stadium / Houston Stadium"),
    ("Kansas City", "United States", "Arrowhead Stadium / Kansas City Stadium"),
    ("Los Angeles", "United States", "SoFi Stadium / Los Angeles Stadium"),
    ("Miami", "United States", "Hard Rock Stadium / Miami Stadium"),
    ("New York New Jersey", "United States", "MetLife Stadium / New York New Jersey Stadium"),
    ("Philadelphia", "United States", "Lincoln Financial Field / Philadelphia Stadium"),
    ("San Francisco Bay Area", "United States", "Levi's Stadium / San Francisco Bay Area Stadium"),
    ("Seattle", "United States", "Lumen Field / Seattle Stadium"),
]


def main() -> None:
    parser = argparse.ArgumentParser(description="Build WC2026 venue context scaffold.")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--source", default="fifa_official_host_cities", choices=["fifa_official_host_cities"])
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()

    ensure_v4_dirs()
    if OUTPUT_PATH.exists() and not args.force and not args.dry_run:
        print(f"exists: {rel(OUTPUT_PATH)} (use --force to overwrite)")
        return
    df = pd.DataFrame(
        [
            {
                "city": city,
                "country_host": country,
                "venue": venue,
                "latitude": pd.NA,
                "longitude": pd.NA,
                "altitude_m": pd.NA,
                "time_zone": pd.NA,
                "climate_source": pd.NA,
                "estimated_temperature_if_available": pd.NA,
                "humidity_if_available": pd.NA,
                "host_advantage_available": country in {"Canada", "Mexico", "United States"},
                "source": "FIFA official host cities page; geocode/altitude/weather pending verified provider",
                "source_url": "https://www.fifa.com/en/tournaments/mens/worldcup/canadamexicousa2026",
                "data_status": "venue_seed_pending_geocode_altitude_weather",
            }
            for city, country, venue in VENUES
        ]
    )
    write_csv(df, OUTPUT_PATH, dry_run=args.dry_run)
    write_metadata(
        "wc2026_venue_context",
        OUTPUT_PATH,
        args.source,
        "https://www.fifa.com/en/tournaments/mens/worldcup/canadamexicousa2026",
        args.dry_run,
        len(df),
        "Venue/city scaffold only. No unverified altitude/weather values are fabricated.",
    )


if __name__ == "__main__":
    main()
