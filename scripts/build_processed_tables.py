"""Build lightly cleaned processed CSV tables from available raw CSV files."""

from __future__ import annotations

import sys
from pathlib import Path

from pandas.api.types import is_object_dtype, is_string_dtype

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.cleaning import clean_text  # noqa: E402
from src.config import DEFAULT_ENCODING  # noqa: E402
from src.data_loader import load_all_available_csvs  # noqa: E402
from src.paths import PROCESSED_DATA_DIR, ensure_directories  # noqa: E402


def main() -> int:
    ensure_directories()
    datasets = load_all_available_csvs()

    if not datasets:
        print("No raw CSV files found in data/raw. Nothing to process.")
        return 0

    processed_count = 0
    for filename, dataframe in datasets.items():
        cleaned_dataframe = dataframe.copy()

        for column in cleaned_dataframe.columns:
            if is_object_dtype(cleaned_dataframe[column]) or is_string_dtype(
                cleaned_dataframe[column]
            ):
                cleaned_dataframe[column] = cleaned_dataframe[column].map(clean_text)

        output_path = PROCESSED_DATA_DIR / filename
        cleaned_dataframe.to_csv(output_path, index=False, encoding=DEFAULT_ENCODING)
        processed_count += 1
        print(f"Processed {filename}")

    print(f"Processed tables written: {processed_count}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
