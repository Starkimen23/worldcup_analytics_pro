"""Official 2026 World Cup group data helpers."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd

from src.config import DEFAULT_ENCODING
from src.fifa_ranking import normalize_team_name_for_fifa_merge
from src.paths import FIFA_EXTERNAL_DIR

OFFICIAL_GROUPS_PATH = FIFA_EXTERNAL_DIR / "world_cup_2026_groups_official.csv"
TEAM_ALIASES_PATH = FIFA_EXTERNAL_DIR / "team_name_aliases.csv"
EXPECTED_GROUPS = [f"Group {letter}" for letter in "ABCDEFGHIJKL"]
REQUIRED_GROUP_COLUMNS = [
    "tournament_id",
    "tournament_name",
    "group_name",
    "draw_position",
    "team_name",
    "confederation",
    "is_host",
    "seed",
]
HOSTS_BY_GROUP = {
    "Group A": "Mexico",
    "Group B": "Canada",
    "Group D": "United States",
}


def load_official_groups(path: Path | None = None) -> pd.DataFrame:
    """Load official WC2026 group data from local CSV."""
    resolved_path = path or OFFICIAL_GROUPS_PATH
    if not resolved_path.exists():
        raise FileNotFoundError(f"Official WC2026 groups file not found: {resolved_path}")
    return pd.read_csv(resolved_path, encoding=DEFAULT_ENCODING)


def load_team_aliases(path: Path | None = None) -> pd.DataFrame:
    """Load team-name aliases used for model/FIFA joins."""
    resolved_path = path or TEAM_ALIASES_PATH
    if not resolved_path.exists():
        return pd.DataFrame(columns=["source_name", "canonical_name", "notes"])
    aliases = pd.read_csv(resolved_path, encoding=DEFAULT_ENCODING)
    for column in ["source_name", "canonical_name", "notes"]:
        if column not in aliases.columns:
            aliases[column] = None
    return aliases[["source_name", "canonical_name", "notes"]]


def apply_team_aliases(df: pd.DataFrame, team_col: str = "team_name") -> pd.DataFrame:
    """Add original and canonical team names without destroying source names."""
    output = df.copy()
    aliases = load_team_aliases()
    alias_map = {
        normalize_team_name_for_fifa_merge(row.source_name): row.canonical_name
        for row in aliases.itertuples(index=False)
        if pd.notna(row.source_name) and pd.notna(row.canonical_name)
    }
    output["original_team_name"] = output[team_col]
    output["canonical_team_name"] = output[team_col].map(
        lambda value: alias_map.get(normalize_team_name_for_fifa_merge(value), value)
    )
    return output


def validate_official_groups(groups_df: pd.DataFrame) -> dict[str, Any]:
    """Validate official 48-team, 12-group WC2026 group file."""
    errors: list[str] = []
    warnings: list[str] = []
    missing_columns = [column for column in REQUIRED_GROUP_COLUMNS if column not in groups_df.columns]
    if missing_columns:
        errors.append("Columnas faltantes: " + ", ".join(missing_columns))
        return _validation_result(False, errors, warnings, 0, 0, {}, missing_columns)

    team_count = int(len(groups_df))
    group_count = int(groups_df["group_name"].nunique())
    teams_per_group = {
        str(group): int(count)
        for group, count in groups_df.groupby("group_name")["team_name"].count().items()
    }
    if team_count != 48:
        errors.append("El archivo debe contener exactamente 48 equipos.")
    if group_count != 12:
        errors.append("El archivo debe contener exactamente 12 grupos.")
    if set(groups_df["group_name"].unique()) != set(EXPECTED_GROUPS):
        errors.append("Los grupos deben ser Group A a Group L.")
    if any(count != 4 for count in teams_per_group.values()):
        errors.append("Cada grupo debe contener exactamente 4 equipos.")
    if groups_df["team_name"].duplicated().any():
        duplicates = sorted(groups_df.loc[groups_df["team_name"].duplicated(), "team_name"].astype(str).unique())
        errors.append("Equipos duplicados: " + ", ".join(duplicates))
    draw_positions = pd.to_numeric(groups_df["draw_position"], errors="coerce")
    if draw_positions.isna().any():
        errors.append("draw_position debe ser numérico.")
    for group_name, group_df in groups_df.groupby("group_name"):
        positions = pd.to_numeric(group_df["draw_position"], errors="coerce").dropna().astype(int).tolist()
        if len(positions) != len(set(positions)):
            errors.append(f"draw_position duplicado en {group_name}.")
        if sorted(positions) != [1, 2, 3, 4]:
            warnings.append(f"{group_name} no tiene draw_position 1-4.")

    host_rows = groups_df[groups_df["is_host"].astype(str).str.casefold().isin(["true", "1", "yes"])]
    for group_name, host_team in HOSTS_BY_GROUP.items():
        expected = groups_df[
            (groups_df["group_name"] == group_name) & (groups_df["team_name"] == host_team)
        ]
        if expected.empty:
            errors.append(f"Host esperado no encontrado: {host_team} en {group_name}.")
        elif not expected["is_host"].astype(str).str.casefold().isin(["true", "1", "yes"]).any():
            errors.append(f"{host_team} debe estar marcado como host en {group_name}.")
    unexpected_hosts = sorted(set(host_rows["team_name"]) - set(HOSTS_BY_GROUP.values()))
    if unexpected_hosts:
        errors.append("Hosts inesperados: " + ", ".join(unexpected_hosts))

    return _validation_result(len(errors) == 0, errors, warnings, team_count, group_count, teams_per_group, missing_columns)


def build_official_scenario(groups_df: pd.DataFrame) -> pd.DataFrame:
    """Convert official groups to the simulator scenario format."""
    groups = apply_team_aliases(groups_df, "team_name")
    scenario = groups[
        ["tournament_id", "tournament_name", "group_name", "canonical_team_name", "seed", "original_team_name"]
    ].copy()
    scenario = scenario.rename(columns={"canonical_team_name": "team_name"})
    scenario["seed"] = pd.to_numeric(scenario["seed"], errors="coerce").astype("Int64")
    return scenario.sort_values(["group_name", "seed", "team_name"]).reset_index(drop=True)


def compare_official_teams_against_ratings(groups_df: pd.DataFrame, ratings_df: pd.DataFrame) -> dict[str, Any]:
    """Report official group coverage against local model ratings."""
    groups = apply_team_aliases(groups_df, "team_name")
    ratings = ratings_df.copy()
    rating_name_column = "model_team_name" if "model_team_name" in ratings.columns else "team_name"
    ratings["_team_key"] = ratings[rating_name_column].map(normalize_team_name_for_fifa_merge)
    groups["_team_key"] = groups["canonical_team_name"].map(normalize_team_name_for_fifa_merge)
    merged = groups.merge(
        ratings[["_team_key", rating_name_column]].drop_duplicates("_team_key"),
        on="_team_key",
        how="left",
    )
    found = merged[rating_name_column].notna()
    alias_applied = merged[merged["original_team_name"] != merged["canonical_team_name"]][
        ["original_team_name", "canonical_team_name"]
    ].to_dict("records")
    missing_by_group = {
        group: values["original_team_name"].tolist()
        for group, values in merged[~found].groupby("group_name")
    }
    return {
        "teams_found": merged.loc[found, "original_team_name"].tolist(),
        "teams_missing": merged.loc[~found, "original_team_name"].tolist(),
        "alias_applied": alias_applied,
        "coverage_rate": round(float(found.mean()), 4) if len(merged) else 0.0,
        "missing_by_group": missing_by_group,
    }


def _validation_result(
    is_valid: bool,
    errors: list[str],
    warnings: list[str],
    team_count: int,
    group_count: int,
    teams_per_group: dict[str, int],
    missing_columns: list[str],
) -> dict[str, Any]:
    return {
        "is_valid": is_valid,
        "errors": errors,
        "warnings": warnings,
        "team_count": team_count,
        "group_count": group_count,
        "teams_per_group": teams_per_group,
        "missing_columns": missing_columns,
    }
