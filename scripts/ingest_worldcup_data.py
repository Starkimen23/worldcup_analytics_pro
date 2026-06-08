"""Copy external World Cup CSV files into the project's local raw-data folder."""

from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.paths import RAW_DATA_DIR, ensure_directories  # noqa: E402
from src.validation import validate_raw_data_presence  # noqa: E402


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Ingest World Cup CSV files into data/raw."
    )
    parser.add_argument(
        "--source-dir",
        type=Path,
        required=True,
        help="External folder containing CSV files to copy.",
    )
    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="Replace files that already exist in data/raw.",
    )
    return parser.parse_args()


def copy_csv_files(source_dir: Path, overwrite: bool) -> tuple[list[str], list[str]]:
    copied_files: list[str] = []
    skipped_files: list[str] = []

    for source_file in sorted(source_dir.glob("*.csv")):
        destination_file = RAW_DATA_DIR / source_file.name

        if destination_file.exists() and not overwrite:
            skipped_files.append(source_file.name)
            continue

        shutil.copy2(source_file, destination_file)
        copied_files.append(source_file.name)

    return copied_files, skipped_files


def print_ingestion_summary(copied_files: list[str], skipped_files: list[str]) -> None:
    status = validate_raw_data_presence()

    print("Ingestion complete")
    print(f"Copied CSV files: {len(copied_files)}")
    print(f"Skipped existing CSV files: {len(skipped_files)}")

    if copied_files:
        print("\nCopied files:")
        for filename in copied_files:
            print(f"  - {filename}")

    if skipped_files:
        print("\nSkipped files:")
        for filename in skipped_files:
            print(f"  - {filename}")

    print("\nAvailable expected files:")
    if status["available_files"]:
        for filename in status["available_files"]:
            print(f"  - {filename}")
    else:
        print("  None")

    print("\nMissing expected files:")
    if status["missing_files"]:
        for filename in status["missing_files"]:
            print(f"  - {filename}")
    else:
        print("  None")


def main() -> int:
    args = parse_args()
    ensure_directories()

    source_dir = args.source_dir.expanduser().resolve()
    if not source_dir.exists() or not source_dir.is_dir():
        print(f"Source directory does not exist or is not a directory: {args.source_dir}")
        return 1

    copied_files, skipped_files = copy_csv_files(source_dir, args.overwrite)
    print_ingestion_summary(copied_files, skipped_files)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
