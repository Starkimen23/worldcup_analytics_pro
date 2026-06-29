"""Fixture matching for international odds against Draft Analytica matches."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd

from src.odds.normalization import normalize_text
from src.odds.team_mapping import canonicalize_team, fuzzy_candidates, load_team_aliases


ODDS_SWAP_COLUMNS = (
    ("odds_home", "odds_away"),
    ("odds_home_open", "odds_away_open"),
    ("odds_home_close", "odds_away_close"),
    ("p_home_raw", "p_away_raw"),
    ("p_home_novig_mult", "p_away_novig_mult"),
    ("p_home_novig_shin", "p_away_novig_shin"),
    ("p_home_novig_power", "p_away_novig_power"),
)


def canonicalize_national_team(
    value: Any,
    aliases: dict[str, str] | str | Path | None = None,
) -> str:
    """Normalize a national team name using deterministic aliases only."""

    return canonicalize_team(str(value or ""), _alias_map(aliases))


def match_odds_to_draft_matches(
    odds: pd.DataFrame,
    draft_matches: pd.DataFrame,
    *,
    aliases: dict[str, str] | str | Path | None = None,
    date_tolerance_hours: int = 48,
    manual_review_threshold: float = 0.82,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Match external odds rows to Draft Analytica fixtures.

    Swapped neutral-team ordering is detected and odds_home/odds_away are swapped
    to align with the internal Draft Analytica home/away orientation.
    """

    alias_map = _alias_map(aliases)
    if odds.empty:
        return odds.copy(), pd.DataFrame(), pd.DataFrame(), pd.DataFrame()
    matches = _prepare_draft_matches(draft_matches, aliases=alias_map)
    if matches.empty:
        unmatched = odds.copy()
        unmatched["status"] = "unmatched_no_draft_matches"
        return _mark_all_unmatched(odds), pd.DataFrame(), pd.DataFrame(), unmatched

    output_rows: list[dict[str, Any]] = []
    audit_rows: list[dict[str, Any]] = []
    ambiguous_rows: list[dict[str, Any]] = []
    unmatched_rows: list[dict[str, Any]] = []

    for row in odds.to_dict("records"):
        base = _base_audit(row, aliases=alias_map)
        candidates = _candidate_matches(
            row,
            matches,
            aliases=alias_map,
            date_tolerance_hours=date_tolerance_hours,
        )
        if not candidates:
            output_rows.append(
                {
                    **row,
                    "internal_match_id": pd.NA,
                    "matched_method": "unmatched",
                    "date_delta_hours": pd.NA,
                    "swapped_teams": False,
                    "confidence_score": 0.0,
                    "needs_manual_review": True,
                }
            )
            unmatched_rows.append(
                {
                    **base,
                    "status": "unmatched",
                    "home_candidates": _candidate_text(
                        fuzzy_candidates(base["home_team_norm"], matches["home_team_norm"].unique())
                    ),
                    "away_candidates": _candidate_text(
                        fuzzy_candidates(base["away_team_norm"], matches["away_team_norm"].unique())
                    ),
                }
            )
            audit_rows.append({**base, "join_status": "unmatched", "n_candidates": 0})
            continue

        candidates = sorted(
            candidates,
            key=lambda item: float(item["confidence_score"]),
            reverse=True,
        )
        top = candidates[0]
        close_candidates = [
            candidate
            for candidate in candidates
            if float(top["confidence_score"]) - float(candidate["confidence_score"]) <= 0.03
        ]
        needs_review = (
            bool(top.get("needs_manual_review"))
            or len(close_candidates) > 1
            or float(top["confidence_score"]) < manual_review_threshold
        )
        if len(close_candidates) > 1:
            for candidate in close_candidates:
                ambiguous_rows.append({**base, **_candidate_audit(candidate)})

        matched = _apply_match(row, top)
        matched["needs_manual_review"] = needs_review
        output_rows.append(matched)
        audit_rows.append(
            {
                **base,
                **_candidate_audit(top),
                "join_status": "matched_needs_review" if needs_review else "matched",
                "n_candidates": len(candidates),
            }
        )

    return (
        pd.DataFrame(output_rows),
        pd.DataFrame(audit_rows),
        pd.DataFrame(ambiguous_rows),
        pd.DataFrame(unmatched_rows),
    )


def _prepare_draft_matches(
    draft_matches: pd.DataFrame,
    *,
    aliases: dict[str, str],
) -> pd.DataFrame:
    if draft_matches.empty:
        return pd.DataFrame()
    frame = draft_matches.copy()
    if "internal_match_id" not in frame.columns:
        if "match_id" in frame.columns:
            frame["internal_match_id"] = frame["match_id"]
        else:
            frame["internal_match_id"] = range(1, len(frame) + 1)
    if "match_id" not in frame.columns:
        frame["match_id"] = frame["internal_match_id"]
    frame["match_datetime"] = [
        _row_datetime(row) for row in frame.to_dict("records")
    ]
    frame["home_team_norm"] = frame["home_team"].map(
        lambda value: canonicalize_team(str(value), aliases)
    )
    frame["away_team_norm"] = frame["away_team"].map(
        lambda value: canonicalize_team(str(value), aliases)
    )
    if "competition" not in frame.columns:
        frame["competition"] = frame.get("match_importance", "")
    if "neutral" not in frame.columns:
        frame["neutral"] = False
    return frame


def _candidate_matches(
    row: dict[str, Any],
    matches: pd.DataFrame,
    *,
    aliases: dict[str, str],
    date_tolerance_hours: int,
) -> list[dict[str, Any]]:
    home = canonicalize_team(str(row.get("home_team_norm") or row.get("home_team_raw") or ""), aliases)
    away = canonicalize_team(str(row.get("away_team_norm") or row.get("away_team_raw") or ""), aliases)
    direct = matches[
        (matches["home_team_norm"] == home) & (matches["away_team_norm"] == away)
    ].copy()
    swapped = matches[
        (matches["home_team_norm"] == away) & (matches["away_team_norm"] == home)
    ].copy()
    row_dt = _row_datetime(row)
    candidates: list[dict[str, Any]] = []
    for swapped_flag, group in ((False, direct), (True, swapped)):
        for match in group.to_dict("records"):
            delta_hours = _date_delta_hours(row_dt, match.get("match_datetime"))
            if (
                delta_hours is not None
                and delta_hours > float(date_tolerance_hours)
            ):
                continue
            candidates.append(
                {
                    **match,
                    "swapped_teams": swapped_flag,
                    "date_delta_hours": delta_hours,
                    "confidence_score": _confidence_score(
                        row,
                        match,
                        swapped=swapped_flag,
                        date_delta_hours=delta_hours,
                        date_tolerance_hours=date_tolerance_hours,
                    ),
                    "matched_method": "team_date_swapped"
                    if swapped_flag
                    else "team_date",
                    "needs_manual_review": delta_hours is None,
                }
            )
    return candidates


def _confidence_score(
    row: dict[str, Any],
    match: dict[str, Any],
    *,
    swapped: bool,
    date_delta_hours: float | None,
    date_tolerance_hours: int,
) -> float:
    score = 0.74 if not swapped else 0.70
    if date_delta_hours is None:
        score -= 0.10
    else:
        score += 0.22 * max(0.0, 1.0 - date_delta_hours / max(date_tolerance_hours, 1))
    row_comp = normalize_text(row.get("competition"))
    match_comp = normalize_text(match.get("competition"))
    if row_comp and match_comp and row_comp == match_comp:
        score += 0.04
    if _bool_value(row.get("neutral")) and _bool_value(match.get("neutral")):
        score += 0.02
    return round(min(score, 1.0), 6)


def _apply_match(row: dict[str, Any], candidate: dict[str, Any]) -> dict[str, Any]:
    matched = dict(row)
    matched["external_home_team_raw"] = row.get("home_team_raw") or row.get("home_team")
    matched["external_away_team_raw"] = row.get("away_team_raw") or row.get("away_team")
    matched["internal_match_id"] = candidate.get("internal_match_id")
    matched["match_id"] = candidate.get("internal_match_id")
    matched["match_date"] = matched.get("match_date") or _date_string(
        candidate.get("match_datetime")
    )
    matched["home_team_raw"] = candidate.get("home_team")
    matched["away_team_raw"] = candidate.get("away_team")
    matched["home_team_norm"] = candidate.get("home_team_norm")
    matched["away_team_norm"] = candidate.get("away_team_norm")
    matched["neutral"] = matched.get("neutral", candidate.get("neutral"))
    matched["matched_method"] = candidate.get("matched_method")
    matched["date_delta_hours"] = candidate.get("date_delta_hours")
    matched["swapped_teams"] = bool(candidate.get("swapped_teams"))
    matched["confidence_score"] = candidate.get("confidence_score")
    if bool(candidate.get("swapped_teams")):
        matched = _swap_odds(matched)
    return matched


def _swap_odds(row: dict[str, Any]) -> dict[str, Any]:
    output = dict(row)
    for left, right in ODDS_SWAP_COLUMNS:
        if left in output or right in output:
            output[left], output[right] = output.get(right), output.get(left)
    return output


def _mark_all_unmatched(odds: pd.DataFrame) -> pd.DataFrame:
    output = odds.copy()
    output["internal_match_id"] = pd.NA
    output["matched_method"] = "unmatched"
    output["swapped_teams"] = False
    output["confidence_score"] = 0.0
    output["needs_manual_review"] = True
    return output


def _base_audit(row: dict[str, Any], *, aliases: dict[str, str]) -> dict[str, Any]:
    home = row.get("home_team_norm") or canonicalize_team(str(row.get("home_team_raw") or ""), aliases)
    away = row.get("away_team_norm") or canonicalize_team(str(row.get("away_team_raw") or ""), aliases)
    return {
        "source": row.get("source"),
        "source_fixture_id": row.get("source_fixture_id"),
        "source_file": row.get("source_file"),
        "match_date": row.get("match_date"),
        "competition": row.get("competition"),
        "home_team_norm": home,
        "away_team_norm": away,
        "bookmaker": row.get("bookmaker"),
        "market": row.get("market"),
    }


def _candidate_audit(candidate: dict[str, Any]) -> dict[str, Any]:
    return {
        "candidate_internal_match_id": candidate.get("internal_match_id"),
        "candidate_match_date": _date_string(candidate.get("match_datetime")),
        "candidate_home_team": candidate.get("home_team"),
        "candidate_away_team": candidate.get("away_team"),
        "matched_method": candidate.get("matched_method"),
        "date_delta_hours": candidate.get("date_delta_hours"),
        "swapped_teams": candidate.get("swapped_teams"),
        "confidence_score": candidate.get("confidence_score"),
        "needs_manual_review": candidate.get("needs_manual_review"),
    }


def _row_datetime(row: dict[str, Any]) -> pd.Timestamp | None:
    value = row.get("kickoff_utc") or row.get("commence_time") or row.get("starting_at")
    if value in (None, ""):
        value = row.get("match_date") or row.get("date")
    parsed = pd.to_datetime(value, errors="coerce", utc=True)
    if pd.isna(parsed):
        return None
    return parsed


def _date_delta_hours(
    left: pd.Timestamp | None,
    right: pd.Timestamp | None,
) -> float | None:
    if left is None or right is None:
        return None
    return round(abs((left - right).total_seconds()) / 3600.0, 6)


def _date_string(value: Any) -> str | None:
    parsed = pd.to_datetime(value, errors="coerce", utc=True)
    if pd.isna(parsed):
        return None
    return parsed.date().isoformat()


def _bool_value(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    return str(value).strip().casefold() in {"1", "true", "yes", "y"}


def _candidate_text(candidates: list[dict[str, object]]) -> str:
    return "; ".join(
        f"{item['candidate_team_norm']}:{item['score']}" for item in candidates
    )


def _alias_map(aliases: dict[str, str] | str | Path | None) -> dict[str, str]:
    if aliases is None:
        return {}
    if isinstance(aliases, dict):
        return aliases
    return load_team_aliases(aliases)
