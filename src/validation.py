"""Validation helpers for expected raw datasets."""

from typing import Any

from src.config import EXPECTED_RAW_CSV_FILES
from src.data_loader import list_available_raw_files, list_missing_raw_files


def validate_raw_data_presence() -> dict[str, Any]:
    """Report raw-data availability without failing on missing files."""
    available_files = list_available_raw_files()
    missing_files = list_missing_raw_files()
    expected_available = [
        filename for filename in EXPECTED_RAW_CSV_FILES if filename in set(available_files)
    ]

    return {
        "available_files": expected_available,
        "missing_files": missing_files,
        "total_expected": len(EXPECTED_RAW_CSV_FILES),
        "total_available": len(expected_available),
        "is_complete": len(missing_files) == 0,
    }


def print_raw_data_status() -> None:
    """Print a concise raw-data availability report."""
    status = validate_raw_data_presence()

    print("Raw data status")
    print(f"Expected files: {status['total_expected']}")
    print(f"Available files: {status['total_available']}")
    print(f"Missing files: {len(status['missing_files'])}")
    print(f"Complete: {status['is_complete']}")

    if status["available_files"]:
        print("\nAvailable expected files:")
        for filename in status["available_files"]:
            print(f"  - {filename}")

    if status["missing_files"]:
        print("\nMissing expected files:")
        for filename in status["missing_files"]:
            print(f"  - {filename}")
