"""Ingest market value data from dcaribou/transfermarkt-datasets."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.data_ingestion.transfermarkt_open_data import ingest_transfermarkt_market_values  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description="Ingest CC0 Transfermarkt market value dataset.")
    parser.add_argument("--refresh", action="store_true")
    args = parser.parse_args()
    summary = ingest_transfermarkt_market_values(refresh=args.refresh)
    print(json.dumps(summary.__dict__, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
