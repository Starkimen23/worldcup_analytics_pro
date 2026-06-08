"""Build and save canonical World Cup dimension and fact tables."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.canonical import build_all_canonical_tables, save_canonical_tables  # noqa: E402
from src.competition_scope import normalize_competition_scope  # noqa: E402
from src.config import DEFAULT_COMPETITION_SCOPE  # noqa: E402


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Build canonical World Cup dimension and fact tables."
    )
    parser.add_argument(
        "--scope",
        default=DEFAULT_COMPETITION_SCOPE,
        help="Competition scope: mens_world_cup, womens_world_cup, or all.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    scope = normalize_competition_scope(args.scope)
    tables = build_all_canonical_tables(scope=scope)
    output_paths = save_canonical_tables(tables)

    print("Canonical tables generated")
    print(f"Competition scope: {scope}")
    print(f"Tables generated: {len(tables)}")

    for table_name, table in tables.items():
        print(
            f"  - {table_name}: "
            f"{len(table)} rows, {len(table.columns)} columns, "
            f"{output_paths[table_name]}"
        )

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
