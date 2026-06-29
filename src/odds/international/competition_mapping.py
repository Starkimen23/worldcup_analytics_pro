"""Competition scope mapping for international and World Cup odds."""

from __future__ import annotations

from typing import Any

import pandas as pd

from src.odds.international.club_detection import detect_possible_club_team
from src.odds.normalization import normalize_text


COMPETITION_TYPES = (
    "fifa_world_cup",
    "world_cup_qualifier",
    "continental_championship",
    "nations_league",
    "friendly",
    "other_international",
    "domestic_league",
    "unknown",
)

INTERNATIONAL_TYPES = {
    "fifa_world_cup",
    "world_cup_qualifier",
    "continental_championship",
    "nations_league",
    "friendly",
    "other_international",
}

WORLD_CUP_TYPES = {"fifa_world_cup"}

DOMESTIC_MARKERS = {
    "premier league",
    "championship",
    "la liga",
    "bundesliga",
    "serie a",
    "ligue 1",
    "eredivisie",
    "primeira liga",
    "mls",
    "liga mx",
    "domestic league",
    "football data",
    "football data co uk",
}

CONTINENTAL_MARKERS = {
    "copa america",
    "euro",
    "uefa european championship",
    "gold cup",
    "asian cup",
    "afcon",
    "africa cup of nations",
    "concacaf championship",
    "caf africa cup",
}

CLUB_TEAM_MARKERS = {
    "manchester city",
    "manchester united",
    "chelsea",
    "arsenal",
    "liverpool",
    "tottenham",
    "real madrid",
    "barcelona",
    "bayern munich",
    "paris saint germain",
    "inter milan",
    "ac milan",
    "juventus",
    "dortmund",
}


def infer_competition_type(
    competition: Any,
    *,
    sport_key: Any = None,
    league_name: Any = None,
    explicit_type: Any = None,
) -> str:
    """Infer the canonical competition_type from source metadata."""

    explicit = normalize_text(explicit_type).replace(" ", "_")
    if explicit in COMPETITION_TYPES:
        return explicit
    text = " ".join(
        item
        for item in (
            normalize_text(competition),
            normalize_text(league_name),
            normalize_text(sport_key),
        )
        if item
    )
    if not text:
        return "unknown"
    if "world cup" in text and any(token in text for token in ("qual", "qualification")):
        return "world_cup_qualifier"
    if "fifa world cup" in text or text in {"world cup", "soccer international world cup"}:
        return "fifa_world_cup"
    if "nations league" in text:
        return "nations_league"
    if "friendly" in text or "friendlies" in text:
        return "friendly"
    if any(marker in text for marker in CONTINENTAL_MARKERS):
        return "continental_championship"
    if any(marker in text for marker in DOMESTIC_MARKERS):
        return "domestic_league"
    if "soccer" in text and any(
        marker in text for marker in ("international", "fifa", "uefa", "concacaf", "conmebol", "afc", "caf")
    ):
        return "other_international"
    return "unknown"


def competition_scope_allows(competition_type: Any, scope: str) -> bool:
    """Return whether a row should be included for the requested scope."""

    normalized_type = normalize_text(competition_type).replace(" ", "_") or "unknown"
    normalized_scope = normalize_text(scope)
    if normalized_scope == "all":
        return True
    if normalized_scope == "worldcup":
        return normalized_type in WORLD_CUP_TYPES
    if normalized_scope == "international":
        return normalized_type in INTERNATIONAL_TYPES
    raise ValueError(f"Unsupported competition scope: {scope}")


def filter_by_competition_scope(
    frame: pd.DataFrame,
    *,
    scope: str,
    fail_on_domestic: bool = False,
) -> tuple[pd.DataFrame, list[dict[str, Any]]]:
    """Filter rows by scope and return audit warnings."""

    if frame.empty:
        return frame.copy(), []
    output = frame.copy()
    if "competition_type" not in output.columns:
        output["competition_type"] = ""
    output["competition_type"] = [
        infer_competition_type(
            row.get("competition"),
            sport_key=row.get("sport_key"),
            league_name=row.get("league_name"),
            explicit_type=row.get("competition_type"),
        )
        for row in output.to_dict("records")
    ]
    domestic_mask = output["competition_type"].astype(str).eq("domestic_league")
    warnings: list[dict[str, Any]] = []
    if scope != "all" and bool(domestic_mask.any()):
        warning = {
            "warning": "domestic_rows_excluded",
            "competition_scope": scope,
            "rows": int(domestic_mask.sum()),
        }
        warnings.append(warning)
        if fail_on_domestic:
            raise ValueError(
                "Domestic league odds appeared in international/worldcup scope."
            )
    allowed = output["competition_type"].map(
        lambda value: competition_scope_allows(value, scope)
    )
    excluded = output[~allowed]
    if not excluded.empty:
        warnings.append(
            {
                "warning": "rows_excluded_by_competition_scope",
                "competition_scope": scope,
                "rows": int(len(excluded)),
            }
        )
    return output[allowed].copy(), warnings


def row_has_club_team(row: dict[str, Any]) -> bool:
    """Conservative club-team detector for international safety checks."""

    return any(
        detect_possible_club_team(row.get(column))[0]
        for column in ("home_team_raw", "away_team_raw", "home_team_norm", "away_team_norm")
    )


def exclude_club_rows(
    frame: pd.DataFrame,
    *,
    scope: str,
) -> tuple[pd.DataFrame, list[dict[str, Any]]]:
    """Exclude obvious club rows unless all scope is explicitly requested."""

    if frame.empty or scope == "all":
        return frame.copy(), []
    mask = pd.Series(
        [row_has_club_team(row) for row in frame.to_dict("records")],
        index=frame.index,
    )
    if not bool(mask.any()):
        return frame.copy(), []
    return (
        frame[~mask].copy(),
        [
            {
                "warning": "club_team_rows_excluded",
                "competition_scope": scope,
                "rows": int(mask.sum()),
            }
        ],
    )
