"""BetExplorer World Championship 2026 public 1X2 adapter."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from src.odds.international.public_sources.targeted_1x2 import (
    extract_1x2_rows_from_html,
    extract_match_links,
    load_targeted_source_exports,
)


SOURCE = "betexplorer"
DEFAULT_BOOKMAKER = "market_average_or_unknown"


def normalize_betexplorer_html(
    html: str,
    *,
    source_file: str = "betexplorer",
    source_url: str = "",
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Normalize a BetExplorer match/detail page into 1X2 source rows."""

    frame, audit = extract_1x2_rows_from_html(
        html,
        source=SOURCE,
        source_file=source_file,
        source_url=source_url,
        default_bookmaker=DEFAULT_BOOKMAKER,
        default_odds_type="archived_or_latest",
        default_is_closing=True,
        default_diagnostic_only=False,
        source_quality_score=0.6,
    )
    if not frame.empty:
        clear_bookmaker = frame["bookmaker"].astype(str).str.strip().ne(DEFAULT_BOOKMAKER).any()
        has_timestamp = frame.get("collected_at", pd.Series(dtype=str)).notna().any()
        if clear_bookmaker and has_timestamp:
            frame["source_quality_score"] = 0.8
    return frame, audit


def detect_betexplorer_match_links(html: str, base_url: str) -> list[str]:
    """Detect likely BetExplorer match-detail links from a competition page."""

    links = extract_match_links(
        html,
        base_url,
        include_tokens=("/football/world/world-championship-2026/",),
        exclude_tokens=(
            "/standings",
            "/fixtures",
            "/results",
            "/archive",
            "/draw",
            "/outrights",
            "/odds-comparison",
        ),
    )
    return [link for link in links if "?stage=" not in link.casefold() and "&activecountry=" not in link.casefold()]


def load_betexplorer_exports(
    path: str | Path,
    *,
    project_root: Path | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Load saved BetExplorer normalized exports or raw HTML fallback."""

    return load_targeted_source_exports(
        path,
        project_root=project_root,
        source=SOURCE,
        default_bookmaker=DEFAULT_BOOKMAKER,
        default_odds_type="archived_or_latest",
        default_is_closing=True,
        default_diagnostic_only=False,
        source_quality_score=0.6,
        normalize_html=lambda html, source_file, source_url: normalize_betexplorer_html(
            html,
            source_file=source_file,
            source_url=source_url,
        ),
    )
