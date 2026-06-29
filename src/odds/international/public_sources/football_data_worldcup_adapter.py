"""Football-Data World Cup XLSX/CSV adapter."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from src.odds.international.local_csv_adapter import normalize_local_frame
from src.odds.international.source_contracts import clean_source_file
from src.odds.normalization import normalize_text


WORLD_CUP_MARKERS = ("world cup", "worldcup", "fifa world cup", "international")


def normalize_football_data_worldcup_frame(
    frame: pd.DataFrame,
    *,
    source_file: str = "football_data_worldcup",
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Normalize a Football-Data World Cup table and mark results-only rows."""

    if not _looks_worldcup_or_international(frame, source_file):
        return pd.DataFrame(), pd.DataFrame(
            [
                {
                    "source": "football_data_worldcup",
                    "source_file": source_file,
                    "warning": "non_worldcup_sheet_skipped",
                }
            ]
        )
    prepared = _prepare_columns(frame)
    normalized, warnings = normalize_local_frame(
        prepared,
        source_file=source_file,
        default_source="football_data_worldcup",
    )
    if not normalized.empty:
        normalized["source"] = "football_data_worldcup"
        normalized["competition"] = normalized["competition"].fillna("FIFA World Cup")
        has_odds = normalized[["odds_home", "odds_draw", "odds_away"]].notna().all(axis=1)
        normalized["results_only"] = ~has_odds
        normalized.loc[normalized["results_only"], "market"] = "results_only"
    return normalized, pd.DataFrame(warnings)


def load_football_data_worldcup_exports(
    path: str | Path,
    *,
    project_root: Path | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Load saved Football-Data World Cup CSV/XLSX files."""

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
                normalized, warning_frame = normalize_football_data_worldcup_frame(
                    table,
                    source_file=source_file,
                )
                frames.append(normalized)
                warnings.append(warning_frame)
            elif suffix in {".xlsx", ".xlsm", ".xls"}:
                workbook = pd.ExcelFile(file_path)
                for sheet in workbook.sheet_names:
                    table = pd.read_excel(workbook, sheet_name=sheet)
                    normalized, warning_frame = normalize_football_data_worldcup_frame(
                        table,
                        source_file=f"{source_file}::{sheet}",
                    )
                    frames.append(normalized)
                    warnings.append(warning_frame)
        except Exception as error:
            warnings.append(
                pd.DataFrame(
                    [
                        {
                            "source": "football_data_worldcup",
                            "source_file": source_file,
                            "warning": "football_data_worldcup_parse_failed",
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
    return any(token in name for token in ("manifest", "warnings", "normalized"))


def _looks_worldcup_or_international(frame: pd.DataFrame, source_file: str) -> bool:
    text = " ".join([source_file, *[str(column) for column in frame.columns]]).casefold()
    if any(marker in text for marker in WORLD_CUP_MARKERS):
        return True
    if "competition" in {normalize_text(column) for column in frame.columns}:
        for column in frame.columns:
            if normalize_text(column) == "competition":
                values = frame[column].dropna().astype(str).head(20).str.casefold()
                return bool(values.str.contains("world cup|international", regex=True).any())
    return False


def _prepare_columns(frame: pd.DataFrame) -> pd.DataFrame:
    output = frame.copy()
    rename = {}
    for column in output.columns:
        norm = normalize_text(column)
        if norm == "date":
            rename[column] = "match_date"
        elif norm in {"home team", "home"}:
            rename[column] = "home_team"
        elif norm in {"away team", "away"}:
            rename[column] = "away_team"
        elif norm == "fthg":
            rename[column] = "result_home_goals"
        elif norm == "ftag":
            rename[column] = "result_away_goals"
        elif norm in {"b365h", "home odds", "odds home"}:
            rename[column] = "odds_home"
        elif norm in {"b365d", "draw odds", "odds draw"}:
            rename[column] = "odds_draw"
        elif norm in {"b365a", "away odds", "odds away"}:
            rename[column] = "odds_away"
    output = output.rename(columns=rename)
    if "competition" not in output.columns:
        output["competition"] = "FIFA World Cup"
    if "bookmaker" not in output.columns:
        output["bookmaker"] = "football_data_worldcup"
    if "market" not in output.columns:
        output["market"] = "1x2"
    if "source" not in output.columns:
        output["source"] = "football_data_worldcup"
    return output
