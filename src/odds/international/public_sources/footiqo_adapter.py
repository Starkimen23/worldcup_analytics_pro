"""Footiqo World Cup public/export adapter."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd

from src.odds.international.local_csv_adapter import normalize_local_frame
from src.odds.international.public_sources.common import read_html_tables
from src.odds.international.source_contracts import clean_source_file
from src.odds.normalization import normalize_text


def normalize_footiqo_frame(
    frame: pd.DataFrame,
    *,
    source_file: str = "footiqo",
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Normalize a Footiqo CSV/XLSX/HTML table into local adapter columns."""

    prepared = _prepare_footiqo_columns(frame)
    normalized, warnings = normalize_local_frame(
        prepared,
        source_file=source_file,
        default_source="footiqo",
    )
    if not normalized.empty:
        normalized["source"] = "footiqo"
        normalized["competition"] = normalized["competition"].fillna("FIFA World Cup")
        normalized["bookmaker"] = normalized["bookmaker"].replace({"unknown": "1xbet"})
        normalized["odds_type"] = normalized["odds_type"].fillna("closing_or_latest")
        normalized.loc[
            normalized["odds_type"].astype(str).str.strip() == "",
            "odds_type",
        ] = "closing_or_latest"
        normalized["source_quality_score"] = [
            0.6 if row.get("collected_at") else 0.4
            for row in normalized.to_dict("records")
        ]
        normalized["source_warning"] = "not_sharp_benchmark"
    return normalized, pd.DataFrame(warnings)


def load_footiqo_exports(
    path: str | Path,
    *,
    project_root: Path | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Load saved Footiqo raw CSV/XLSX/HTML exports."""

    root = Path(path)
    if not root.exists():
        return pd.DataFrame(), pd.DataFrame()
    frames: list[pd.DataFrame] = []
    warnings: list[pd.DataFrame] = []
    files = [root] if root.is_file() else sorted(item for item in root.rglob("*") if item.is_file())
    files = [item for item in files if not _is_generated_artifact(item)]
    for file_path in files:
        source_file = clean_source_file(file_path, project_root)
        try:
            suffix = file_path.suffix.casefold()
            if suffix == ".csv":
                table = pd.read_csv(file_path, low_memory=False)
                normalized, warning_frame = normalize_footiqo_frame(table, source_file=source_file)
                frames.append(normalized)
                warnings.append(warning_frame)
            elif suffix in {".xlsx", ".xlsm", ".xls"}:
                workbook = pd.ExcelFile(file_path)
                for sheet in workbook.sheet_names:
                    table = pd.read_excel(workbook, sheet_name=sheet)
                    normalized, warning_frame = normalize_footiqo_frame(
                        table,
                        source_file=f"{source_file}::{sheet}",
                    )
                    frames.append(normalized)
                    warnings.append(warning_frame)
            elif suffix in {".html", ".htm"}:
                html = file_path.read_text(encoding="utf-8", errors="ignore")
                for idx, table in enumerate(read_html_tables(html)):
                    normalized, warning_frame = normalize_footiqo_frame(
                        table,
                        source_file=f"{source_file}::table_{idx}",
                    )
                    frames.append(normalized)
                    warnings.append(warning_frame)
        except Exception as error:
            warnings.append(
                pd.DataFrame(
                    [
                        {
                            "source": "footiqo",
                            "source_file": source_file,
                            "warning": "footiqo_file_parse_failed",
                            "detail": str(error),
                        }
                    ]
                )
            )
    output = pd.concat([frame for frame in frames if not frame.empty], ignore_index=True) if frames else pd.DataFrame()
    non_empty_warnings = [frame for frame in warnings if not frame.empty]
    warning_output = pd.concat(non_empty_warnings, ignore_index=True) if non_empty_warnings else pd.DataFrame()
    return output, warning_output


def _is_generated_artifact(path: Path) -> bool:
    name = path.name.casefold()
    return any(token in name for token in ("manifest", "warnings", "normalized", "instructions"))


def _prepare_footiqo_columns(frame: pd.DataFrame) -> pd.DataFrame:
    output = frame.copy()
    rename: dict[Any, str] = {}
    for column in output.columns:
        norm = normalize_text(column)
        if norm in {"home", "home team", "team 1", "team1"}:
            rename[column] = "home_team"
        elif norm in {"away", "away team", "team 2", "team2"}:
            rename[column] = "away_team"
        elif norm in {"date", "match date", "fixture date"}:
            rename[column] = "match_date"
        elif norm in {"comp", "competition", "tournament"}:
            rename[column] = "competition"
        elif norm in {"book", "bookmaker", "sportsbook"}:
            rename[column] = "bookmaker"
        elif norm in {"1xbet 1", "home odds", "odds 1", "home"}:
            rename[column] = "odds_home"
        elif norm in {"1xbet x", "draw odds", "odds x", "draw"}:
            rename[column] = "odds_draw"
        elif norm in {"1xbet 2", "away odds", "odds 2", "away"}:
            rename[column] = "odds_away"
        elif norm in {"score home", "home score", "home goals", "hg"}:
            rename[column] = "result_home_goals"
        elif norm in {"score away", "away score", "away goals", "ag"}:
            rename[column] = "result_away_goals"
    output = output.rename(columns=rename)
    if "bookmaker" not in output.columns:
        output["bookmaker"] = "1xbet"
    if "market" not in output.columns:
        output["market"] = "1x2"
    if "source" not in output.columns:
        output["source"] = "footiqo"
    if "odds_type" not in output.columns:
        output["odds_type"] = "closing_or_latest"
    return output
