"""Automatic data dictionary generation for World Cup datasets."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd
from pandas.api.types import is_numeric_dtype

from src.config import DEFAULT_ENCODING
from src.data_loader import load_all_available_csvs
from src.paths import REPORTS_DIR, ensure_directories

DATA_DICTIONARY_COLUMNS = [
    "dataset",
    "column_name",
    "dtype",
    "inferred_role",
    "non_null_count",
    "null_count",
    "null_pct",
    "unique_count",
    "sample_values",
]


def _percentage(part: int, total: int) -> float:
    if total == 0:
        return 0.0

    return round((part / total) * 100, 2)


def infer_column_role(column_name: str, dtype: str | None = None) -> str:
    """Infer a stable, coarse role for a column name.

    Identifier columns take precedence, so names such as ``player_id`` are
    classified as ``id`` rather than ``player``.
    """
    normalized = column_name.strip().casefold()
    dtype_normalized = dtype.casefold() if dtype else ""

    if normalized == "id" or normalized.endswith("_id") or normalized.endswith(" id"):
        return "id"

    if "date" in normalized:
        return "date"

    if "team" in normalized or "country" in normalized or "squad" in normalized:
        return "team"

    if "player" in normalized:
        return "player"

    if "manager" in normalized or "coach" in normalized:
        return "manager"

    if "referee" in normalized:
        return "referee"

    if "tournament" in normalized or "competition" in normalized:
        return "tournament"

    if "match" in normalized or "game" in normalized:
        return "match"

    if any(token in dtype_normalized for token in ("int", "float", "number")):
        return "numeric"

    if "category" in dtype_normalized or "bool" in dtype_normalized:
        return "categorical"

    if any(token in dtype_normalized for token in ("object", "string", "str")):
        return "text"

    return "unknown"


def _format_sample_values(series: pd.Series, max_values: int = 5) -> str:
    values: list[str] = []
    for value in series.dropna().unique()[:max_values]:
        values.append(str(value))

    return " | ".join(values)


def build_data_dictionary_for_dataframe(
    df: pd.DataFrame,
    dataset_name: str,
) -> pd.DataFrame:
    """Build a tabular data dictionary for a single DataFrame."""
    rows: list[dict[str, Any]] = []
    row_count = int(len(df))

    for column in df.columns:
        series = df[column]
        null_count = int(series.isna().sum())
        non_null_count = int(series.notna().sum())
        dtype = str(series.dtype)
        inferred_role = infer_column_role(str(column), dtype)

        if inferred_role == "unknown" and is_numeric_dtype(series):
            inferred_role = "numeric"

        rows.append(
            {
                "dataset": dataset_name,
                "column_name": str(column),
                "dtype": dtype,
                "inferred_role": inferred_role,
                "non_null_count": non_null_count,
                "null_count": null_count,
                "null_pct": _percentage(null_count, row_count),
                "unique_count": int(series.nunique(dropna=True)),
                "sample_values": _format_sample_values(series),
            }
        )

    return pd.DataFrame(rows, columns=DATA_DICTIONARY_COLUMNS)


def build_global_data_dictionary_from_raw() -> pd.DataFrame:
    """Build one data dictionary covering every available raw CSV."""
    dictionaries = [
        build_data_dictionary_for_dataframe(dataframe, dataset_name)
        for dataset_name, dataframe in load_all_available_csvs().items()
    ]

    if not dictionaries:
        return pd.DataFrame(columns=DATA_DICTIONARY_COLUMNS)

    return pd.concat(dictionaries, ignore_index=True)


def save_data_dictionary(output_path: Path | None = None) -> Path:
    """Save the global raw-data dictionary and return the output path."""
    ensure_directories()
    resolved_output_path = output_path or REPORTS_DIR / "data_dictionary.csv"
    resolved_output_path.parent.mkdir(parents=True, exist_ok=True)

    data_dictionary = build_global_data_dictionary_from_raw()
    data_dictionary.to_csv(
        resolved_output_path,
        index=False,
        encoding=DEFAULT_ENCODING,
    )
    return resolved_output_path
