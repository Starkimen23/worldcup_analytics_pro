"""Lightweight report exporters for CSV, Excel, and JSON outputs."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import pandas as pd

from src.config import DEFAULT_ENCODING
from src.paths import EXPORTS_DIR


def ensure_export_dir(output_dir: Path | None = None) -> Path:
    """Create and return the export directory."""

    export_dir = output_dir or EXPORTS_DIR
    export_dir.mkdir(parents=True, exist_ok=True)
    return export_dir


def safe_filename(value: str) -> str:
    """Return a filesystem-friendly filename stem or filename."""

    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "_", str(value).strip())
    cleaned = re.sub(r"_+", "_", cleaned).strip("._-")
    return cleaned or "report"


def export_dataframe_csv(
    df: pd.DataFrame,
    filename: str,
    output_dir: Path | None = None,
) -> Path:
    output_path = ensure_export_dir(output_dir) / safe_filename(filename)
    if output_path.suffix.lower() != ".csv":
        output_path = output_path.with_suffix(".csv")
    df.to_csv(output_path, index=False, encoding=DEFAULT_ENCODING)
    return output_path


def export_dataframe_excel(
    df: pd.DataFrame,
    filename: str,
    output_dir: Path | None = None,
    sheet_name: str = "Report",
) -> Path:
    output_path = ensure_export_dir(output_dir) / safe_filename(filename)
    if output_path.suffix.lower() not in {".xlsx", ".xls"}:
        output_path = output_path.with_suffix(".xlsx")
    with pd.ExcelWriter(output_path, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name=_safe_sheet_name(sheet_name))
    return output_path


def export_dict_json(
    data: dict,
    filename: str,
    output_dir: Path | None = None,
) -> Path:
    output_path = ensure_export_dir(output_dir) / safe_filename(filename)
    if output_path.suffix.lower() != ".json":
        output_path = output_path.with_suffix(".json")
    output_path.write_text(
        json.dumps(_json_safe(data), indent=2, ensure_ascii=False),
        encoding=DEFAULT_ENCODING,
    )
    return output_path


def export_report_bundle(
    report_name: str,
    tables: dict[str, pd.DataFrame],
    metadata: dict,
    output_dir: Path | None = None,
) -> dict[str, Path]:
    """Export metadata JSON, table CSVs, and a multi-sheet Excel workbook."""

    export_dir = ensure_export_dir(output_dir)
    base_name = safe_filename(report_name)
    paths: dict[str, Path] = {}

    paths["metadata_json"] = export_dict_json(metadata, f"{base_name}_metadata.json", export_dir)

    for table_name, table_df in tables.items():
        paths[f"{table_name}_csv"] = export_dataframe_csv(
            table_df,
            f"{base_name}_{safe_filename(table_name)}.csv",
            export_dir,
        )

    excel_path = export_dir / f"{base_name}.xlsx"
    with pd.ExcelWriter(excel_path, engine="openpyxl") as writer:
        for table_name, table_df in tables.items():
            table_df.to_excel(
                writer,
                index=False,
                sheet_name=_safe_sheet_name(table_name),
            )
        pd.DataFrame([metadata]).to_excel(writer, index=False, sheet_name="Metadata")
    paths["excel"] = excel_path
    return paths


def _safe_sheet_name(value: str) -> str:
    cleaned = re.sub(r"[\[\]:*?/\\]+", "_", safe_filename(value))
    return (cleaned or "Report")[:31]


def _json_safe(value: Any) -> Any:
    if isinstance(value, dict):
        return {str(key): _json_safe(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_json_safe(item) for item in value]
    if isinstance(value, tuple):
        return [_json_safe(item) for item in value]
    if hasattr(value, "item"):
        try:
            return value.item()
        except (ValueError, TypeError):
            pass
    if not isinstance(value, (dict, list, tuple)):
        try:
            if pd.isna(value):
                return None
        except (TypeError, ValueError):
            pass
    return value
