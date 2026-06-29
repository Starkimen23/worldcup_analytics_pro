"""Canonical World Cup / international odds feature-store schema."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd

from src.odds.implied_probabilities import implied_probabilities, overround
from src.odds.international.competition_mapping import infer_competition_type
from src.odds.international.source_contracts import (
    canonical_market,
    clean_bookmaker,
    first_value,
    parse_decimal,
)
from src.odds.international.source_quality import source_quality_score
from src.odds.no_vig import multiplicative_no_vig, power_no_vig, shin_no_vig
from src.odds.normalization import result_1x2
from src.odds.team_mapping import canonicalize_team, load_team_aliases


WORLD_CUP_ODDS_COLUMNS = [
    "source",
    "source_fixture_id",
    "internal_match_id",
    "match_date",
    "kickoff_utc",
    "competition",
    "competition_type",
    "season",
    "tournament_stage",
    "group_name",
    "home_team_raw",
    "away_team_raw",
    "home_team_norm",
    "away_team_norm",
    "neutral",
    "venue",
    "city",
    "country",
    "bookmaker",
    "market",
    "odds_type",
    "odds_home",
    "odds_draw",
    "odds_away",
    "odds_home_open",
    "odds_draw_open",
    "odds_away_open",
    "odds_home_close",
    "odds_draw_close",
    "odds_away_close",
    "collected_at",
    "is_opening",
    "is_closing",
    "is_live",
    "p_home_raw",
    "p_draw_raw",
    "p_away_raw",
    "overround",
    "p_home_novig_mult",
    "p_draw_novig_mult",
    "p_away_novig_mult",
    "p_home_novig_shin",
    "p_draw_novig_shin",
    "p_away_novig_shin",
    "p_home_novig_power",
    "p_draw_novig_power",
    "p_away_novig_power",
    "result_1x2",
    "result_home_goals",
    "result_away_goals",
    "possible_club",
    "excluded_reason",
    "needs_review",
    "diagnostic_only_reason",
    "source_quality_score",
    "created_at",
]

MATCH_AUDIT_COLUMNS = [
    "matched_method",
    "date_delta_hours",
    "swapped_teams",
    "confidence_score",
    "needs_manual_review",
    "source_file",
    "external_home_team_raw",
    "external_away_team_raw",
]


def empty_worldcup_odds_frame() -> pd.DataFrame:
    """Return an empty canonical feature-store frame."""

    return pd.DataFrame(columns=WORLD_CUP_ODDS_COLUMNS + MATCH_AUDIT_COLUMNS)


def canonicalize_worldcup_odds(
    frame: pd.DataFrame,
    *,
    aliases: dict[str, str] | str | Path | None = None,
    created_at: str | None = None,
) -> pd.DataFrame:
    """Normalize adapter output into the P2A-WC canonical schema."""

    alias_map = _alias_map(aliases)
    if frame.empty:
        return empty_worldcup_odds_frame()
    timestamp = created_at or datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    rows = [
        _canonical_row(row, aliases=alias_map, created_at=timestamp)
        for row in frame.to_dict("records")
    ]
    output = pd.DataFrame(rows)
    return order_worldcup_columns(output)


def order_worldcup_columns(frame: pd.DataFrame) -> pd.DataFrame:
    """Return columns in canonical order with extras preserved at the end."""

    output = frame.copy()
    for column in WORLD_CUP_ODDS_COLUMNS + MATCH_AUDIT_COLUMNS:
        if column not in output.columns:
            output[column] = pd.NA
    ordered = WORLD_CUP_ODDS_COLUMNS + MATCH_AUDIT_COLUMNS
    extras = [column for column in output.columns if column not in ordered]
    return output[ordered + extras]


def _canonical_row(
    row: dict[str, Any],
    *,
    aliases: dict[str, str],
    created_at: str,
) -> dict[str, Any]:
    source = str(first_value(row, ("source",), "unknown") or "unknown")
    kickoff = first_value(
        row,
        (
            "kickoff_utc",
            "commence_time",
            "starting_at",
            "start_time",
            "timestamp",
        ),
    )
    match_date = first_value(row, ("match_date", "date"), None)
    kickoff_utc = _iso_datetime(kickoff)
    match_date_iso = _iso_date(match_date) or _iso_date(kickoff)
    competition = first_value(
        row,
        ("competition", "league_name", "league", "sport_title", "sport_key"),
        "",
    )
    competition_type = infer_competition_type(
        competition,
        sport_key=row.get("sport_key"),
        league_name=row.get("league_name"),
        explicit_type=row.get("competition_type"),
    )
    home_raw = str(
        first_value(row, ("home_team_raw", "home_team", "home", "home_name"), "") or ""
    )
    away_raw = str(
        first_value(row, ("away_team_raw", "away_team", "away", "away_name"), "") or ""
    )
    odds_home = _odds_value(row, "home")
    odds_draw = _odds_value(row, "draw")
    odds_away = _odds_value(row, "away")
    odds_home_open = _odds_value(row, "home", suffix="open")
    odds_draw_open = _odds_value(row, "draw", suffix="open")
    odds_away_open = _odds_value(row, "away", suffix="open")
    odds_home_close = _odds_value(row, "home", suffix="close")
    odds_draw_close = _odds_value(row, "draw", suffix="close")
    odds_away_close = _odds_value(row, "away", suffix="close")
    market = canonical_market(first_value(row, ("market", "market_key"), "1x2"))
    probs = _probability_block((odds_home, odds_draw, odds_away), market=market)
    home_goals = first_value(row, ("result_home_goals", "home_score", "home_goals"))
    away_goals = first_value(row, ("result_away_goals", "away_score", "away_goals"))
    result = first_value(row, ("result_1x2", "y_true"), None) or result_1x2(
        home_goals,
        away_goals,
    )
    base = {
        "source": source,
        "source_fixture_id": first_value(
            row,
            ("source_fixture_id", "fixture_id", "match_id_external", "id"),
            "",
        ),
        "internal_match_id": first_value(row, ("internal_match_id", "match_id"), pd.NA),
        "match_date": match_date_iso,
        "kickoff_utc": kickoff_utc,
        "competition": competition,
        "competition_type": competition_type,
        "season": first_value(row, ("season", "season_id"), ""),
        "tournament_stage": first_value(row, ("tournament_stage", "stage", "round"), ""),
        "group_name": first_value(row, ("group_name", "group"), ""),
        "home_team_raw": home_raw,
        "away_team_raw": away_raw,
        "home_team_norm": first_value(row, ("home_team_norm",), None)
        or canonicalize_team(home_raw, aliases),
        "away_team_norm": first_value(row, ("away_team_norm",), None)
        or canonicalize_team(away_raw, aliases),
        "neutral": _bool_value(first_value(row, ("neutral",), False)),
        "venue": first_value(row, ("venue", "venue_name"), ""),
        "city": first_value(row, ("city",), ""),
        "country": first_value(row, ("country",), ""),
        "bookmaker": clean_bookmaker(first_value(row, ("bookmaker", "bookmaker_name"), "")),
        "market": market,
        "odds_type": first_value(row, ("odds_type", "price_type"), "snapshot"),
        "odds_home": odds_home,
        "odds_draw": odds_draw,
        "odds_away": odds_away,
        "odds_home_open": odds_home_open,
        "odds_draw_open": odds_draw_open,
        "odds_away_open": odds_away_open,
        "odds_home_close": odds_home_close,
        "odds_draw_close": odds_draw_close,
        "odds_away_close": odds_away_close,
        "collected_at": _iso_datetime(
            first_value(
                row,
                (
                    "collected_at",
                    "latest_bookmaker_update",
                    "last_update",
                    "timestamp",
                ),
            )
        ),
        "is_opening": _bool_value(first_value(row, ("is_opening",), False)),
        "is_closing": _bool_value(first_value(row, ("is_closing",), False)),
        "is_live": _bool_value(first_value(row, ("is_live", "live"), False)),
        "result_1x2": result,
        "result_home_goals": _nullable_int(home_goals),
        "result_away_goals": _nullable_int(away_goals),
        "possible_club": _bool_value(first_value(row, ("possible_club",), False)),
        "excluded_reason": first_value(row, ("excluded_reason",), ""),
        "needs_review": _bool_value(first_value(row, ("needs_review",), False)),
        "diagnostic_only_reason": _diagnostic_reason(
            market=market,
            competition_type=competition_type,
            odds=(odds_home, odds_draw, odds_away),
        ),
        "created_at": created_at,
    }
    base.update(probs)
    base["source_quality_score"] = first_value(
        row,
        ("source_quality_score",),
        source_quality_score(base | row),
    )
    for column in MATCH_AUDIT_COLUMNS:
        if column in row:
            base[column] = row[column]
    return base


def _probability_block(
    odds: tuple[float | None, float | None, float | None],
    *,
    market: str,
) -> dict[str, Any]:
    empty = {
        "p_home_raw": pd.NA,
        "p_draw_raw": pd.NA,
        "p_away_raw": pd.NA,
        "overround": pd.NA,
        "p_home_novig_mult": pd.NA,
        "p_draw_novig_mult": pd.NA,
        "p_away_novig_mult": pd.NA,
        "p_home_novig_shin": pd.NA,
        "p_draw_novig_shin": pd.NA,
        "p_away_novig_shin": pd.NA,
        "p_home_novig_power": pd.NA,
        "p_draw_novig_power": pd.NA,
        "p_away_novig_power": pd.NA,
    }
    if market != "1x2" or any(value is None for value in odds):
        return empty
    prices = tuple(float(value) for value in odds if value is not None)
    try:
        raw_home, raw_draw, raw_away = implied_probabilities(prices)
        mult = multiplicative_no_vig(prices)
        shin = shin_no_vig(prices)
        power = power_no_vig(prices)
    except (TypeError, ValueError):
        return empty
    return {
        "p_home_raw": raw_home,
        "p_draw_raw": raw_draw,
        "p_away_raw": raw_away,
        "overround": overround(prices),
        "p_home_novig_mult": mult.probabilities[0],
        "p_draw_novig_mult": mult.probabilities[1],
        "p_away_novig_mult": mult.probabilities[2],
        "p_home_novig_shin": shin.probabilities[0],
        "p_draw_novig_shin": shin.probabilities[1],
        "p_away_novig_shin": shin.probabilities[2],
        "p_home_novig_power": power.probabilities[0],
        "p_draw_novig_power": power.probabilities[1],
        "p_away_novig_power": power.probabilities[2],
    }


def _odds_value(row: dict[str, Any], outcome: str, suffix: str | None = None) -> float | None:
    if suffix:
        names = (
            f"odds_{outcome}_{suffix}",
            f"{outcome}_{suffix}",
            f"{outcome}_price_{suffix}",
        )
        return parse_decimal(first_value(row, names))
    names = (
        f"odds_{outcome}",
        f"{outcome}_odds",
        f"{outcome}_price",
        f"price_{outcome}",
        f"odds_{outcome}_last",
        f"{outcome}_last",
        f"last_{outcome}",
    )
    if outcome == "draw":
        names = names + ("odds_x", "x_odds", "draw")
    return parse_decimal(first_value(row, names))


def _diagnostic_reason(
    *,
    market: str,
    competition_type: str,
    odds: tuple[float | None, float | None, float | None],
) -> str:
    reasons = []
    if competition_type == "domestic_league":
        reasons.append("domestic_league_not_worldcup_edge")
    if market != "1x2":
        reasons.append("market_passthrough_not_backtested")
    if any(value is None for value in odds):
        reasons.append("missing_1x2_odds")
    return ";".join(reasons)


def _iso_datetime(value: Any) -> str | None:
    if value in (None, ""):
        return None
    date = pd.to_datetime(value, errors="coerce", utc=True)
    if pd.isna(date):
        return None
    return date.isoformat()


def _iso_date(value: Any) -> str | None:
    if value in (None, ""):
        return None
    date = pd.to_datetime(value, errors="coerce", utc=True)
    if pd.isna(date):
        return None
    return date.date().isoformat()


def _bool_value(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    text = str(value).strip().casefold()
    return text in {"1", "true", "yes", "y", "live"}


def _nullable_int(value: Any) -> int | None:
    try:
        if pd.isna(value):
            return None
        return int(float(value))
    except (TypeError, ValueError):
        return None


def _alias_map(aliases: dict[str, str] | str | Path | None) -> dict[str, str]:
    if aliases is None:
        return {}
    if isinstance(aliases, dict):
        return aliases
    return load_team_aliases(aliases)
