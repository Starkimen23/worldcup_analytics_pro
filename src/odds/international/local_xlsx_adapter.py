"""Flexible XLSX adapter for local World Cup / international odds exports."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd

from src.odds.international.local_csv_adapter import normalize_local_frame
from src.odds.international.source_contracts import (
    clean_source_file,
    validate_normalized_source_frame,
    xlsx_export_files,
)


def load_local_xlsx_exports(
    path: str | Path,
    *,
    project_root: Path | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Load all sheets from local Excel exports, skipping invalid sheets."""

    frames: list[pd.DataFrame] = []
    warnings: list[dict[str, Any]] = []
    for workbook_path in xlsx_export_files(path):
        source_file = clean_source_file(workbook_path, project_root)
        try:
            workbook = pd.ExcelFile(workbook_path)
        except Exception as error:
            warnings.append(
                {
                    "source": "local_xlsx",
                    "source_file": source_file,
                    "warning": "workbook_read_failed",
                    "detail": str(error),
                }
            )
            continue
        for sheet_name in workbook.sheet_names:
            try:
                frame = pd.read_excel(workbook, sheet_name=sheet_name)
            except Exception as error:
                warnings.append(
                    {
                        "source": "local_xlsx",
                        "source_file": source_file,
                        "sheet": sheet_name,
                        "warning": "sheet_read_failed",
                        "detail": str(error),
                    }
                )
                continue
            normalized, sheet_warnings = normalize_local_frame(
                frame,
                source_file=f"{source_file}::{sheet_name}",
                default_source="local_xlsx",
            )
            if not normalized.empty:
                frames.append(normalized)
            warnings.extend(sheet_warnings)
    output = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()
    warnings.extend(validate_normalized_source_frame(output, source="local_xlsx"))
    return output, pd.DataFrame(warnings)
