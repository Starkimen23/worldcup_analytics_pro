"""OddsPortal World Championship 2026 public 1X2 adapter."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from src.odds.international.public_sources.targeted_1x2 import (
    BLOCKED,
    JS_REQUIRED,
    LOGIN_REQUIRED,
    MANUAL_EXPORT_NEEDED,
    extract_1x2_rows_from_html,
    extract_match_links,
    load_targeted_source_exports,
)


SOURCE = "oddsportal"
DEFAULT_BOOKMAKER = "oddsportal_average"


def normalize_oddsportal_html(
    html: str,
    *,
    source_file: str = "oddsportal",
    source_url: str = "",
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Normalize an OddsPortal page into 1X2 source rows."""

    frame, audit = extract_1x2_rows_from_html(
        html,
        source=SOURCE,
        source_file=source_file,
        source_url=source_url,
        default_bookmaker=DEFAULT_BOOKMAKER,
        default_odds_type="current_or_archived",
        default_is_closing=False,
        default_diagnostic_only=True,
        source_quality_score=0.6,
    )
    if not frame.empty:
        frame["bookmaker"] = frame["bookmaker"].replace({"unknown": DEFAULT_BOOKMAKER})
        frame["source_quality_score"] = [
            0.8 if str(row.get("bookmaker") or "").startswith("oddsportal_") else 0.6
            for row in frame.to_dict("records")
        ]
    if not audit.empty and audit.iloc[0]["audit_reason"] in {LOGIN_REQUIRED, BLOCKED, JS_REQUIRED}:
        audit.loc[:, "audit_reason"] = MANUAL_EXPORT_NEEDED
        audit.loc[:, "detail"] = "public_page_not_parseable_without_manual_export"
    return frame, audit


def detect_oddsportal_match_links(html: str, base_url: str) -> list[str]:
    """Detect likely OddsPortal match-detail links from a competition page."""

    return extract_match_links(
        html,
        base_url,
        include_tokens=("/football/world/world-championship-2026/",),
        exclude_tokens=(
            "/standings",
            "/fixtures",
            "/results",
            "/archive",
            "/outrights",
            "/draw",
        ),
    )


def load_oddsportal_exports(
    path: str | Path,
    *,
    project_root: Path | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Load saved OddsPortal normalized exports or raw HTML fallback."""

    return load_targeted_source_exports(
        path,
        project_root=project_root,
        source=SOURCE,
        default_bookmaker=DEFAULT_BOOKMAKER,
        default_odds_type="current_or_archived",
        default_is_closing=False,
        default_diagnostic_only=True,
        source_quality_score=0.6,
        normalize_html=lambda html, source_file, source_url: normalize_oddsportal_html(
            html,
            source_file=source_file,
            source_url=source_url,
        ),
    )
