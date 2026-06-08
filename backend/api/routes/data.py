"""Safe data catalog and table explorer routes."""

from __future__ import annotations

from typing import Any

import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, Query

from backend.auth.plans import require_feature
from backend.services.ranking_service import get_model_rankings
from src.config import DEFAULT_ENCODING
from src.enrichment_status import build_enrichment_status
from src.enrichment_features.team_enrichment_features import (
    TEAM_ENRICHMENT_FEATURES_PATH,
    TEAM_ENRICHMENT_UNMATCHED_PATH,
    load_team_enrichment_features,
    normalized_team_key,
)
from src.match_history import build_match_history_summary, filter_match_history
from src.player_analytics import build_player_detail, build_player_summary, filter_player_summary
from src.paths import ENRICHMENT_DATA_DIR, LIVE_DATA_DIR, PROCESSED_DATA_DIR
from src.worldcup_data_loader import (
    EXPECTED_WORLDCUP_DATASETS,
    build_worldcup_data_catalog,
    list_available_worldcup_csvs,
    load_worldcup_csv,
    validate_worldcup_data_integrity,
)

router = APIRouter(prefix="/data", tags=["data"])


PROCESSED_TABLES = {
    "team_model_ratings_v31": PROCESSED_DATA_DIR / "ratings" / "team_model_ratings_v31.csv",
    "team_model_ratings_v3": PROCESSED_DATA_DIR / "ratings" / "team_model_ratings_v3.csv",
    "team_model_ratings_v2": PROCESSED_DATA_DIR / "ratings" / "team_model_ratings_v2.csv",
    "team_elo_ratings": PROCESSED_DATA_DIR / "ratings" / "team_elo_ratings.csv",
    "team_xg_features": ENRICHMENT_DATA_DIR / "team_xg_features.csv",
    "team_enrichment_features": TEAM_ENRICHMENT_FEATURES_PATH,
    "team_enrichment_unmatched": TEAM_ENRICHMENT_UNMATCHED_PATH,
    "statsbomb_shots_xg": ENRICHMENT_DATA_DIR / "statsbomb_shots_xg.csv",
    "player_xg_features": ENRICHMENT_DATA_DIR / "player_xg_features.csv",
    "player_advanced_stats": ENRICHMENT_DATA_DIR / "player_advanced_stats.csv",
    "official_squads_statsbomb": ENRICHMENT_DATA_DIR / "official_squads_statsbomb.csv",
    "team_market_value_features": ENRICHMENT_DATA_DIR / "team_market_value_features.csv",
    "player_market_value": ENRICHMENT_DATA_DIR / "player_market_value.csv",
    "injuries_suspensions": ENRICHMENT_DATA_DIR / "injuries_suspensions.csv",
    "live_matches": LIVE_DATA_DIR / "live_matches.csv",
    "live_goals": LIVE_DATA_DIR / "live_goals.csv",
    "live_group_standings": LIVE_DATA_DIR / "live_group_standings.csv",
}


@router.get("/catalog")
def data_catalog() -> dict[str, Any]:
    """Return a safe catalog of visible historical and processed datasets."""
    raw_catalog = build_worldcup_data_catalog()
    inventory = list_available_worldcup_csvs()
    exists_lookup = {str(row.file_name).replace(".csv", ""): bool(row.exists) for row in inventory.itertuples(index=False)}
    raw_catalog["source_layer"] = "historical_raw"
    processed_rows = []
    for name, path in PROCESSED_TABLES.items():
        exists = path.exists()
        rows = 0
        columns = 0
        if exists:
            try:
                df = pd.read_csv(path, encoding=DEFAULT_ENCODING)
                rows = len(df)
                columns = len(df.columns)
            except Exception:
                rows = 0
                columns = 0
        processed_rows.append(
            {
                "dataset": name,
                "rows": rows,
                "columns": columns,
                "primary_date_column": None,
                "key_columns": "",
                "description": _processed_description(name),
                "source_layer": "processed",
                "available": exists,
            }
        )
    raw_rows = raw_catalog.where(pd.notna(raw_catalog), None).to_dict("records")
    for row in raw_rows:
        row["available"] = exists_lookup.get(str(row.get("dataset")), False)
    integrity = validate_worldcup_data_integrity()
    return {
        "datasets": raw_rows + processed_rows,
        "integrity": integrity,
        "allowlist_note": "Only known World Cup datasets and processed analytics tables are exposed.",
    }


@router.get("/table/{table_name}")
def data_table(
    table_name: str,
    plan: None = Depends(require_feature("data_explorer")),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=500),
    search: str | None = None,
    sort_by: str | None = None,
    sort_dir: str = Query("asc", pattern="^(asc|desc)$"),
) -> dict[str, Any]:
    """Return a paginated table from the safe allowlist."""
    df = _load_allowed_table(table_name)
    total_rows = len(df)
    filtered = _apply_search(df, search)
    if sort_by:
        if sort_by not in filtered.columns:
            raise HTTPException(status_code=400, detail=f"Column not sortable: {sort_by}")
        filtered = filtered.sort_values(sort_by, ascending=sort_dir == "asc", kind="mergesort")
    start = (page - 1) * page_size
    end = start + page_size
    page_df = filtered.iloc[start:end]
    return {
        "table_name": table_name,
        "page": page,
        "page_size": page_size,
        "total_rows": total_rows,
        "filtered_rows": len(filtered),
        "columns": list(df.columns),
        "rows": _records(page_df),
    }


@router.get("/table/{table_name}/schema")
def data_table_schema(table_name: str) -> dict[str, Any]:
    """Return schema metadata for one safe table."""
    df = _load_allowed_table(table_name)
    columns = [
        {
            "name": column,
            "dtype": str(df[column].dtype),
            "non_null": int(df[column].notna().sum()),
            "null_count": int(df[column].isna().sum()),
            "sample_values": [str(value) for value in df[column].dropna().head(5).tolist()],
        }
        for column in df.columns
    ]
    return {"table_name": table_name, "rows": len(df), "columns": columns}


@router.get("/matches/summary")
def match_history_summary(
    plan: None = Depends(require_feature("data_explorer")),
    search: str | None = None,
    tournament: str | None = None,
    team: str | None = None,
    phase: str | None = None,
    result: str | None = None,
    venue: str | None = None,
    year: int | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=500),
    sort_by: str | None = "date",
    sort_dir: str = Query("asc", pattern="^(asc|desc)$"),
) -> dict[str, Any]:
    """Return analytical match history with visible scorelines."""
    df = build_match_history_summary()
    filtered = filter_match_history(
        df,
        search=search,
        tournament=tournament,
        team=team,
        phase=phase,
        result=result,
        venue=venue,
        year=year,
    )
    filtered = _safe_sort(filtered, sort_by, sort_dir)
    page_df = _page(filtered, page, page_size)
    return {
        "rows": _records(page_df),
        "columns": list(df.columns),
        "total_rows": len(df),
        "filtered_rows": len(filtered),
        "page": page,
        "page_size": page_size,
        "scoreline_source": "matches.score, with home_team_score and away_team_score fallback.",
    }


@router.get("/players/summary")
def player_summary(
    plan: None = Depends(require_feature("players_explorer")),
    search: str | None = None,
    team: str | None = None,
    position: str | None = None,
    tournament: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=500),
    sort_by: str | None = "goals",
    sort_dir: str = Query("desc", pattern="^(asc|desc)$"),
) -> dict[str, Any]:
    """Return analytical player summaries without raw binary position fields."""
    df = build_player_summary()
    filtered = filter_player_summary(df, search=search, team=team, position=position, tournament=tournament)
    filtered = _safe_sort(filtered, sort_by, sort_dir)
    page_df = _page(filtered, page, page_size)
    return {
        "rows": _records(page_df),
        "columns": list(df.columns),
        "total_rows": len(df),
        "filtered_rows": len(filtered),
        "page": page,
        "page_size": page_size,
        "position_source": "players binary position flags mapped to one user-facing position field; appearances position_name used as fallback.",
        "missing_fields_note": "Total minutes are not available in the current historical CSVs.",
    }


@router.get("/players/{player_id}")
def player_detail(
    player_id: str,
    plan: None = Depends(require_feature("players_explorer")),
) -> dict[str, Any]:
    """Return one player detail payload."""
    detail = build_player_detail(player_id)
    if not detail:
        raise HTTPException(status_code=404, detail="Player not found.")
    return detail


@router.get("/goals/summary")
def goal_summary(
    plan: None = Depends(require_feature("data_explorer")),
    search: str | None = None,
    team: str | None = None,
    tournament: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=500),
) -> dict[str, Any]:
    """Return user-facing goal rows."""
    goals = _safe_load_raw("goals")
    if goals.empty:
        return {"rows": [], "columns": [], "total_rows": 0, "filtered_rows": 0}
    rows = goals.copy()
    rows["scorer"] = rows.apply(lambda row: " ".join(str(row.get(col) or "").strip() for col in ["given_name", "family_name"]).strip(), axis=1)
    rows["match"] = rows.get("match_name")
    rows["team"] = rows.get("team_name")
    rows["minute"] = rows.get("minute_label")
    rows["tournament"] = rows.get("tournament_name")
    rows["phase"] = rows.get("stage_name")
    rows["score_impact"] = "No disponible"
    public_columns = ["tournament", "match_date", "phase", "group_name", "match", "team", "scorer", "minute", "own_goal", "penalty", "score_impact", "goal_id"]
    rows = rows[[column for column in public_columns if column in rows.columns]]
    if team and "team" in rows.columns:
        rows = rows[rows["team"].astype(str).str.contains(team, case=False, na=False)]
    if tournament and "tournament" in rows.columns:
        rows = rows[rows["tournament"].astype(str).str.contains(tournament, case=False, na=False)]
    if search:
        rows = _apply_search(rows, search)
    page_df = _page(rows, page, page_size)
    return {"rows": _records(page_df), "columns": list(rows.columns), "total_rows": len(goals), "filtered_rows": len(rows), "page": page, "page_size": page_size}


@router.get("/enrichment/status")
def enrichment_status() -> dict[str, Any]:
    """Return real optional enrichment availability status."""
    return build_enrichment_status()


@router.get("/team/{team}/profile")
def team_profile(
    team: str,
    plan: None = Depends(require_feature("teams_explorer")),
) -> dict[str, Any]:
    """Return a consolidated team profile from rankings and official groups."""
    rankings = pd.DataFrame(get_model_rankings(limit=500, eligible_only=False))
    enrichment = load_team_enrichment_features()
    matches = _filter_team(_safe_load_raw("matches"), team)
    goals = _filter_team(_safe_load_raw("goals"), team)
    row = _first_team_row(rankings, team)
    enrichment_row = _first_enrichment_row(enrichment, team)
    return {
        "team": team,
        "model_features": row,
        "enrichment_features": enrichment_row,
        "historical_match_count": len(matches),
        "historical_goal_count": len(goals),
    }


@router.get("/team/{team}/matches")
def team_matches(
    team: str,
    plan: None = Depends(require_feature("teams_explorer")),
    limit: int = Query(100, ge=1, le=500),
) -> dict[str, Any]:
    rows = _filter_team(_safe_load_raw("matches"), team).head(limit)
    return {"team": team, "count": len(rows), "rows": _records(rows)}


@router.get("/team/{team}/goals")
def team_goals(
    team: str,
    plan: None = Depends(require_feature("teams_explorer")),
    limit: int = Query(100, ge=1, le=500),
) -> dict[str, Any]:
    rows = _filter_team(_safe_load_raw("goals"), team).head(limit)
    return {"team": team, "count": len(rows), "rows": _records(rows)}


@router.get("/team/{team}/players")
def team_players(
    team: str,
    plan: None = Depends(require_feature("teams_explorer")),
    limit: int = Query(100, ge=1, le=500),
) -> dict[str, Any]:
    rows = _filter_team(_safe_load_raw("players"), team).head(limit)
    if rows.empty:
        rows = _filter_team(_safe_load_raw("squads"), team).head(limit)
    return {"team": team, "count": len(rows), "rows": _records(rows)}


@router.get("/team/{team}/model-features")
def team_model_features(
    team: str,
    plan: None = Depends(require_feature("teams_explorer")),
) -> dict[str, Any]:
    df = _load_allowed_table("team_model_ratings_v31")
    row = _first_team_row(df, team)
    return {"team": team, "model_features": row}


def _page(df: pd.DataFrame, page: int, page_size: int) -> pd.DataFrame:
    start = (page - 1) * page_size
    return df.iloc[start:start + page_size]


def _safe_sort(df: pd.DataFrame, sort_by: str | None, sort_dir: str) -> pd.DataFrame:
    if sort_by and sort_by in df.columns:
        return df.sort_values(sort_by, ascending=sort_dir == "asc", kind="mergesort", na_position="last")
    return df


def _load_allowed_table(table_name: str) -> pd.DataFrame:
    normalized = table_name.replace(".csv", "")
    if normalized in EXPECTED_WORLDCUP_DATASETS:
        return load_worldcup_csv(normalized)
    if normalized in PROCESSED_TABLES:
        path = PROCESSED_TABLES[normalized]
        if not path.exists():
            return pd.DataFrame()
        return pd.read_csv(path, encoding=DEFAULT_ENCODING)
    raise HTTPException(status_code=404, detail=f"Table is not exposed by the data allowlist: {table_name}")


def _apply_search(df: pd.DataFrame, search: str | None) -> pd.DataFrame:
    if not search or df.empty:
        return df
    text = search.strip().lower()
    if not text:
        return df
    searchable_columns = _searchable_columns(df)
    if not searchable_columns:
        return df
    mask = pd.Series(False, index=df.index)
    for column in searchable_columns:
        values = df[column].dropna()
        if values.empty:
            continue
        mask = mask | df[column].astype(str).str.lower().str.contains(text, na=False)
    return df[mask]


def _searchable_columns(df: pd.DataFrame) -> list[str]:
    hints = (
        "name",
        "team",
        "player",
        "match",
        "tournament",
        "stage",
        "group",
        "city",
        "country",
        "stadium",
        "position",
        "result",
        "source",
        "status",
    )
    columns: list[str] = []
    for column in df.columns:
        dtype = df[column].dtype
        column_name = str(column).lower()
        if dtype == object or any(hint in column_name for hint in hints):
            columns.append(column)
    return columns[:40]


def _records(df: pd.DataFrame) -> list[dict[str, Any]]:
    return df.where(pd.notna(df), None).to_dict("records")


def _safe_load_raw(table_name: str) -> pd.DataFrame:
    try:
        return load_worldcup_csv(table_name)
    except FileNotFoundError:
        return pd.DataFrame()


def _filter_team(df: pd.DataFrame, team: str) -> pd.DataFrame:
    if df.empty:
        return df
    text = team.strip().lower()
    string_columns = [column for column in df.columns if df[column].dtype == object or "team" in column.lower()]
    if not string_columns:
        return pd.DataFrame(columns=df.columns)
    mask = pd.Series(False, index=df.index)
    for column in string_columns:
        mask = mask | df[column].astype(str).str.lower().str.contains(text, na=False)
    return df[mask]


def _first_team_row(df: pd.DataFrame, team: str) -> dict[str, Any]:
    if df.empty:
        return {}
    text = team.strip().lower()
    candidate_columns = [column for column in ["team_name", "model_team_name", "fifa_team_name"] if column in df.columns]
    for column in candidate_columns:
        match = df[df[column].astype(str).str.lower() == text]
        if not match.empty:
            return _records(match.head(1))[0]
    for column in candidate_columns:
        match = df[df[column].astype(str).str.lower().str.contains(text, na=False)]
        if not match.empty:
            return _records(match.head(1))[0]
    return {}


def _first_enrichment_row(df: pd.DataFrame, team: str) -> dict[str, Any]:
    if df.empty:
        return {}
    key = normalized_team_key(team)
    if key and "team_normalized" in df.columns:
        match = df[df["team_normalized"].astype(str) == key]
        if not match.empty:
            return _records(match.head(1))[0]
    return _first_team_row(df.rename(columns={"team": "team_name"}), team)


def _processed_description(name: str) -> str:
    descriptions = {
        "team_model_ratings_v3": "Ratings legacy ensemble_v3 con senales de referencia, Elo, historial y enriquecimientos opcionales.",
        "team_model_ratings_v31": "Ratings auxiliares ensemble_v3_1 para motor Poisson v3.1, scorelines y contexto cuando hay cobertura.",
        "team_model_ratings_v2": "Benchmark tecnico fifa_weighted_v2.",
        "team_elo_ratings": "Elo historico calculado desde matches.csv.",
        "team_xg_features": "Features reales de xG historico por seleccion calculadas desde StatsBomb Open Data cuando hay cobertura.",
        "team_enrichment_features": "Tabla canonica normalizada de xG, valor de mercado, cobertura y fuentes por seleccion.",
        "team_enrichment_unmatched": "Diagnostico de filas de enriquecimiento que no cruzan con selecciones del modelo.",
        "statsbomb_shots_xg": "Tiros historicos con statsbomb_xg para Mundial masculino en StatsBomb Open Data.",
        "player_xg_features": "xG historico agregado por jugador desde eventos de tiro StatsBomb.",
        "player_advanced_stats": "Eventos avanzados por jugador desde StatsBomb: tiros, goles, presiones, conducciones, dribbles, key passes y asistencias.",
        "official_squads_statsbomb": "Lineups y plantillas de partido publicadas en StatsBomb Open Data.",
        "team_market_value_features": "Features opcionales de valor de plantilla.",
        "player_market_value": "Valores de mercado normalizados por jugador desde dataset CC0 dcaribou/transfermarkt-datasets cuando hay cobertura.",
        "injuries_suspensions": "Lesiones y suspensiones reales desde API-Football cuando API_FOOTBALL_KEY esta configurada.",
        "live_matches": "Partidos live normalizados desde API-Football.",
        "live_goals": "Eventos/goles live normalizados desde API-Football.",
        "live_group_standings": "Tablas live normalizadas desde API-Football.",
    }
    return descriptions.get(name, "Tabla procesada del proyecto.")
