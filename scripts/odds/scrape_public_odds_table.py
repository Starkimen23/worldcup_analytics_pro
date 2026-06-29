"""Scrape one public HTML odds table with conservative controls."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.odds.international.public_sources.generic_table_scraper import (  # noqa: E402
    scrape_public_odds_table,
)


DEFAULT_OUTPUT = PROJECT_ROOT / "data" / "raw" / "odds" / "international" / "custom_public_table"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Scrape a public odds table.")
    parser.add_argument("--url", required=True)
    parser.add_argument("--source-name", default="custom_public_table")
    parser.add_argument("--competition-scope", default="worldcup", choices=["worldcup", "international", "all"])
    parser.add_argument("--output", default=str(DEFAULT_OUTPUT))
    parser.add_argument("--delay-seconds", type=float, default=2.0)
    parser.add_argument("--dry-run", default="false")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    dry_run = str(args.dry_run).strip().casefold() in {"1", "true", "yes", "y"}
    output = _resolve(args.output)
    normalized, warnings, manifest = scrape_public_odds_table(
        args.url,
        source_name=args.source_name,
        output_dir=output,
        competition_scope=args.competition_scope,
        delay_seconds=args.delay_seconds,
        dry_run=dry_run,
    )
    output.mkdir(parents=True, exist_ok=True)
    normalized_path = output / f"{args.source_name}_normalized.csv"
    warnings_path = output / f"{args.source_name}_warnings.csv"
    manifest_path = output / f"{args.source_name}_manifest.json"
    normalized.to_csv(normalized_path, index=False, encoding="utf-8")
    warnings.to_csv(warnings_path, index=False, encoding="utf-8")
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"written: {normalized_path} rows={len(normalized)}")
    print(f"written: {warnings_path} rows={len(warnings)}")
    print(f"written: {manifest_path}")
    return 0


def _resolve(path: str | Path) -> Path:
    candidate = Path(path)
    return candidate if candidate.is_absolute() else PROJECT_ROOT / candidate


if __name__ == "__main__":
    raise SystemExit(main())
