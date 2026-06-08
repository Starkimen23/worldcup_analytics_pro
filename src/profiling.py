"""Lightweight profiling utilities for World Cup datasets."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd
from pandas.api.types import (
    is_datetime64_any_dtype,
    is_numeric_dtype,
    is_object_dtype,
    is_string_dtype,
)

from src.config import DEFAULT_ENCODING
from src.data_loader import load_all_available_csvs
from src.paths import PROCESSED_DATA_DIR


def _percentage(part: int, total: int) -> float:
    if total == 0:
        return 0.0

    return round((part / total) * 100, 2)


def _load_csvs_from_directory(directory: Path) -> dict[str, pd.DataFrame]:
    if not directory.exists():
        return {}

    datasets: dict[str, pd.DataFrame] = {}
    for file_path in sorted(directory.glob("*.csv")):
        if file_path.is_file():
            datasets[file_path.name] = pd.read_csv(
                file_path,
                encoding=DEFAULT_ENCODING,
            )

    return datasets


def _is_likely_id_column(column_name: str) -> bool:
    normalized = column_name.strip().casefold()
    return (
        normalized == "id"
        or normalized.endswith("_id")
        or normalized.endswith(" id")
    )


def _is_likely_date_column(column_name: str, series: pd.Series) -> bool:
    normalized = column_name.strip().casefold()
    return "date" in normalized or is_datetime64_any_dtype(series)


def _is_likely_categorical_column(series: pd.Series, row_count: int) -> bool:
    if row_count == 0:
        return False

    if not (is_object_dtype(series) or is_string_dtype(series)):
        return False

    unique_count = int(series.nunique(dropna=True))
    unique_ratio = unique_count / row_count
    return unique_count <= 50 or unique_ratio <= 0.5


def profile_dataframe(df: pd.DataFrame, dataset_name: str) -> dict[str, Any]:
    """Return a compact, serializable profile for a DataFrame."""
    row_count = int(len(df))
    column_count = int(len(df.columns))
    missing_values = df.isna().sum().astype(int).to_dict()
    duplicated_rows = int(df.duplicated().sum()) if column_count > 0 else 0

    likely_id_columns: list[str] = []
    likely_date_columns: list[str] = []
    likely_numeric_columns: list[str] = []
    likely_categorical_columns: list[str] = []

    for column in df.columns:
        series = df[column]

        if _is_likely_id_column(str(column)):
            likely_id_columns.append(str(column))

        if _is_likely_date_column(str(column), series):
            likely_date_columns.append(str(column))

        if is_numeric_dtype(series):
            likely_numeric_columns.append(str(column))

        if _is_likely_categorical_column(series, row_count):
            likely_categorical_columns.append(str(column))

    return {
        "dataset_name": dataset_name,
        "row_count": row_count,
        "column_count": column_count,
        "columns": [str(column) for column in df.columns],
        "dtypes": {str(column): str(dtype) for column, dtype in df.dtypes.items()},
        "missing_values_by_column": {
            str(column): int(count) for column, count in missing_values.items()
        },
        "missing_pct_by_column": {
            str(column): _percentage(int(count), row_count)
            for column, count in missing_values.items()
        },
        "duplicated_rows": duplicated_rows,
        "duplicated_pct": _percentage(duplicated_rows, row_count),
        "memory_usage_mb": round(
            float(df.memory_usage(deep=True).sum()) / (1024 * 1024),
            4,
        ),
        "likely_id_columns": likely_id_columns,
        "likely_date_columns": likely_date_columns,
        "likely_numeric_columns": likely_numeric_columns,
        "likely_categorical_columns": likely_categorical_columns,
    }


def profile_all_raw_datasets() -> dict[str, dict[str, Any]]:
    """Profile every available CSV in data/raw."""
    datasets = load_all_available_csvs()
    return {
        dataset_name: profile_dataframe(dataframe, dataset_name)
        for dataset_name, dataframe in datasets.items()
    }


def profile_all_processed_datasets() -> dict[str, dict[str, Any]]:
    """Profile every available CSV in data/processed."""
    datasets = _load_csvs_from_directory(PROCESSED_DATA_DIR)
    return {
        dataset_name: profile_dataframe(dataframe, dataset_name)
        for dataset_name, dataframe in datasets.items()
    }
