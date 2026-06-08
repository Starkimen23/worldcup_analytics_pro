"""Data provenance utilities for optional premium enrichment layers."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from src.config import DEFAULT_ENCODING
from src.paths import DIAGNOSTICS_DATA_DIR

PROVENANCE_PATH = DIAGNOSTICS_DATA_DIR / "enrichment_provenance.csv"
PROVENANCE_COLUMNS = [
    "dataset",
    "source",
    "source_detail",
    "as_of_date",
    "row_count",
    "rows_with_data",
    "coverage_status",
    "limitations",
]


def build_provenance_record(
    *,
    dataset: str,
    source: str,
    source_detail: str,
    df: pd.DataFrame,
    value_column: str | None = None,
    limitations: str = "",
) -> dict:
    """Build one provenance record for an enrichment output."""
    row_count = int(len(df))
    if value_column and value_column in df.columns:
        rows_with_data = int(pd.to_numeric(df[value_column], errors="coerce").notna().sum())
    else:
        rows_with_data = row_count
    if rows_with_data <= 0:
        coverage_status = "not_available_by_provider"
    elif rows_with_data < row_count:
        coverage_status = "partial"
    else:
        coverage_status = "available"
    return {
        "dataset": dataset,
        "source": source,
        "source_detail": source_detail,
        "as_of_date": pd.Timestamp.now(tz="UTC").date().isoformat(),
        "row_count": row_count,
        "rows_with_data": rows_with_data,
        "coverage_status": coverage_status,
        "limitations": limitations,
    }


def save_provenance(records: list[dict], output_path: Path | None = None, append: bool = True) -> Path:
    """Write provenance records in a stable CSV shape.

    Provenance is cumulative across enrichment providers. Keeping the latest
    row per dataset/source pair prevents one successful ingest from erasing the
    documented coverage of another source.
    """
    output = output_path or PROVENANCE_PATH
    output.parent.mkdir(parents=True, exist_ok=True)
    df = pd.DataFrame(records)
    if df.empty and output.exists():
        return output
    for column in PROVENANCE_COLUMNS:
        if column not in df.columns:
            df[column] = pd.NA
    frames = []
    if append and output.exists():
        try:
            existing = pd.read_csv(output, encoding=DEFAULT_ENCODING)
            frames.append(existing)
        except Exception:
            frames = []
    frames.append(df[PROVENANCE_COLUMNS])
    df = pd.concat(frames, ignore_index=True) if frames else df[PROVENANCE_COLUMNS]
    if df.empty:
        return output
    dedupe_columns = ["dataset", "source", "source_detail"]
    df = df.drop_duplicates(dedupe_columns, keep="last")
    df[PROVENANCE_COLUMNS].to_csv(output, index=False, encoding=DEFAULT_ENCODING)
    return output
