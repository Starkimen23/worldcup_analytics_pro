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
from src.paths import LIVE_DATA_DIR
from src.wc2026_official_data import (
    OFFICIAL_GROUPS_PATH,
    apply_team_aliases,
    load_official_groups,
    validate_official_groups,
)

router = APIRouter(tags=["world-cup-2026"])

LIVE_WC2026_GROUP_STANDINGS_PATH = LIVE_DATA_DIR / "live_worldcup_group_standings.csv"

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


@router.get("/world-cup-2026/round-of-32")
def official_world_cup_2026_round_of_32() -> dict[str, Any]:
    """Return the current Round of 32 bracket from live group standings."""
    standings = _live_group_standings()
    qualified_teams, slot_lookup = _qualified_round_of_32_teams(standings)
    bracket_slots = get_world_cup_2026_bracket_slots().get("bracket_slots", [])
    round_matches = []
    for row in bracket_slots:
        if str(row.get("round_name") or row.get("round") or "") != "Round of 32":
            continue
        slot_a = str(row.get("slot_a") or "")
        slot_b = str(row.get("slot_b") or "")
        team_a = slot_lookup.get(slot_a)
        team_b = slot_lookup.get(slot_b)
        round_matches.append(
            {
                **row,
                "round_name": "Round of 32",
                "team_a": team_a.get("team_name") if team_a else None,
                "team_b": team_b.get("team_name") if team_b else None,
                "slot_a_label": _slot_label(slot_a),
                "slot_b_label": _slot_label(slot_b),
                "team_a_advance_probability": None,
                "team_b_advance_probability": None,
                "team_a_regular_win_probability": None,
                "team_b_regular_win_probability": None,
            }
        )
    validation = _validate_round_of_32_payload(qualified_teams, round_matches)
    return {
        "qualified_teams": qualified_teams,
        "round_of_32": round_matches,
        "count": len(qualified_teams),
        "validation": validation,
        "source_file": str(LIVE_WC2026_GROUP_STANDINGS_PATH.as_posix()),
        "disclaimer": (
            "Round of 32 uses current live group standings: top two from each group "
            "plus the eight best third-place teams by points, goal difference and goals for."
        ),
    }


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


def _live_group_standings() -> list[dict[str, Any]]:
    if not LIVE_WC2026_GROUP_STANDINGS_PATH.exists():
        return []
    df = pd.read_csv(LIVE_WC2026_GROUP_STANDINGS_PATH)
    if df.empty:
        return []
    numeric_columns = (
        "group_rank",
        "played",
        "wins",
        "draws",
        "losses",
        "goals_for",
        "goals_against",
        "goal_difference",
        "points",
    )
    for column in numeric_columns:
        if column in df.columns:
            df[column] = pd.to_numeric(df[column], errors="coerce").fillna(0).astype(int)
    if "team_name" in df.columns:
        df["team_name"] = df["team_name"].map(_display_name)
    return df.sort_values(["group_name", "group_rank"]).where(pd.notna(df), None).to_dict("records")


def _qualified_round_of_32_teams(standings: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], dict[str, dict[str, Any]]]:
    top_two = [
        {
            **row,
            "qualification_route": "top_2",
            "slot": f"{int(row.get('group_rank') or 0)}{_group_letter(row.get('group_name'))}",
        }
        for row in standings
        if int(row.get("group_rank") or 0) in {1, 2}
    ]
    thirds = [
        {**row, "qualification_route": "best_third"}
        for row in standings
        if int(row.get("group_rank") or 0) == 3
    ]
    thirds.sort(
        key=lambda row: (
            -int(row.get("points") or 0),
            -int(row.get("goal_difference") or 0),
            -int(row.get("goals_for") or 0),
            str(row.get("team_name") or ""),
        )
    )
    best_thirds = []
    for index, row in enumerate(thirds[:8], start=1):
        best_thirds.append({**row, "third_place_rank": index, "slot": f"3BEST{index}"})
    qualified = top_two + best_thirds
    slot_lookup = {str(row.get("slot")): row for row in qualified}
    return qualified, slot_lookup


def _validate_round_of_32_payload(
    qualified_teams: list[dict[str, Any]],
    round_matches: list[dict[str, Any]],
) -> dict[str, Any]:
    slots = [str(row.get("slot") or "") for row in qualified_teams if row.get("slot")]
    team_names = [str(row.get("team_name") or "") for row in qualified_teams if row.get("team_name")]
    duplicate_slots = sorted(_duplicates(slots))
    duplicate_teams = sorted(_duplicates(team_names))
    slots_in_matches = {
        str(value)
        for match in round_matches
        for value in (match.get("slot_a"), match.get("slot_b"))
        if value
    }
    missing_slots = sorted(slot for slot in slots if slot not in slots_in_matches)
    unresolved_match_ids = sorted(
        str(match.get("match_id") or "")
        for match in round_matches
        if not match.get("team_a") or not match.get("team_b")
    )
    expected_qualified_count = 32
    expected_match_count = 16
    return {
        "is_valid": (
            len(qualified_teams) == expected_qualified_count
            and len(round_matches) == expected_match_count
            and not duplicate_slots
            and not duplicate_teams
            and not missing_slots
            and not unresolved_match_ids
        ),
        "qualified_count": len(qualified_teams),
        "round_of_32_match_count": len(round_matches),
        "expected_qualified_count": expected_qualified_count,
        "expected_match_count": expected_match_count,
        "unresolved_match_ids": unresolved_match_ids,
        "duplicate_teams": duplicate_teams,
        "duplicate_slots": duplicate_slots,
        "missing_slots": missing_slots,
    }


def _duplicates(values: list[str]) -> set[str]:
    seen: set[str] = set()
    duplicates: set[str] = set()
    for value in values:
        if value in seen:
            duplicates.add(value)
        seen.add(value)
    return duplicates


def _group_letter(group_name: object) -> str:
    text = str(group_name or "").strip()
    if text.startswith("Group "):
        return text.replace("Group ", "")
    return text[-1:] if text else ""


def _slot_label(slot: str) -> str:
    if slot.startswith("3BEST"):
        return f"Mejor tercero #{slot.replace('3BEST', '')}"
    if len(slot) >= 2 and slot[0] in {"1", "2"}:
        place = "Ganador" if slot[0] == "1" else "Segundo"
        return f"{place} Grupo {slot[1:]}"
    return slot


def _as_bool(value: object) -> bool:
    return str(value).strip().lower() in {"true", "1", "yes", "si", "sí"}
