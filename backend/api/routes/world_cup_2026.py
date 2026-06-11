"""World Cup 2026 data routes for frontend consumption."""

from __future__ import annotations

from typing import Any

import pandas as pd
from fastapi import APIRouter, HTTPException

from backend.services.ranking_service import get_model_rankings
from backend.services.simulation_service import (
    get_world_cup_2026_bracket_slots,
    get_world_cup_2026_group_matches,
)
from backend.services.wc2026_results_service import get_wc2026_results
from src.fifa_ranking import normalize_team_name_for_fifa_merge
from src.wc2026_official_data import (
    OFFICIAL_GROUPS_PATH,
    apply_team_aliases,
    load_official_groups,
    validate_official_groups,
)

router = APIRouter(tags=["world-cup-2026"])

DISPLAY_NAME_FIXES = {
    "TÃ¼rkiye": "Türkiye",
    "CuraÃ§ao": "Curaçao",
    "CÃ´te d'Ivoire": "Côte d'Ivoire",
}


@router.get("/world-cup-2026/official-groups")
@router.get("/data/official-groups")
def official_world_cup_2026_groups() -> dict[str, Any]:
    """Return official WC2026 groups enriched with available rating fields."""
    try:
        groups_df = apply_team_aliases(load_official_groups(), "team_name")
    except FileNotFoundError as error:
        raise HTTPException(status_code=500, detail=str(error)) from error

    validation = validate_official_groups(load_official_groups())
    ratings_df = pd.DataFrame(get_model_rankings(limit=500, eligible_only=False))
    ratings_lookup = _build_ratings_lookup(ratings_df)

    flat_teams: list[dict[str, Any]] = []
    grouped: list[dict[str, Any]] = []
    for group_name, group_df in groups_df.sort_values(["group_name", "seed"]).groupby("group_name"):
        teams: list[dict[str, Any]] = []
        for row in group_df.itertuples(index=False):
            rating = _match_rating(ratings_lookup, row.canonical_team_name, row.original_team_name)
            display_name = _display_name(row.original_team_name)
            team_payload = {
                "group_name": group_name,
                "group_label": _group_label(group_name),
                "draw_position": int(row.draw_position),
                "seed": int(row.seed),
                "team_name": display_name,
                "canonical_team_name": row.canonical_team_name,
                "original_team_name": row.original_team_name,
                "confederation": row.confederation,
                "is_host": _as_bool(row.is_host),
                "fifa_rank": rating.get("fifa_rank"),
                "fifa_points": rating.get("fifa_points"),
                "elo_rating": rating.get("elo_rating"),
                "elo_rank": rating.get("elo_rank"),
                "model_score_v3": rating.get("model_score_v3"),
                "model_score_v2": rating.get("model_score_v2"),
                "ranking_score": rating.get("ranking_score"),
                "model_score_v3_status": rating.get("model_score_v3_status"),
            }
            teams.append(team_payload)
            flat_teams.append(team_payload)
        grouped.append(
            {
                "group_name": group_name,
                "group_label": _group_label(group_name),
                "teams": teams,
            }
        )

    return {
        "groups": grouped,
        "teams": flat_teams,
        "validation": validation,
        "source_file": str(OFFICIAL_GROUPS_PATH.as_posix()),
    }


@router.get("/world-cup-2026/group-matches")
def official_world_cup_2026_group_matches() -> dict[str, Any]:
    """Return all 72 group-stage matches before simulation."""
    return {
        "matches": get_world_cup_2026_group_matches(),
        "count": 72,
        "disclaimer": "Group matches are generated from official group data; no fixture dates are invented.",
    }


@router.get("/world-cup-2026/results")
@router.get("/wc2026/results")
def official_world_cup_2026_results() -> dict[str, Any]:
    """Return WC2026 results when available and pending fixtures otherwise."""
    return get_wc2026_results()


@router.get("/world-cup-2026/bracket-slots")
def official_world_cup_2026_bracket_slots() -> dict[str, Any]:
    """Return local bracket slot config."""
    return get_world_cup_2026_bracket_slots()


def _build_ratings_lookup(ratings_df: pd.DataFrame) -> dict[str, dict[str, Any]]:
    lookup: dict[str, dict[str, Any]] = {}
    if ratings_df.empty:
        return lookup
    for record in ratings_df.where(pd.notna(ratings_df), None).to_dict("records"):
        for key_name in ("model_team_name", "team_name", "fifa_team_name"):
            key = normalize_team_name_for_fifa_merge(record.get(key_name))
            if key and key not in lookup:
                lookup[key] = record
    return lookup


def _match_rating(
    ratings_lookup: dict[str, dict[str, Any]],
    canonical_name: object,
    original_name: object,
) -> dict[str, Any]:
    for value in (canonical_name, original_name, _display_name(original_name)):
        key = normalize_team_name_for_fifa_merge(value)
        if key in ratings_lookup:
            return ratings_lookup[key]
    return {}


def _display_name(value: object) -> str:
    name = "" if value is None else str(value)
    return DISPLAY_NAME_FIXES.get(name, name)


def _group_label(group_name: object) -> str:
    text = "" if group_name is None else str(group_name)
    if text.startswith("Group "):
        return "Grupo " + text.replace("Group ", "")
    return text


def _as_bool(value: object) -> bool:
    return str(value).strip().lower() in {"true", "1", "yes", "si", "sí"}
