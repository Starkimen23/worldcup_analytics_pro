"""Basic source quality scoring for international odds rows."""

from __future__ import annotations

from typing import Any

import pandas as pd

from src.odds.normalization import normalize_text


SHARP_BOOKMAKERS = {
    "pinnacle",
    "pinny",
    "betfair",
    "matchbook",
    "smarkets",
    "exchange",
}


def source_quality_score(row: dict[str, Any]) -> float:
    """Assign a transparent, non-exclusionary audit score to one odds row."""

    bookmaker = normalize_text(row.get("bookmaker")).replace(" ", "_")
    has_timestamp = any(
        _present(row.get(column))
        for column in ("collected_at", "latest_bookmaker_update", "last_update", "timestamp")
    )
    has_open = any(
        _present(row.get(column))
        for column in ("odds_home_open", "odds_draw_open", "odds_away_open")
    ) or bool(row.get("is_opening"))
    has_close = any(
        _present(row.get(column))
        for column in ("odds_home_close", "odds_draw_close", "odds_away_close")
    ) or bool(row.get("is_closing"))
    source = normalize_text(row.get("source")).replace(" ", "_")
    manual = source in {"local_csv", "local_xlsx", "manual"}

    if bookmaker in SHARP_BOOKMAKERS and has_timestamp and has_open and has_close:
        return 1.0
    if bool(row.get("multiple_bookmakers_available")) and has_timestamp:
        return 0.8
    if has_timestamp:
        return 0.6
    if manual:
        return 0.2
    return 0.4


def add_source_quality_scores(frame: pd.DataFrame) -> pd.DataFrame:
    """Return a copy with source_quality_score populated."""

    output = frame.copy()
    if output.empty:
        output["source_quality_score"] = pd.Series(dtype=float)
        return output
    output["source_quality_score"] = [
        source_quality_score(row) for row in output.to_dict("records")
    ]
    return output


def _present(value: Any) -> bool:
    if value is None:
        return False
    try:
        return not bool(pd.isna(value))
    except TypeError:
        return True
