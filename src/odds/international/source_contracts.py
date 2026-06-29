"""Source contracts for P2A-WC local odds adapters."""

from __future__ import annotations

import json
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pandas as pd


SUPPORTED_MARKETS = {"1x2"}
FUTURE_PASSTHROUGH_MARKETS = {"over_under", "btts", "asian_handicap"}
ALL_KNOWN_MARKETS = SUPPORTED_MARKETS | FUTURE_PASSTHROUGH_MARKETS


@dataclass(frozen=True)
class SourceContract:
    """A lightweight declaration for a supported local source export."""

    source: str
    expected_path: str
    file_types: tuple[str, ...]
    required_outputs: tuple[str, ...]
    notes: str


SOURCE_CONTRACTS: dict[str, SourceContract] = {
    "sportmonks": SourceContract(
        source="sportmonks",
        expected_path="data/raw/odds/international/sportmonks/*.json",
        file_types=(".json",),
        required_outputs=(
            "source_fixture_id",
            "kickoff_utc",
            "competition",
            "season",
            "home_team_raw",
            "away_team_raw",
            "bookmaker",
            "market",
            "odds_home",
            "odds_draw",
            "odds_away",
        ),
        notes="Local Sportmonks JSON exports only; no live credentials required.",
    ),
    "thestatsapi": SourceContract(
        source="thestatsapi",
        expected_path="data/raw/odds/international/thestatsapi/*.json",
        file_types=(".json",),
        required_outputs=(
            "source_fixture_id",
            "competition",
            "season",
            "bookmaker",
            "market",
            "odds_home",
            "odds_draw",
            "odds_away",
        ),
        notes="Local TheStatsAPI JSON exports only; no live credentials required.",
    ),
    "theoddsapi": SourceContract(
        source="theoddsapi",
        expected_path="data/raw/odds/international/theoddsapi/*.json",
        file_types=(".json",),
        required_outputs=(
            "source_fixture_id",
            "sport_key",
            "kickoff_utc",
            "home_team_raw",
            "away_team_raw",
            "bookmaker",
            "market",
            "odds_home",
            "odds_draw",
            "odds_away",
        ),
        notes="Local The Odds API JSON exports only; no live credentials required.",
    ),
    "local_csv": SourceContract(
        source="local_csv",
        expected_path="data/raw/odds/international/**/*.csv",
        file_types=(".csv",),
        required_outputs=(
            "match_date",
            "competition",
            "home_team_raw",
            "away_team_raw",
            "bookmaker",
            "market",
        ),
        notes="Manual CSV exports with flexible column mappings.",
    ),
    "local_xlsx": SourceContract(
        source="local_xlsx",
        expected_path="data/raw/odds/international/**/*.xlsx",
        file_types=(".xlsx", ".xlsm", ".xls"),
        required_outputs=(
            "match_date",
            "competition",
            "home_team_raw",
            "away_team_raw",
            "bookmaker",
            "market",
        ),
        notes="Manual Excel exports; invalid sheets are logged and skipped.",
    ),
}


def canonical_market(value: Any) -> str:
    """Return the canonical market name for known 1X2-like source labels."""

    text = _clean_token(value)
    if text in {"1x2", "h2h", "match_winner", "match winner", "full_time_result"}:
        return "1x2"
    if text in {"totals", "over_under", "over under"}:
        return "over_under"
    if text in {"both_teams_to_score", "btts"}:
        return "btts"
    if text in {"asian_handicap", "asian handicap", "spreads"}:
        return "asian_handicap"
    return text or "1x2"


def validate_normalized_source_frame(
    frame: pd.DataFrame,
    *,
    source: str,
) -> list[dict[str, Any]]:
    """Return warnings for missing contract columns without raising."""

    if frame.empty:
        return []
    contract = SOURCE_CONTRACTS[source]
    missing = [
        column for column in contract.required_outputs if column not in frame.columns
    ]
    if not missing:
        return []
    return [
        {
            "source": source,
            "warning": "missing_contract_columns",
            "missing_columns": ",".join(missing),
        }
    ]


def json_export_files(path: str | Path) -> list[Path]:
    """Return JSON files from a file or directory path."""

    root = Path(path)
    if root.is_file() and root.suffix.casefold() == ".json":
        return [root]
    if not root.exists():
        return []
    return sorted(item for item in root.rglob("*.json") if item.is_file())


def csv_export_files(path: str | Path) -> list[Path]:
    """Return CSV files from a file or directory path."""

    root = Path(path)
    if root.is_file() and root.suffix.casefold() == ".csv":
        return [root]
    if not root.exists():
        return []
    return sorted(item for item in root.rglob("*.csv") if item.is_file())


def xlsx_export_files(path: str | Path) -> list[Path]:
    """Return spreadsheet files from a file or directory path."""

    root = Path(path)
    suffixes = {".xlsx", ".xlsm", ".xls"}
    if root.is_file() and root.suffix.casefold() in suffixes:
        return [root]
    if not root.exists():
        return []
    return sorted(
        item for item in root.rglob("*") if item.is_file() and item.suffix.casefold() in suffixes
    )


def load_json_payload(path: Path) -> Any:
    """Load a JSON export using UTF-8 with BOM tolerance."""

    return json.loads(path.read_text(encoding="utf-8-sig"))


def iter_payload_records(payload: Any) -> Iterable[dict[str, Any]]:
    """Yield likely fixture records from common API export wrappers."""

    if isinstance(payload, list):
        for item in payload:
            if isinstance(item, dict):
                yield item
        return
    if not isinstance(payload, dict):
        return
    for key in ("data", "fixtures", "matches", "events", "response"):
        value = payload.get(key)
        if isinstance(value, list):
            for item in value:
                if isinstance(item, dict):
                    yield item
            return
    yield payload


def first_value(record: dict[str, Any], names: tuple[str, ...], default: Any = None) -> Any:
    """Return the first present and non-empty value from a record."""

    for name in names:
        if name in record and record[name] not in (None, ""):
            return record[name]
    return default


def parse_decimal(value: Any) -> float | None:
    """Parse a decimal odds value, returning None on invalid or missing input."""

    try:
        if pd.isna(value):
            return None
        parsed = float(value)
    except (TypeError, ValueError):
        return None
    return parsed if parsed > 1.0 else None


def clean_bookmaker(value: Any) -> str:
    """Return a normalized bookmaker label suitable for filtering."""

    text = str(value or "").strip()
    return _clean_token(text).replace(" ", "_") or "unknown"


def clean_source_file(path: Path, project_root: Path | None = None) -> str:
    """Return a stable source-file label."""

    if project_root is not None:
        try:
            return str(path.resolve().relative_to(project_root.resolve()))
        except ValueError:
            pass
    return str(path)


def _clean_token(value: Any) -> str:
    return str(value or "").strip().casefold()
