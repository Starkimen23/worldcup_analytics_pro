"""Flexible local CSV adapter for manually exported international odds."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd

from src.odds.international.source_contracts import (
    canonical_market,
    clean_bookmaker,
    clean_source_file,
    csv_export_files,
    parse_decimal,
    validate_normalized_source_frame,
)


COLUMN_ALIASES: dict[str, tuple[str, ...]] = {
    "source_fixture_id": ("source_fixture_id", "fixture_id", "match_id", "id"),
    "match_date": ("match_date", "date", "fixture_date", "game_date"),
    "kickoff_utc": ("kickoff_utc", "kickoff", "commence_time", "starting_at", "start_time"),
    "competition": ("competition", "tournament", "league", "league_name", "sport_title"),
    "competition_type": ("competition_type", "scope_type"),
    "season": ("season", "season_id", "year"),
    "tournament_stage": ("tournament_stage", "stage", "round"),
    "group_name": ("group_name", "group"),
    "home_team_raw": ("home_team", "home_team_raw", "home", "team_home", "localteam"),
    "away_team_raw": ("away_team", "away_team_raw", "away", "team_away", "visitorteam"),
    "neutral": ("neutral", "is_neutral"),
    "venue": ("venue", "stadium"),
    "city": ("city",),
    "country": ("country",),
    "bookmaker": ("bookmaker", "bookmaker_name", "sportsbook"),
    "market": ("market", "market_key", "bet_type"),
    "odds_type": ("odds_type", "price_type"),
    "odds_home": ("odds_home", "home_odds", "home_price", "price_home", "1"),
    "odds_draw": ("odds_draw", "draw_odds", "draw_price", "price_draw", "x"),
    "odds_away": ("odds_away", "away_odds", "away_price", "price_away", "2"),
    "odds_home_open": ("odds_home_open", "home_open", "odds_home_opening"),
    "odds_draw_open": ("odds_draw_open", "draw_open", "odds_draw_opening"),
    "odds_away_open": ("odds_away_open", "away_open", "odds_away_opening"),
    "odds_home_close": ("odds_home_close", "home_close", "odds_home_closing"),
    "odds_draw_close": ("odds_draw_close", "draw_close", "odds_draw_closing"),
    "odds_away_close": ("odds_away_close", "away_close", "odds_away_closing"),
    "collected_at": ("collected_at", "timestamp", "last_update", "updated_at"),
    "source": ("source",),
    "is_opening": ("is_opening", "opening"),
    "is_closing": ("is_closing", "closing"),
    "is_live": ("is_live", "live"),
    "result_1x2": ("result_1x2", "result", "y_true"),
    "result_home_goals": ("result_home_goals", "home_score", "home_goals"),
    "result_away_goals": ("result_away_goals", "away_score", "away_goals"),
}

ODDS_COLUMNS = {
    "odds_home",
    "odds_draw",
    "odds_away",
    "odds_home_open",
    "odds_draw_open",
    "odds_away_open",
    "odds_home_close",
    "odds_draw_close",
    "odds_away_close",
}


def load_local_csv_exports(
    path: str | Path,
    *,
    project_root: Path | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Load all local CSV exports beneath a path."""

    frames: list[pd.DataFrame] = []
    warnings: list[dict[str, Any]] = []
    for csv_path in csv_export_files(path):
        source_file = clean_source_file(csv_path, project_root)
        try:
            frame = pd.read_csv(csv_path, low_memory=False)
        except Exception as error:
            warnings.append(
                {
                    "source": "local_csv",
                    "source_file": source_file,
                    "warning": "csv_read_failed",
                    "detail": str(error),
                }
            )
            continue
        normalized, sheet_warnings = normalize_local_frame(
            frame,
            source_file=source_file,
            default_source="local_csv",
        )
        if not normalized.empty:
            frames.append(normalized)
        warnings.extend(sheet_warnings)
    output = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()
    warnings.extend(validate_normalized_source_frame(output, source="local_csv"))
    return output, pd.DataFrame(warnings)


def normalize_local_frame(
    frame: pd.DataFrame,
    *,
    source_file: str,
    default_source: str,
) -> tuple[pd.DataFrame, list[dict[str, Any]]]:
    """Normalize one local table using flexible column aliases."""

    if frame.empty:
        return pd.DataFrame(), [
            {
                "source": default_source,
                "source_file": source_file,
                "warning": "empty_table_skipped",
            }
        ]
    column_lookup = {_norm_column(column): column for column in frame.columns}
    rows: list[dict[str, Any]] = []
    warnings: list[dict[str, Any]] = []
    missing_seen: set[str] = set()
    for row_idx, row in frame.iterrows():
        raw = row.to_dict()
        normalized: dict[str, Any] = {
            "source": _value_from_aliases(raw, column_lookup, COLUMN_ALIASES["source"])
            or default_source,
            "source_file": source_file,
        }
        for target, aliases in COLUMN_ALIASES.items():
            if target == "source":
                continue
            value = _value_from_aliases(raw, column_lookup, aliases)
            if target in ODDS_COLUMNS:
                value = parse_decimal(value)
            normalized[target] = value
        normalized["bookmaker"] = clean_bookmaker(normalized.get("bookmaker"))
        normalized["market"] = canonical_market(normalized.get("market") or "1x2")
        normalized["odds_type"] = normalized.get("odds_type") or "snapshot"
        if not normalized.get("home_team_raw") or not normalized.get("away_team_raw"):
            missing_seen.add("teams")
        if not all(
            normalized.get(column) is not None
            for column in ("odds_home", "odds_draw", "odds_away")
        ):
            missing_seen.add("1x2_odds")
        normalized["source_row"] = int(row_idx)
        rows.append(normalized)
    for missing in sorted(missing_seen):
        warnings.append(
            {
                "source": default_source,
                "source_file": source_file,
                "warning": f"missing_{missing}_in_some_rows",
            }
        )
    return pd.DataFrame(rows), warnings


def _value_from_aliases(
    row: dict[str, Any],
    column_lookup: dict[str, str],
    aliases: tuple[str, ...],
) -> Any:
    for alias in aliases:
        original = column_lookup.get(_norm_column(alias))
        if original is None:
            continue
        value = row.get(original)
        try:
            if pd.isna(value):
                continue
        except TypeError:
            pass
        if value != "":
            return value
    return None


def _norm_column(value: Any) -> str:
    return str(value or "").strip().casefold().replace(" ", "_").replace("-", "_")
