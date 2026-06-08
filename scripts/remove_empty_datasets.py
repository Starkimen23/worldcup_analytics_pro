"""Remove generated CSV datasets that contain headers but no records."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.data_quality import find_empty_csv_datasets, remove_empty_csv_datasets  # noqa: E402
from src.paths import DATA_DIR  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description="Find or remove empty CSV datasets under data/.")
    parser.add_argument("--delete", action="store_true", help="Delete detected empty CSV datasets.")
    parser.add_argument("--root", type=Path, default=DATA_DIR, help="Dataset root to inspect.")
    args = parser.parse_args()

    root = args.root.resolve()
    if args.delete:
        rows = remove_empty_csv_datasets(root)
    else:
        rows = find_empty_csv_datasets(root)
    print(
        json.dumps(
            {
                "root": str(root),
                "delete": args.delete,
                "empty_dataset_count": len(rows),
                "datasets": [
                    {"path": str(row.path), "columns": row.columns, "reason": row.reason}
                    for row in rows
                ],
            },
            ensure_ascii=True,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
