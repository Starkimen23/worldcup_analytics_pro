"""Load and catalog historical World Cup CSV datasets."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from src.config import DEFAULT_ENCODING
from src.paths import RAW_DATA_DIR


EXPECTED_WORLDCUP_DATASETS = [
    "award_winners",
    "awards",
    "bookings",
    "confederations",
    "goals",
    "group_standings",
    "groups",
    "host_countries",
    "manager_appearances",
    "manager_appointments",
    "managers",
    "matches",
    "penalty_kicks",
    "player_appearances",
    "players",
    "qualified_teams",
    "referee_appearances",
    "referee_appointments",
    "referees",
    "squads",
    "stadiums",
    "substitutions",
    "team_appearances",
    "teams",
    "tournament_stages",
    "tournament_standings",
    "tournaments",
]


DATASET_DESCRIPTIONS = {
    "matches": "Partidos historicos, sedes, marcadores y resultados.",
    "goals": "Goles, minuto, jugador, seleccion y tipo de gol cuando existe.",
    "teams": "Catalogo de selecciones y confederaciones.",
    "players": "Catalogo de jugadores historicos.",
    "player_appearances": "Apariciones de jugadores por partido.",
    "team_appearances": "Apariciones de selecciones por partido.",
    "bookings": "Tarjetas y expulsiones registradas.",
    "tournaments": "Metadatos por torneo.",
    "qualified_teams": "Selecciones participantes por torneo.",
    "stadiums": "Estadios y ciudades sede historicas.",
}


def get_worldcup_raw_data_dir() -> Path:
    """Return the available World Cup CSV directory with a safe project fallback."""
    preferred = RAW_DATA_DIR / "worldcup" / "data-csv"
    if preferred.exists():
        return preferred
    fallback = RAW_DATA_DIR / "data-csv"
    if fallback.exists():
        return fallback
    return preferred


def list_available_worldcup_csvs() -> pd.DataFrame:
    """List expected World Cup CSVs with shape and file metadata."""
    data_dir = get_worldcup_raw_data_dir()
    rows = []
    for dataset in EXPECTED_WORLDCUP_DATASETS:
        path = data_dir / f"{dataset}.csv"
        exists = path.exists()
        row_count = 0
        columns: list[str] = []
        if exists:
            try:
                df = pd.read_csv(path, encoding=DEFAULT_ENCODING)
                row_count = int(len(df))
                columns = list(df.columns)
            except Exception:
                row_count = 0
                columns = []
        rows.append(
            {
                "file_name": f"{dataset}.csv",
                "path": str(path),
                "exists": exists,
                "rows": row_count,
                "columns": columns,
                "size_mb": round(path.stat().st_size / (1024 * 1024), 4) if exists else 0,
            }
        )
    return pd.DataFrame(rows)


def load_worldcup_csv(file_name: str) -> pd.DataFrame:
    """Load a World Cup CSV by stem or filename."""
    data_dir = get_worldcup_raw_data_dir()
    normalized = file_name if file_name.endswith(".csv") else f"{file_name}.csv"
    path = data_dir / normalized
    if not path.exists():
        raise FileNotFoundError(f"World Cup CSV not found: {path}")
    return pd.read_csv(path, encoding=DEFAULT_ENCODING)


def load_all_worldcup_csvs() -> dict[str, pd.DataFrame]:
    """Load every expected CSV that is present."""
    loaded: dict[str, pd.DataFrame] = {}
    for dataset in EXPECTED_WORLDCUP_DATASETS:
        try:
            loaded[dataset] = load_worldcup_csv(dataset)
        except FileNotFoundError:
            continue
    return loaded


def build_worldcup_data_catalog() -> pd.DataFrame:
    """Build a compact catalog for historical data exploration."""
    inventory = list_available_worldcup_csvs()
    rows = []
    for _, row in inventory.iterrows():
        dataset = str(row["file_name"]).replace(".csv", "")
        columns = row["columns"] if isinstance(row["columns"], list) else []
        rows.append(
            {
                "dataset": dataset,
                "rows": int(row["rows"]),
                "columns": len(columns),
                "primary_date_column": _first_existing(columns, ["match_date", "start_date", "end_date", "birth_date"]),
                "key_columns": ", ".join([column for column in columns if column.endswith("_id") or column == "key_id"][:8]),
                "description": DATASET_DESCRIPTIONS.get(dataset, "Dataset historico FIFA World Cup."),
            }
        )
    return pd.DataFrame(rows)


def validate_worldcup_data_integrity() -> dict:
    """Validate presence and basic consistency of historical CSV data."""
    inventory = list_available_worldcup_csvs()
    present = inventory[inventory["exists"]]
    missing = inventory[~inventory["exists"]]["file_name"].tolist()
    empty = present[present["rows"].fillna(0).astype(int) == 0]["file_name"].tolist()
    warnings = []
    if missing:
        warnings.append(f"Archivos faltantes: {', '.join(missing)}")
    if empty:
        warnings.append(f"Archivos vacios o no legibles: {', '.join(empty)}")

    year_min = None
    year_max = None
    tournament_count = 0
    match_count = 0
    team_count = 0
    total_rows = int(present["rows"].sum()) if not present.empty else 0

    try:
        tournaments = load_worldcup_csv("tournaments")
        if "year" in tournaments.columns:
            years = pd.to_numeric(tournaments["year"], errors="coerce").dropna()
            if not years.empty:
                year_min = int(years.min())
                year_max = int(years.max())
        tournament_count = int(len(tournaments))
    except FileNotFoundError:
        pass

    try:
        matches = load_worldcup_csv("matches")
        match_count = int(len(matches))
        if year_min is None and "match_date" in matches.columns:
            years = pd.to_datetime(matches["match_date"], errors="coerce").dt.year.dropna()
            if not years.empty:
                year_min = int(years.min())
                year_max = int(years.max())
    except FileNotFoundError:
        pass

    try:
        teams = load_worldcup_csv("teams")
        team_count = int(len(teams))
    except FileNotFoundError:
        pass

    return {
        "is_valid": len(missing) == 0 and len(empty) == 0,
        "data_dir": str(get_worldcup_raw_data_dir()),
        "expected_files": len(EXPECTED_WORLDCUP_DATASETS),
        "files_present": int(present["exists"].sum()) if not present.empty else 0,
        "missing_files": missing,
        "empty_files": empty,
        "total_rows": total_rows,
        "match_count": match_count,
        "tournament_count": tournament_count,
        "team_count": team_count,
        "year_min": year_min,
        "year_max": year_max,
        "warnings": warnings,
    }


def _first_existing(columns: list[str], candidates: list[str]) -> str | None:
    for candidate in candidates:
        if candidate in columns:
            return candidate
    return None
