"""Generate a global data dictionary from raw World Cup CSV files."""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.data_dictionary import save_data_dictionary  # noqa: E402
from src.paths import REPORTS_DIR  # noqa: E402


def main() -> int:
    output_path = save_data_dictionary(REPORTS_DIR / "data_dictionary.csv")
    data_dictionary = pd.read_csv(output_path)
    dataset_count = (
        int(data_dictionary["dataset"].nunique()) if not data_dictionary.empty else 0
    )
    column_count = int(len(data_dictionary))

    print("Data dictionary generated")
    print(f"Datasets documented: {dataset_count}")
    print(f"Columns documented: {column_count}")
    print(f"File generated: {output_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
