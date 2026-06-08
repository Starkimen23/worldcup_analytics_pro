"""StatsBomb Open Data ingestion for real World Cup xG and event data."""

from __future__ import annotations

import json
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pandas as pd

from src.config import DEFAULT_ENCODING
from src.data_provenance import build_provenance_record, save_provenance
from src.enrichment_features.xg_features import build_xg_features, save_xg_features
from src.paths import ENRICHMENT_DATA_DIR, STATSBOMB_EXTERNAL_DIR

BASE_URL = "https://raw.githubusercontent.com/statsbomb/open-data/master/data"
SOURCE_NAME = "StatsBomb Open Data"
SOURCE_URL = "https://github.com/statsbomb/open-data"

SHOTS_XG_PATH = ENRICHMENT_DATA_DIR / "statsbomb_shots_xg.csv"
PLAYER_XG_PATH = ENRICHMENT_DATA_DIR / "player_xg_features.csv"
PLAYER_ADVANCED_STATS_PATH = ENRICHMENT_DATA_DIR / "player_advanced_stats.csv"
OFFICIAL_SQUADS_PATH = ENRICHMENT_DATA_DIR / "official_squads_statsbomb.csv"


@dataclass(frozen=True)
class StatsBombIngestionSummary:
    competitions: int
    matches: int
    shots: int
    player_xg_rows: int
    advanced_player_rows: int
    squad_rows: int
    team_xg_rows: int
    seasons: list[str]


def ingest_statsbomb_world_cup(
    *,
    seasons: set[str] | None = None,
    max_matches: int | None = None,
    refresh: bool = False,
) -> StatsBombIngestionSummary:
    """Download and normalize men's FIFA World Cup open data."""
    STATSBOMB_EXTERNAL_DIR.mkdir(parents=True, exist_ok=True)
    ENRICHMENT_DATA_DIR.mkdir(parents=True, exist_ok=True)
    competitions = _world_cup_competitions(seasons=seasons, refresh=refresh)
    match_rows: list[dict[str, Any]] = []
    shots: list[dict[str, Any]] = []
    lineups: list[dict[str, Any]] = []
    advanced_events: list[dict[str, Any]] = []

    for competition in competitions:
        matches = _load_matches(competition, refresh=refresh)
        for match in matches:
            if max_matches is not None and len(match_rows) >= max_matches:
                break
            match_meta = _match_meta(competition, match)
            match_rows.append(match_meta)
            events = _load_json_cached(f"events/{match_meta['match_id']}.json", refresh=refresh)
            lineups_payload = _load_json_cached(f"lineups/{match_meta['match_id']}.json", refresh=refresh)
            shots.extend(_extract_shots(events, match_meta))
            advanced_events.extend(_extract_advanced_events(events, match_meta))
            lineups.extend(_extract_lineups(lineups_payload, match_meta))
        if max_matches is not None and len(match_rows) >= max_matches:
            break

    shots_df = pd.DataFrame(shots)
    lineups_df = pd.DataFrame(lineups)
    advanced_df = _build_player_advanced_stats(pd.DataFrame(advanced_events))
    player_xg_df = _build_player_xg_features(shots_df)
    team_match_xg_df = _build_team_match_xg(shots_df, pd.DataFrame(match_rows))
    team_xg_df = build_xg_features(team_match_xg_df, months_back=1200)

    _write_non_empty(shots_df, SHOTS_XG_PATH)
    _write_non_empty(player_xg_df, PLAYER_XG_PATH)
    _write_non_empty(advanced_df, PLAYER_ADVANCED_STATS_PATH)
    _write_non_empty(lineups_df, OFFICIAL_SQUADS_PATH)
    save_xg_features(team_xg_df)
    save_provenance(
        [
            build_provenance_record(
                dataset="statsbomb_shots_xg",
                source=SOURCE_NAME,
                source_detail=SOURCE_URL,
                df=shots_df,
                value_column="statsbomb_xg",
                limitations="Open data coverage is limited to competitions/seasons published by StatsBomb; attribution is required.",
            ),
            build_provenance_record(
                dataset="player_xg_features",
                source=SOURCE_NAME,
                source_detail=SOURCE_URL,
                df=player_xg_df,
                value_column="xg",
                limitations="Player xG is based on StatsBomb shot events only.",
            ),
            build_provenance_record(
                dataset="team_xg_features",
                source=SOURCE_NAME,
                source_detail=SOURCE_URL,
                df=team_xg_df,
                value_column="recent_xg_score",
                limitations="This is historical open-data xG, not live 2026 xG.",
            ),
            build_provenance_record(
                dataset="official_squads_statsbomb",
                source=SOURCE_NAME,
                source_detail=SOURCE_URL,
                df=lineups_df,
                value_column=None,
                limitations="StatsBomb lineups are match squads/lineups, not a complete federation roster release.",
            ),
        ]
    )
    return StatsBombIngestionSummary(
        competitions=len(competitions),
        matches=len(match_rows),
        shots=len(shots_df),
        player_xg_rows=len(player_xg_df),
        advanced_player_rows=len(advanced_df),
        squad_rows=len(lineups_df),
        team_xg_rows=len(team_xg_df),
        seasons=sorted({str(row["season_name"]) for row in competitions}),
    )


def _world_cup_competitions(seasons: set[str] | None, refresh: bool) -> list[dict[str, Any]]:
    competitions = _load_json_cached("competitions.json", refresh=refresh)
    rows = []
    for row in competitions:
        if row.get("competition_name") != "FIFA World Cup":
            continue
        if str(row.get("competition_gender", "")).lower() != "male":
            continue
        season_name = str(row.get("season_name", ""))
        if seasons and season_name not in seasons:
            continue
        rows.append(row)
    return rows


def _load_matches(competition: dict[str, Any], refresh: bool) -> list[dict[str, Any]]:
    path = f"matches/{competition['competition_id']}/{competition['season_id']}.json"
    return _load_json_cached(path, refresh=refresh)


def _load_json_cached(relative_path: str, refresh: bool = False) -> Any:
    cache_path = STATSBOMB_EXTERNAL_DIR / relative_path
    if cache_path.exists() and not refresh:
        return json.loads(cache_path.read_text(encoding=DEFAULT_ENCODING))
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    url = f"{BASE_URL}/{relative_path}"
    with urllib.request.urlopen(url, timeout=30) as response:
        payload = response.read().decode(DEFAULT_ENCODING)
    cache_path.write_text(payload, encoding=DEFAULT_ENCODING)
    return json.loads(payload)


def _match_meta(competition: dict[str, Any], match: dict[str, Any]) -> dict[str, Any]:
    return {
        "competition_id": competition.get("competition_id"),
        "competition_name": competition.get("competition_name"),
        "season_id": competition.get("season_id"),
        "season_name": competition.get("season_name"),
        "match_id": match.get("match_id"),
        "match_date": match.get("match_date"),
        "home_team": _nested_name(match, "home_team"),
        "away_team": _nested_name(match, "away_team"),
        "home_score": match.get("home_score"),
        "away_score": match.get("away_score"),
    }


def _extract_shots(events: list[dict[str, Any]], match_meta: dict[str, Any]) -> list[dict[str, Any]]:
    rows = []
    for event in events:
        if _nested_name(event, "type") != "Shot":
            continue
        shot = event.get("shot") or {}
        xg = shot.get("statsbomb_xg")
        if xg is None:
            continue
        rows.append(
            {
                **match_meta,
                "event_id": event.get("id"),
                "minute": event.get("minute"),
                "second": event.get("second"),
                "team_name": _nested_name(event, "team"),
                "player_id": _nested_id(event, "player"),
                "player_name": _nested_name(event, "player"),
                "position": _nested_name(event, "position"),
                "statsbomb_xg": float(xg),
                "shot_outcome": _nested_name(shot, "outcome"),
                "body_part": _nested_name(shot, "body_part"),
                "shot_type": _nested_name(shot, "type"),
                "source": SOURCE_NAME,
            }
        )
    return rows


def _extract_lineups(lineups_payload: list[dict[str, Any]], match_meta: dict[str, Any]) -> list[dict[str, Any]]:
    rows = []
    for team in lineups_payload:
        team_name = team.get("team_name")
        for player in team.get("lineup", []):
            positions = player.get("positions") or []
            first_position = positions[0] if positions else {}
            rows.append(
                {
                    **match_meta,
                    "team_name": team_name,
                    "player_id": player.get("player_id"),
                    "player_name": player.get("player_name"),
                    "player_nickname": player.get("player_nickname"),
                    "jersey_number": player.get("jersey_number"),
                    "country": _nested_name(player, "country"),
                    "position": first_position.get("position"),
                    "from_minute": first_position.get("from"),
                    "to_minute": first_position.get("to"),
                    "source": SOURCE_NAME,
                }
            )
    return rows


def _extract_advanced_events(events: list[dict[str, Any]], match_meta: dict[str, Any]) -> list[dict[str, Any]]:
    rows = []
    for event in events:
        player_name = _nested_name(event, "player")
        if not player_name:
            continue
        event_type = _nested_name(event, "type")
        rows.append(
            {
                **match_meta,
                "team_name": _nested_name(event, "team"),
                "player_id": _nested_id(event, "player"),
                "player_name": player_name,
                "event_type": event_type,
                "is_shot": event_type == "Shot",
                "is_goal": event_type == "Shot" and _nested_name(event.get("shot") or {}, "outcome") == "Goal",
                "is_pressure": event_type == "Pressure",
                "is_carry": event_type == "Carry",
                "is_dribble": event_type == "Dribble",
                "is_successful_dribble": event_type == "Dribble" and _nested_name(event.get("dribble") or {}, "outcome") == "Complete",
                "is_key_pass": bool((event.get("pass") or {}).get("shot_assist")),
                "is_assist": bool((event.get("pass") or {}).get("goal_assist")),
            }
        )
    return rows


def _build_player_xg_features(shots_df: pd.DataFrame) -> pd.DataFrame:
    if shots_df.empty:
        return pd.DataFrame()
    df = shots_df.copy()
    df["is_goal"] = df["shot_outcome"].astype(str).eq("Goal")
    grouped = (
        df.groupby(["player_id", "player_name", "team_name"], dropna=False)
        .agg(
            matches=("match_id", "nunique"),
            shots=("event_id", "count"),
            goals=("is_goal", "sum"),
            xg=("statsbomb_xg", "sum"),
            avg_xg_per_shot=("statsbomb_xg", "mean"),
        )
        .reset_index()
    )
    grouped["xg"] = grouped["xg"].round(4)
    grouped["avg_xg_per_shot"] = grouped["avg_xg_per_shot"].round(4)
    grouped["source"] = SOURCE_NAME
    return grouped.sort_values("xg", ascending=False).reset_index(drop=True)


def _build_player_advanced_stats(events_df: pd.DataFrame) -> pd.DataFrame:
    if events_df.empty:
        return pd.DataFrame()
    bool_columns = [
        "is_shot",
        "is_goal",
        "is_pressure",
        "is_carry",
        "is_dribble",
        "is_successful_dribble",
        "is_key_pass",
        "is_assist",
    ]
    grouped = (
        events_df.groupby(["player_id", "player_name", "team_name"], dropna=False)
        .agg(
            matches=("match_id", "nunique"),
            events=("event_type", "count"),
            shots=("is_shot", "sum"),
            goals=("is_goal", "sum"),
            pressures=("is_pressure", "sum"),
            carries=("is_carry", "sum"),
            dribbles_attempted=("is_dribble", "sum"),
            dribbles_completed=("is_successful_dribble", "sum"),
            key_passes=("is_key_pass", "sum"),
            assists=("is_assist", "sum"),
        )
        .reset_index()
    )
    for column in ["shots", "goals", "pressures", "carries", "dribbles_attempted", "dribbles_completed", "key_passes", "assists"]:
        grouped[column] = grouped[column].astype(int)
    grouped["source"] = SOURCE_NAME
    return grouped.sort_values(["goals", "shots", "events"], ascending=[False, False, False]).reset_index(drop=True)


def _build_team_match_xg(shots_df: pd.DataFrame, matches_df: pd.DataFrame) -> pd.DataFrame:
    if shots_df.empty or matches_df.empty:
        return pd.DataFrame()
    shot_totals = shots_df.groupby(["match_id", "team_name"], dropna=False)["statsbomb_xg"].sum().reset_index()
    rows = []
    for match in matches_df.to_dict("records"):
        home = match["home_team"]
        away = match["away_team"]
        totals = {
            row["team_name"]: float(row["statsbomb_xg"])
            for row in shot_totals[shot_totals["match_id"] == match["match_id"]].to_dict("records")
        }
        rows.append({**match, "team_name": home, "opponent": away, "xg_for": totals.get(home, 0.0), "xg_against": totals.get(away, 0.0), "source": SOURCE_NAME})
        rows.append({**match, "team_name": away, "opponent": home, "xg_for": totals.get(away, 0.0), "xg_against": totals.get(home, 0.0), "source": SOURCE_NAME})
    return pd.DataFrame(rows)


def _write_non_empty(df: pd.DataFrame, output_path: Path) -> Path | None:
    if df.empty:
        if output_path.exists():
            output_path.unlink()
        return None
    output_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(output_path, index=False, encoding=DEFAULT_ENCODING)
    return output_path


def _nested_name(payload: dict[str, Any], key: str) -> str | None:
    value = payload.get(key)
    if isinstance(value, dict):
        return value.get(f"{key}_name") or value.get("name")
    return None


def _nested_id(payload: dict[str, Any], key: str) -> int | None:
    value = payload.get(key)
    if isinstance(value, dict):
        return value.get(f"{key}_id") or value.get("id")
    return None
