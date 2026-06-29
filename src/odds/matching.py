"""Odds normalization and deterministic match joining."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd

from src.odds.implied_probabilities import implied_probabilities, overround
from src.odds.no_vig import multiplicative_no_vig, power_no_vig, shin_no_vig
from src.odds.normalization import normalize_team_name, result_1x2
from src.odds.schemas import KNOWN_1X2_PREFIXES, NON_BOOKMAKER_PREFIXES, OddsColumnSet
from src.odds.team_mapping import canonicalize_team, fuzzy_candidates


def detect_1x2_column_sets(columns: list[str]) -> list[OddsColumnSet]:
    """Detect all 1X2 odds triplets present in a football-data-style CSV."""
    column_set = set(columns)
    detected: list[OddsColumnSet] = []
    for column in columns:
        if not column.endswith("H"):
            continue
        prefix = column[:-1]
        if not prefix or prefix in NON_BOOKMAKER_PREFIXES:
            continue
        draw_column = f"{prefix}D"
        away_column = f"{prefix}A"
        if draw_column not in column_set or away_column not in column_set:
            continue
        metadata = KNOWN_1X2_PREFIXES.get(prefix, {})
        detected.append(
            OddsColumnSet(
                prefix=prefix,
                bookmaker=str(metadata.get("bookmaker") or prefix.casefold()),
                odds_type=str(metadata.get("odds_type") or "bookmaker"),
                home_column=column,
                draw_column=draw_column,
                away_column=away_column,
                is_opening=bool(metadata.get("is_opening", False)),
                is_closing=bool(metadata.get("is_closing", False)),
                odds_timestamp_type=str(
                    metadata.get("odds_timestamp_type") or "snapshot"
                ),
            )
        )
    return detected


def football_data_to_long_odds(
    frame: pd.DataFrame,
    *,
    source_file: str,
    league: str | None = None,
    season: str | None = None,
    aliases: dict[str, str] | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Normalize a football-data CSV to one row per match/bookmaker/1X2 set."""
    rows: list[dict[str, Any]] = []
    warnings: list[dict[str, Any]] = []
    odds_sets = detect_1x2_column_sets(list(frame.columns))
    if not odds_sets:
        warnings.append(
            {
                "source_file": source_file,
                "warning": "no_1x2_odds_columns_detected",
            }
        )
        return pd.DataFrame(rows), pd.DataFrame(warnings)

    for row_index, row in frame.iterrows():
        match_date = _parse_match_date(row.get("Date"))
        home_raw = str(row.get("HomeTeam") or "")
        away_raw = str(row.get("AwayTeam") or "")
        home_norm = canonicalize_team(home_raw, aliases)
        away_norm = canonicalize_team(away_raw, aliases)
        home_goals = row.get("FTHG")
        away_goals = row.get("FTAG")
        result = result_1x2(home_goals, away_goals)
        row_league = str(row.get("Div") or league or "")
        for odds_set in odds_sets:
            try:
                odds_home = float(row.get(odds_set.home_column))
                odds_draw = float(row.get(odds_set.draw_column))
                odds_away = float(row.get(odds_set.away_column))
                prices = (odds_home, odds_draw, odds_away)
                raw_home, raw_draw, raw_away = implied_probabilities(prices)
                mult = multiplicative_no_vig(prices)
                shin = shin_no_vig(prices)
                power = power_no_vig(prices)
            except (TypeError, ValueError) as error:
                warnings.append(
                    {
                        "source_file": source_file,
                        "row_index": int(row_index),
                        "home_team_raw": home_raw,
                        "away_team_raw": away_raw,
                        "bookmaker": odds_set.bookmaker,
                        "odds_type": odds_set.odds_type,
                        "warning": "invalid_odds_excluded",
                        "detail": str(error),
                    }
                )
                continue
            rows.append(
                {
                    "source": "football-data.co.uk",
                    "league": row_league,
                    "season": str(season or ""),
                    "match_date": match_date,
                    "home_team_raw": home_raw,
                    "away_team_raw": away_raw,
                    "home_team_norm": home_norm,
                    "away_team_norm": away_norm,
                    "bookmaker": odds_set.bookmaker,
                    "odds_type": odds_set.odds_type,
                    "odds_home": odds_home,
                    "odds_draw": odds_draw,
                    "odds_away": odds_away,
                    "is_opening": odds_set.is_opening,
                    "is_closing": odds_set.is_closing,
                    "odds_timestamp_type": odds_set.odds_timestamp_type,
                    "result_home_goals": _nullable_int(home_goals),
                    "result_away_goals": _nullable_int(away_goals),
                    "result_1x2": result,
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
                    "novig_warning": "; ".join(
                        warning
                        for warning in (shin.warning, power.warning)
                        if warning
                    ),
                    "source_file": source_file,
                }
            )
    return pd.DataFrame(rows), pd.DataFrame(warnings)


def join_odds_to_feature_store(
    odds: pd.DataFrame,
    feature_store: pd.DataFrame,
    *,
    aliases: dict[str, str] | None = None,
    date_tolerance_days: int = 2,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Join normalized odds to a feature store using date and team names."""
    if odds.empty:
        return odds.copy(), pd.DataFrame(), pd.DataFrame(), pd.DataFrame()
    matches = _prepare_feature_store(feature_store, aliases or {})
    output_rows: list[dict[str, Any]] = []
    audit_rows: list[dict[str, Any]] = []
    ambiguous_rows: list[dict[str, Any]] = []
    unmatched_rows: list[dict[str, Any]] = []
    tolerance = pd.Timedelta(days=int(date_tolerance_days))

    for row in odds.to_dict("records"):
        date = pd.to_datetime(row.get("match_date"), errors="coerce")
        home_norm = str(row.get("home_team_norm") or "")
        away_norm = str(row.get("away_team_norm") or "")
        candidates = matches[
            (matches["home_team_norm"] == home_norm)
            & (matches["away_team_norm"] == away_norm)
        ].copy()
        if not pd.isna(date):
            candidates = candidates[
                (candidates["match_date_parsed"] - date).abs() <= tolerance
            ].copy()
        base_audit = {
            "source_file": row.get("source_file"),
            "league": row.get("league"),
            "season": row.get("season"),
            "match_date": row.get("match_date"),
            "home_team_norm": home_norm,
            "away_team_norm": away_norm,
            "bookmaker": row.get("bookmaker"),
            "odds_type": row.get("odds_type"),
        }
        if candidates.empty:
            output_rows.append({**row, "match_id": pd.NA, "join_status": "unmatched"})
            unmatched_rows.append(
                {
                    **base_audit,
                    "status": "unmatched",
                    "home_candidates": _candidate_text(
                        fuzzy_candidates(home_norm, matches["home_team_norm"].unique())
                    ),
                    "away_candidates": _candidate_text(
                        fuzzy_candidates(away_norm, matches["away_team_norm"].unique())
                    ),
                }
            )
            audit_rows.append({**base_audit, "join_status": "unmatched", "n_candidates": 0})
            continue
        if len(candidates) > 1:
            output_rows.append({**row, "match_id": pd.NA, "join_status": "ambiguous"})
            for candidate in candidates.to_dict("records"):
                ambiguous_rows.append(
                    {
                        **base_audit,
                        "candidate_match_id": candidate.get("match_id"),
                        "candidate_match_date": candidate.get("match_date"),
                        "candidate_home_team": candidate.get("home_team"),
                        "candidate_away_team": candidate.get("away_team"),
                    }
                )
            audit_rows.append(
                {**base_audit, "join_status": "ambiguous", "n_candidates": len(candidates)}
            )
            continue
        candidate = candidates.iloc[0].to_dict()
        output_rows.append(
            {
                **row,
                "match_id": candidate.get("match_id"),
                "home_team": candidate.get("home_team"),
                "away_team": candidate.get("away_team"),
                "feature_store_match_date": candidate.get("match_date"),
                "join_status": "matched",
            }
        )
        audit_rows.append({**base_audit, "join_status": "matched", "n_candidates": 1})

    return (
        pd.DataFrame(output_rows),
        pd.DataFrame(audit_rows),
        pd.DataFrame(ambiguous_rows),
        pd.DataFrame(unmatched_rows),
    )


def infer_league_season_from_path(path: str | Path) -> tuple[str, str]:
    """Infer league and season labels from a downloaded football-data filename."""
    stem = Path(path).stem
    parts = stem.replace("-", "_").split("_")
    if len(parts) >= 2:
        return parts[0], parts[1]
    return "", ""


def _prepare_feature_store(
    feature_store: pd.DataFrame,
    aliases: dict[str, str],
) -> pd.DataFrame:
    frame = feature_store.copy()
    if "match_id" not in frame.columns:
        frame["match_id"] = range(1, len(frame) + 1)
    frame["match_date_parsed"] = pd.to_datetime(frame["match_date"], errors="coerce")
    frame["home_team_norm"] = frame["home_team"].map(lambda value: canonicalize_team(str(value), aliases))
    frame["away_team_norm"] = frame["away_team"].map(lambda value: canonicalize_team(str(value), aliases))
    return frame


def _parse_match_date(value: Any) -> str | None:
    date = pd.to_datetime(value, errors="coerce", dayfirst=True)
    if pd.isna(date):
        date = pd.to_datetime(value, errors="coerce")
    if pd.isna(date):
        return None
    return date.date().isoformat()


def _nullable_int(value: Any) -> int | None:
    try:
        if pd.isna(value):
            return None
        return int(float(value))
    except (TypeError, ValueError):
        return None


def _candidate_text(candidates: list[dict[str, object]]) -> str:
    return "; ".join(
        f"{item['candidate_team_norm']}:{item['score']}" for item in candidates
    )
