"""Generate a lightweight JSON profile for raw World Cup CSV files."""

from __future__ import annotations

import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.config import DEFAULT_ENCODING  # noqa: E402
from src.paths import REPORTS_DIR, ensure_directories  # noqa: E402
from src.profiling import profile_all_raw_datasets  # noqa: E402


def _total_missing_values(profile: dict) -> int:
    return int(sum(profile["missing_values_by_column"].values()))


def main() -> int:
    ensure_directories()
    profiles = profile_all_raw_datasets()

    output_path = REPORTS_DIR / "raw_data_profile.json"
    output_path.write_text(
        json.dumps(profiles, indent=2, ensure_ascii=False),
        encoding=DEFAULT_ENCODING,
    )

    total_rows = sum(profile["row_count"] for profile in profiles.values())
    total_columns = sum(profile["column_count"] for profile in profiles.values())
    datasets_with_duplicates = [
        dataset_name
        for dataset_name, profile in profiles.items()
        if profile["duplicated_rows"] > 0
    ]
    datasets_by_missing = sorted(
        profiles.items(),
        key=lambda item: _total_missing_values(item[1]),
        reverse=True,
    )
    datasets_with_missing = [
        dataset_name
        for dataset_name, profile in datasets_by_missing
        if _total_missing_values(profile) > 0
    ][:5]

    print("Raw data profiling complete")
    print(f"Datasets processed: {len(profiles)}")
    print(f"Total rows: {total_rows}")
    print(f"Total columns: {total_columns}")
    print("Datasets with most nulls:")
    if datasets_with_missing:
        for dataset_name in datasets_with_missing:
            missing_count = _total_missing_values(profiles[dataset_name])
            print(f"  - {dataset_name}: {missing_count}")
    else:
        print("  None")

    print("Datasets with duplicated rows:")
    if datasets_with_duplicates:
        for dataset_name in datasets_with_duplicates:
            duplicated_rows = profiles[dataset_name]["duplicated_rows"]
            print(f"  - {dataset_name}: {duplicated_rows}")
    else:
        print("  None")

    print(f"Report generated: {output_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
