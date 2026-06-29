"""Conservative club-team detection for World Cup odds imports."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd

from src.odds.normalization import normalize_team_name, normalize_text
from src.odds.team_mapping import load_team_aliases


CLUB_EXACT_MARKERS = {
    "real madrid",
    "barcelona",
    "bayern munich",
    "arsenal",
    "chelsea",
    "liverpool",
    "manchester city",
    "manchester united",
    "paris saint germain",
    "psg",
    "inter",
    "inter milan",
    "ac milan",
    "milan",
    "juventus",
    "dortmund",
    "borussia dortmund",
    "tottenham",
    "tottenham hotspur",
}

CLUB_TOKEN_MARKERS = {
    "fc",
    "cf",
    "afc",
    "sc",
}

CLUB_PHRASE_MARKERS = {
    " football club",
    " futbol club",
    " club de futbol",
    " city",
    " united",
}

NATIONAL_WHITELIST = {
    "united states",
    "united arab emirates",
    "trinidad and tobago",
    "bosnia and herzegovina",
    "south korea",
    "north korea",
    "north macedonia",
    "cote d ivoire",
    "dr congo",
}


def load_national_whitelist(path: str | Path | None = None) -> set[str]:
    """Load alias keys and targets as national-team whitelist tokens."""

    whitelist = set(NATIONAL_WHITELIST)
    if path is None:
        return whitelist
    aliases = load_team_aliases(path)
    for key, value in aliases.items():
        whitelist.add(normalize_team_name(key))
        whitelist.add(normalize_team_name(value))
    return {item for item in whitelist if item}


def detect_possible_club_team(
    team_name: Any,
    *,
    national_whitelist: set[str] | None = None,
) -> tuple[bool, str]:
    """Return possible_club and a reason for audit."""

    normalized = normalize_team_name(team_name)
    if not normalized:
        return False, ""
    whitelist = national_whitelist or NATIONAL_WHITELIST
    if normalized in whitelist:
        return False, ""
    if normalized in CLUB_EXACT_MARKERS:
        return True, "club_exact_marker"
    tokens = set(normalized.split())
    if tokens.intersection(CLUB_TOKEN_MARKERS):
        return True, "club_token_marker"
    padded = f" {normalized} "
    if any(marker in padded for marker in CLUB_PHRASE_MARKERS):
        return True, "club_phrase_marker"
    if normalize_text(team_name).endswith(" fc"):
        return True, "club_suffix_fc"
    return False, ""


def add_club_detection_columns(
    frame: pd.DataFrame,
    *,
    aliases_path: str | Path | None = None,
    competition_scope: str = "international",
) -> pd.DataFrame:
    """Add possible_club/excluded_reason/needs_review fields."""

    output = frame.copy()
    if output.empty:
        output["possible_club"] = pd.Series(dtype=bool)
        output["excluded_reason"] = pd.Series(dtype=str)
        output["needs_review"] = pd.Series(dtype=bool)
        return output
    whitelist = load_national_whitelist(aliases_path)
    possible_values = []
    reasons = []
    for row in output.to_dict("records"):
        checks = [
            detect_possible_club_team(row.get("home_team_raw") or row.get("home_team"), national_whitelist=whitelist),
            detect_possible_club_team(row.get("away_team_raw") or row.get("away_team"), national_whitelist=whitelist),
        ]
        possible = any(item[0] for item in checks)
        reason = ";".join(item[1] for item in checks if item[1])
        possible_values.append(possible)
        reasons.append(reason)
    output["possible_club"] = possible_values
    output["excluded_reason"] = [
        "possible_club_excluded_in_international_scope"
        if possible and competition_scope != "all"
        else ""
        for possible in possible_values
    ]
    existing_review = (
        output["needs_review"].astype(str).str.casefold().isin({"1", "true", "yes", "y"})
        if "needs_review" in output.columns
        else pd.Series([False] * len(output), index=output.index)
    )
    output["needs_review"] = existing_review | pd.Series(possible_values, index=output.index)
    output["possible_club_reason"] = reasons
    return output


def exclude_possible_club_rows(
    frame: pd.DataFrame,
    *,
    competition_scope: str,
) -> tuple[pd.DataFrame, list[dict[str, Any]]]:
    """Exclude possible clubs unless scope=all."""

    if frame.empty or competition_scope == "all" or "possible_club" not in frame.columns:
        return frame.copy(), []
    mask = frame["possible_club"].astype(bool)
    if not bool(mask.any()):
        return frame.copy(), []
    return (
        frame[~mask].copy(),
        [
            {
                "warning": "possible_club_rows_excluded",
                "competition_scope": competition_scope,
                "rows": int(mask.sum()),
            }
        ],
    )
