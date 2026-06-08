"""Manual refresh entrypoint for optional xG enrichment."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from scripts.ingest_recent_xg_and_market_values import main as ingest_main  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description="Refresh optional xG data through the documented adapter.")
    parser.add_argument("--provider", default="manual_csv", choices=["manual_csv", "scraperfc"])
    parser.add_argument("--months-back", type=int, default=12)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    sys.argv = [
        "ingest_recent_xg_and_market_values.py",
        "--provider",
        args.provider,
        "--months-back",
        str(args.months_back),
        *(["--dry-run"] if args.dry_run else []),
    ]
    ingest_main()


if __name__ == "__main__":
    main()
