"""Shared schemas and constants for offline 1X2 odds research."""

from __future__ import annotations

from dataclasses import dataclass

OUTCOMES = ("home", "draw", "away")
RESULT_LABELS = ("home_win", "draw", "away_win")


@dataclass(frozen=True)
class OddsColumnSet:
    """A detected 1X2 odds column triplet in a football-data CSV."""

    prefix: str
    bookmaker: str
    odds_type: str
    home_column: str
    draw_column: str
    away_column: str
    is_opening: bool = False
    is_closing: bool = False
    odds_timestamp_type: str = "snapshot"


KNOWN_1X2_PREFIXES: dict[str, dict[str, object]] = {
    "B365": {
        "bookmaker": "bet365",
        "odds_type": "bookmaker",
        "odds_timestamp_type": "snapshot",
    },
    "BW": {
        "bookmaker": "bwin",
        "odds_type": "bookmaker",
        "odds_timestamp_type": "snapshot",
    },
    "IW": {
        "bookmaker": "interwetten",
        "odds_type": "bookmaker",
        "odds_timestamp_type": "snapshot",
    },
    "PS": {
        "bookmaker": "pinnacle",
        "odds_type": "pre_close",
        "is_opening": True,
        "odds_timestamp_type": "pre_close_or_opening",
    },
    "PSC": {
        "bookmaker": "pinnacle",
        "odds_type": "closing",
        "is_closing": True,
        "odds_timestamp_type": "closing",
    },
    "WH": {
        "bookmaker": "william_hill",
        "odds_type": "bookmaker",
        "odds_timestamp_type": "snapshot",
    },
    "VC": {
        "bookmaker": "victor_chandler",
        "odds_type": "bookmaker",
        "odds_timestamp_type": "snapshot",
    },
    "Max": {
        "bookmaker": "market_max",
        "odds_type": "market_max",
        "odds_timestamp_type": "aggregate",
    },
    "Avg": {
        "bookmaker": "market_average",
        "odds_type": "market_average",
        "odds_timestamp_type": "aggregate",
    },
}

NON_BOOKMAKER_PREFIXES = {
    "FT",
    "HT",
    "AH",
    "BbAv",
    "BbMx",
    "BbOU",
    "BbAH",
}


@dataclass(frozen=True)
class LeakageCheck:
    """Result of a leakage validation rule."""

    name: str
    passed: bool
    reason: str
