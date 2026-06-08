"""Load historical World Cup CSV files from the local raw-data folder."""

from pathlib import Path

import pandas as pd

from src.config import DEFAULT_ENCODING, EXPECTED_RAW_CSV_FILES
from src.paths import RAW_DATA_DIR


def list_available_raw_files() -> list[str]:
    """Return available CSV file names in data/raw."""
    if not RAW_DATA_DIR.exists():
        return []

    return sorted(path.name for path in RAW_DATA_DIR.glob("*.csv") if path.is_file())


def list_missing_raw_files() -> list[str]:
    """Return expected raw CSV file names that are not available yet."""
    available_files = set(list_available_raw_files())
    return [filename for filename in EXPECTED_RAW_CSV_FILES if filename not in available_files]


def load_csv(filename: str) -> pd.DataFrame:
    """Load one CSV from data/raw by file name."""
    file_path = RAW_DATA_DIR / filename

    if not file_path.exists():
        raise FileNotFoundError(
            f"Raw CSV file not found: {filename}. "
            f"Expected it under data/raw/{Path(filename).name}."
        )

    return pd.read_csv(file_path, encoding=DEFAULT_ENCODING)


def load_all_available_csvs() -> dict[str, pd.DataFrame]:
    """Load all currently available raw CSV files."""
    return {
        filename: load_csv(filename)
        for filename in list_available_raw_files()
    }
