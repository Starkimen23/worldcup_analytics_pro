"""Update standardized FIFA men's ranking data from manual CSV or best-effort fetch."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.config import DEFAULT_ENCODING, FIFA_MENS_RANKING_URL  # noqa: E402
from src.fifa_ranking import (  # noqa: E402
    FIFA_COLUMNS,
    fetch_fifa_ranking_best_effort,
    load_fifa_ranking_csv,
    standardize_fifa_ranking_df,
    validate_fifa_ranking_df,
)
from src.paths import FIFA_EXTERNAL_DIR, ensure_directories  # noqa: E402


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Update standardized FIFA men's ranking data.")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--force", action="store_true", help="Accepted for daily orchestration compatibility.")
    parser.add_argument(
        "--prefer-fetch",
        action="store_true",
        help="Try the official FIFA ranking page first, then fall back to manual CSV.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    ensure_directories()
    manual_path = FIFA_EXTERNAL_DIR / "fifa_mens_ranking_manual.csv"
    latest_path = FIFA_EXTERNAL_DIR / "fifa_mens_ranking_latest.csv"
    source_used = "none"
    warnings: list[str] = []

    if args.dry_run:
        print(
            {
                "dry_run": True,
                "manual_path": str(manual_path),
                "latest_path": str(latest_path),
                "manual_exists": manual_path.exists(),
                "prefer_fetch": args.prefer_fetch,
                "would_write": str(latest_path),
            }
        )
        return 0

    ranking_df = pd.DataFrame(columns=[*FIFA_COLUMNS, "fifa_team_key"])

    if args.prefer_fetch:
        try:
            ranking_df = fetch_fifa_ranking_best_effort()
            source_used = "best_effort_fetch"
        except RuntimeError as exc:
            warnings.append(str(exc))

    if ranking_df.empty and manual_path.exists():
        manual_df = load_fifa_ranking_csv(manual_path)
        manual_validation = validate_fifa_ranking_df(manual_df)
        if manual_validation["is_valid"] and not manual_df.empty:
            ranking_df = standardize_fifa_ranking_df(
                manual_df,
                source_url=FIFA_MENS_RANKING_URL,
            )
            source_used = "manual"
        else:
            ranking_df = pd.DataFrame(columns=[*FIFA_COLUMNS, "fifa_team_key"])
            warnings.extend(manual_validation["warnings"])
            warnings.extend(manual_validation["errors"])
    elif ranking_df.empty:
        ranking_df = pd.DataFrame(columns=[*FIFA_COLUMNS, "fifa_team_key"])
        warnings.append(f"Manual CSV not found: {manual_path}")

    if ranking_df.empty and not args.prefer_fetch:
        try:
            ranking_df = fetch_fifa_ranking_best_effort()
            source_used = "best_effort_fetch"
        except RuntimeError as exc:
            warnings.append(str(exc))
            ranking_df = pd.DataFrame(columns=[*FIFA_COLUMNS, "fifa_team_key"])

    validation = validate_fifa_ranking_df(ranking_df)
    ranking_df.to_csv(latest_path, index=False, encoding=DEFAULT_ENCODING)

    print(f"source used: {source_used}")
    print(f"rows: {len(ranking_df)}")
    print(f"validation is_valid: {validation['is_valid']}")
    print(f"output path: {latest_path}")
    for warning in [*warnings, *validation["warnings"]]:
        print(f"warning: {warning}")
    for error in validation["errors"]:
        print(f"error: {error}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
