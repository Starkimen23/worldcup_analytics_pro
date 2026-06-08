"""Defensive ScraperFC integration for optional xG and market value enrichment.

This module intentionally treats ScraperFC as an optional provider. The project
can keep running when the package is not installed, when a provider changes its
API, or when no internet access is available.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from uuid import uuid4

import pandas as pd

from src.config import DEFAULT_ENCODING
from src.paths import SCRAPERFC_EXTERNAL_DIR


XG_COLUMNS = [
    "team_name",
    "match_date",
    "opponent",
    "xg_for",
    "xg_against",
    "minutes",
    "source",
    "source_updated_at",
    "ingestion_run_id",
    "data_quality_status",
]

PLAYER_MARKET_VALUE_COLUMNS = [
    "team_name",
    "player_name",
    "market_value_eur",
    "position",
    "source",
    "source_updated_at",
    "ingestion_run_id",
    "data_quality_status",
]

SQUAD_MARKET_VALUE_COLUMNS = [
    "team_name",
    "squad_total_market_value",
    "squad_avg_market_value",
    "player_count",
    "source",
    "source_updated_at",
    "ingestion_run_id",
    "data_quality_status",
]


@dataclass(frozen=True)
class IngestionResult:
    """Container for optional external ingestion output."""

    data: pd.DataFrame
    source: str
    warnings: list[str]
    ingestion_run_id: str


class ScraperFCClient:
    """Small adapter around ScraperFC with safe unavailable states."""

    def __init__(self, provider: str | None = None) -> None:
        self.provider = provider or "scraperfc"
        self.ingestion_run_id = str(uuid4())
        self.source_updated_at = datetime.now(timezone.utc).isoformat()

    def is_available(self) -> bool:
        """Return whether ScraperFC can be imported in this environment."""
        try:
            __import__("ScraperFC")
        except Exception:
            return False
        return True

    def get_available_providers(self) -> list[str]:
        """Return known provider labels without relying on provider internals."""
        providers = ["scraperfc"]
        if self.is_available():
            providers.append("scraperfc_installed")
        return providers

    def ingest_recent_xg(
        self,
        teams: list[str] | None = None,
        season: str | None = None,
        months_back: int = 12,
        dry_run: bool = False,
    ) -> IngestionResult:
        """Best-effort xG ingestion.

        A real provider implementation can be plugged in later. Today this
        returns an empty standardized frame with provenance and warnings rather
        than guessing or fabricating xG.
        """
        warnings = []
        manual_path = SCRAPERFC_EXTERNAL_DIR / "xg_manual.csv"
        if self.provider == "manual_csv" and manual_path.exists():
            data = standardize_xg_df(pd.read_csv(manual_path, encoding=DEFAULT_ENCODING), source="manual_csv")
            return IngestionResult(data=data, source="manual_csv", warnings=warnings, ingestion_run_id=self.ingestion_run_id)
        if dry_run:
            warnings.append("Dry-run: no ScraperFC request was executed.")
        elif not self.is_available():
            warnings.append("ScraperFC is not installed or is not available in this environment.")
        else:
            warnings.append("ScraperFC provider is available, but no stable xG adapter is configured yet.")
        if self.provider == "manual_csv":
            warnings.append(f"Manual xG CSV not found: {manual_path}")
        data = _empty_df(XG_COLUMNS)
        return IngestionResult(data=data, source=self.provider, warnings=warnings, ingestion_run_id=self.ingestion_run_id)

    def ingest_player_market_values(
        self,
        teams: list[str] | None = None,
        season: str | None = None,
        dry_run: bool = False,
    ) -> IngestionResult:
        """Best-effort player market value ingestion."""
        warnings = []
        manual_path = SCRAPERFC_EXTERNAL_DIR / "player_market_values_manual.csv"
        if self.provider == "manual_csv" and manual_path.exists():
            data = standardize_market_value_df(pd.read_csv(manual_path, encoding=DEFAULT_ENCODING), source="manual_csv")
            return IngestionResult(data=data, source="manual_csv", warnings=warnings, ingestion_run_id=self.ingestion_run_id)
        if dry_run:
            warnings.append("Dry-run: no market value request was executed.")
        elif not self.is_available():
            warnings.append("ScraperFC is not installed or is not available in this environment.")
        else:
            warnings.append("ScraperFC provider is available, but no stable market value adapter is configured yet.")
        if self.provider == "manual_csv":
            warnings.append(f"Manual player market value CSV not found: {manual_path}")
        data = _empty_df(PLAYER_MARKET_VALUE_COLUMNS)
        return IngestionResult(data=data, source=self.provider, warnings=warnings, ingestion_run_id=self.ingestion_run_id)

    def build_coverage_report(
        self,
        teams: list[str],
        xg_df: pd.DataFrame | None = None,
        market_value_df: pd.DataFrame | None = None,
    ) -> pd.DataFrame:
        """Build team-level coverage diagnostics for optional enrichment data."""
        xg_names = _team_set(xg_df, "team_name")
        market_names = _team_set(market_value_df, "team_name")
        rows = []
        for team in teams:
            has_xg = team in xg_names
            has_market = team in market_names
            rows.append(
                {
                    "team_name": team,
                    "has_recent_xg": has_xg,
                    "has_market_value": has_market,
                    "enrichment_coverage_score": int(has_xg) * 50 + int(has_market) * 50,
                    "data_quality_status": _coverage_status(has_xg, has_market),
                }
            )
        return pd.DataFrame(rows)


def standardize_xg_df(df: pd.DataFrame | None, source: str = "scraperfc") -> pd.DataFrame:
    """Return a standardized xG dataframe with project columns."""
    if df is None or df.empty:
        return _empty_df(XG_COLUMNS)
    standardized = df.copy()
    _ensure_columns(standardized, XG_COLUMNS)
    standardized["source"] = standardized["source"].fillna(source)
    standardized["source_updated_at"] = standardized["source_updated_at"].fillna(datetime.now(timezone.utc).isoformat())
    standardized["ingestion_run_id"] = standardized["ingestion_run_id"].fillna(str(uuid4()))
    standardized["data_quality_status"] = standardized["data_quality_status"].fillna("provided")
    return standardized[XG_COLUMNS]


def standardize_market_value_df(df: pd.DataFrame | None, source: str = "scraperfc") -> pd.DataFrame:
    """Return a standardized player market value dataframe with project columns."""
    if df is None or df.empty:
        return _empty_df(PLAYER_MARKET_VALUE_COLUMNS)
    standardized = df.copy()
    _ensure_columns(standardized, PLAYER_MARKET_VALUE_COLUMNS)
    standardized["source"] = standardized["source"].fillna(source)
    standardized["source_updated_at"] = standardized["source_updated_at"].fillna(datetime.now(timezone.utc).isoformat())
    standardized["ingestion_run_id"] = standardized["ingestion_run_id"].fillna(str(uuid4()))
    standardized["data_quality_status"] = standardized["data_quality_status"].fillna("provided")
    return standardized[PLAYER_MARKET_VALUE_COLUMNS]


def _empty_df(columns: list[str]) -> pd.DataFrame:
    return pd.DataFrame(columns=columns)


def _ensure_columns(df: pd.DataFrame, columns: list[str]) -> None:
    for column in columns:
        if column not in df.columns:
            df[column] = pd.NA


def _team_set(df: pd.DataFrame | None, column: str) -> set[str]:
    if df is None or df.empty or column not in df.columns:
        return set()
    return set(df[column].dropna().astype(str).str.strip())


def _coverage_status(has_xg: bool, has_market: bool) -> str:
    if has_xg and has_market:
        return "xg_and_market_available"
    if has_xg:
        return "missing_market_value"
    if has_market:
        return "missing_recent_xg"
    return "missing_enrichment"
