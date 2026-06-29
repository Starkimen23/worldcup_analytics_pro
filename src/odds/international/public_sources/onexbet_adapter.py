"""1xBet World Cup 2026 public snapshot adapter."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from src.odds.international.public_sources.targeted_1x2 import (
    extract_1x2_rows_from_html,
    load_targeted_source_exports,
)


SOURCE = "1xbet"
DEFAULT_BOOKMAKER = "1xbet"


def normalize_onexbet_html(
    html: str,
    *,
    source_file: str = "1xbet",
    source_url: str = "",
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Normalize a 1xBet public line page into current 1X2 snapshot rows."""

    frame, audit = extract_1x2_rows_from_html(
        html,
        source=SOURCE,
        source_file=source_file,
        source_url=source_url,
        default_bookmaker=DEFAULT_BOOKMAKER,
        default_odds_type="current_snapshot",
        default_is_closing=False,
        default_is_opening=False,
        default_diagnostic_only=True,
        source_quality_score=0.6,
    )
    if not frame.empty:
        frame["bookmaker"] = DEFAULT_BOOKMAKER
        frame["diagnostic_only"] = True
        frame["is_closing"] = False
        frame["is_opening"] = False
        frame["odds_type"] = "current_snapshot"
    return frame, audit


def load_onexbet_exports(
    path: str | Path,
    *,
    project_root: Path | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Load saved 1xBet normalized exports or raw HTML fallback."""

    return load_targeted_source_exports(
        path,
        project_root=project_root,
        source=SOURCE,
        default_bookmaker=DEFAULT_BOOKMAKER,
        default_odds_type="current_snapshot",
        default_is_closing=False,
        default_is_opening=False,
        default_diagnostic_only=True,
        source_quality_score=0.6,
        normalize_html=lambda html, source_file, source_url: normalize_onexbet_html(
            html,
            source_file=source_file,
            source_url=source_url,
        ),
    )
