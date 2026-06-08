"""Utilities for custom 48-team World Cup 2026 scenario files."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import pandas as pd

from src.config import DEFAULT_ENCODING
from src.paths import SCENARIOS_DATA_DIR

REQUIRED_SCENARIO_COLUMNS = [
    "tournament_id",
    "tournament_name",
    "group_name",
    "team_name",
    "seed",
]

EXPECTED_GROUPS = [f"Group {letter}" for letter in "ABCDEFGHIJKL"]


def get_required_scenario_columns() -> list[str]:
    """Return required columns for a World Cup 2026 custom scenario CSV."""
    return REQUIRED_SCENARIO_COLUMNS.copy()


def validate_scenario_format(scenario_df: pd.DataFrame) -> dict:
    """Validate the structural 48-team, 12-group, 4-team scenario format."""
    normalized = normalize_scenario_df(scenario_df)
    missing_columns = [
        column for column in REQUIRED_SCENARIO_COLUMNS if column not in normalized.columns
    ]
    errors: list[str] = []
    warnings: list[str] = []

    if missing_columns:
        errors.append(f"Missing required columns: {', '.join(missing_columns)}")
        return {
            "is_valid": False,
            "errors": errors,
            "warnings": warnings,
            "team_count": 0,
            "group_count": 0,
            "teams_per_group": {},
            "missing_columns": missing_columns,
        }

    team_count = int(len(normalized))
    group_count = int(normalized["group_name"].nunique())
    teams_per_group = {
        str(group): int(count)
        for group, count in normalized.groupby("group_name")["team_name"].count().items()
    }

    if team_count != 48:
        errors.append("Scenario must contain exactly 48 teams.")
    if group_count != 12:
        errors.append("Scenario must contain exactly 12 groups.")
    if any(count != 4 for count in teams_per_group.values()):
        errors.append("Each group must contain exactly 4 teams.")
    if normalized["team_name"].isna().any() or (normalized["team_name"] == "").any():
        errors.append("Column team_name cannot contain blank values.")
    duplicate_teams = _duplicates(normalized["team_name"])
    if duplicate_teams:
        errors.append(f"Duplicate teams found: {', '.join(duplicate_teams)}")
    invalid_groups = sorted(
        set(normalized["group_name"].dropna().astype(str)) - set(EXPECTED_GROUPS)
    )
    if invalid_groups:
        errors.append(f"Invalid group_name values: {', '.join(invalid_groups)}")

    if normalized["seed"].isna().any():
        errors.append("Column seed cannot contain blank values.")
    normalized["seed"] = pd.to_numeric(normalized["seed"], errors="coerce")
    if normalized["seed"].isna().any():
        errors.append("Column seed must be numeric.")

    for group_name, group_df in normalized.groupby("group_name"):
        seeds = group_df["seed"].dropna().astype(int).tolist()
        if len(seeds) != len(set(seeds)):
            errors.append(f"Seeds must be unique within {group_name}.")
        if seeds and sorted(seeds) != [1, 2, 3, 4]:
            warnings.append(f"{group_name} seeds are not exactly 1, 2, 3, 4.")

    return {
        "is_valid": len(errors) == 0,
        "errors": errors,
        "warnings": warnings,
        "team_count": team_count,
        "group_count": group_count,
        "teams_per_group": teams_per_group,
        "missing_columns": missing_columns,
    }


def normalize_scenario_df(scenario_df: pd.DataFrame) -> pd.DataFrame:
    """Normalize scenario columns and whitespace without changing team names aggressively."""
    normalized = scenario_df.copy()
    normalized.columns = [_normalize_column_name(column) for column in normalized.columns]

    for column in normalized.columns:
        if pd.api.types.is_object_dtype(normalized[column]) or pd.api.types.is_string_dtype(
            normalized[column]
        ):
            normalized[column] = normalized[column].map(
                lambda value: value.strip() if isinstance(value, str) else value
            )

    if "seed" in normalized.columns:
        normalized["seed"] = pd.to_numeric(normalized["seed"], errors="coerce")

    sort_columns = [column for column in ["group_name", "seed", "team_name"] if column in normalized.columns]
    if sort_columns:
        normalized = normalized.sort_values(sort_columns, na_position="last")

    return normalized.reset_index(drop=True)


def build_scenario_from_group_mapping(group_mapping: dict[str, list[str]]) -> pd.DataFrame:
    """Build a scenario DataFrame from a group-to-teams mapping."""
    records: list[dict[str, Any]] = []
    for group_name, teams in group_mapping.items():
        for seed, team_name in enumerate(teams, start=1):
            records.append(
                {
                    "tournament_id": "CUSTOM_2026",
                    "tournament_name": "Custom World Cup 2026 Scenario",
                    "group_name": group_name,
                    "team_name": team_name,
                    "seed": seed,
                }
            )

    return normalize_scenario_df(pd.DataFrame(records, columns=REQUIRED_SCENARIO_COLUMNS))


def build_empty_world_cup_2026_template() -> pd.DataFrame:
    """Build a blank 48-row World Cup 2026 scenario template."""
    records = []
    for letter in "ABCDEFGHIJKL":
        for seed in range(1, 5):
            records.append(
                {
                    "tournament_id": "CUSTOM_2026",
                    "tournament_name": "Custom World Cup 2026 Scenario",
                    "group_name": f"Group {letter}",
                    "team_name": "",
                    "seed": seed,
                }
            )

    return pd.DataFrame(records, columns=REQUIRED_SCENARIO_COLUMNS)


def validate_scenario_against_ratings(
    scenario_df: pd.DataFrame,
    ratings_df: pd.DataFrame,
) -> dict:
    """Check scenario teams against model-ready ratings."""
    scenario = normalize_scenario_df(scenario_df)
    ratings = ratings_df.copy()
    if "model_team_name" not in ratings.columns:
        return {
            "teams_found": [],
            "teams_missing": scenario.get("team_name", pd.Series(dtype="object")).dropna().tolist(),
            "model_eligible_count": 0,
            "non_model_eligible_teams": [],
            "very_low_sample_teams": [],
            "fifa_enhanced_count": 0,
            "historical_fallback_teams": [],
        }

    ratings["_team_key"] = ratings["model_team_name"].map(_team_key)
    scenario["_team_key"] = scenario["team_name"].map(_team_key)
    merged = scenario.merge(
        ratings,
        on="_team_key",
        how="left",
        suffixes=("", "_rating"),
    )

    found_mask = merged["model_team_name"].notna()
    eligible_mask = merged.get("is_model_eligible", pd.Series(False, index=merged.index)).fillna(False).astype(bool)
    sample_label = merged.get("sample_size_label", pd.Series("", index=merged.index)).fillna("")
    status = merged.get("model_score_v2_status", pd.Series("", index=merged.index)).fillna("")

    return {
        "teams_found": merged.loc[found_mask, "team_name"].tolist(),
        "teams_missing": merged.loc[~found_mask, "team_name"].tolist(),
        "model_eligible_count": int((found_mask & eligible_mask).sum()),
        "non_model_eligible_teams": merged.loc[
            found_mask & ~eligible_mask,
            "team_name",
        ].tolist(),
        "very_low_sample_teams": merged.loc[
            found_mask & sample_label.eq("very_low_sample"),
            "team_name",
        ].tolist(),
        "fifa_enhanced_count": int((found_mask & status.eq("fifa_enhanced")).sum()),
        "historical_fallback_teams": merged.loc[
            found_mask & status.str.contains("fallback", case=False, na=False),
            "team_name",
        ].tolist(),
    }


def save_custom_scenario(
    scenario_df: pd.DataFrame,
    scenario_name: str,
    output_dir: Path | None = None,
) -> Path:
    """Save a custom scenario CSV under data/scenarios/custom."""
    output_directory = output_dir or (SCENARIOS_DATA_DIR / "custom")
    output_directory.mkdir(parents=True, exist_ok=True)
    filename = f"custom_{_safe_filename(scenario_name)}.csv"
    output_path = output_directory / filename
    normalize_scenario_df(scenario_df).to_csv(
        output_path,
        index=False,
        encoding=DEFAULT_ENCODING,
    )
    return output_path


def scenario_to_csv_bytes(scenario_df: pd.DataFrame) -> bytes:
    """Return scenario CSV bytes for Streamlit download buttons."""
    return normalize_scenario_df(scenario_df).to_csv(index=False).encode(DEFAULT_ENCODING)


def _normalize_column_name(column: object) -> str:
    text = str(column).strip().lower()
    text = re.sub(r"[\s\-]+", "_", text)
    text = re.sub(r"[^a-z0-9_]", "", text)
    return text


def _duplicates(series: pd.Series) -> list[str]:
    cleaned = series.dropna().astype(str)
    return sorted(cleaned[cleaned.duplicated()].unique().tolist())


def _safe_filename(value: str) -> str:
    text = value.strip().lower()
    text = re.sub(r"[^a-z0-9]+", "_", text)
    text = text.strip("_")
    return text or "scenario"


def _team_key(value: object) -> str | None:
    if value is None or pd.isna(value):
        return None
    text = str(value).strip().casefold()
    text = re.sub(r"[^a-z0-9]+", " ", text)
    return re.sub(r"\s+", " ", text).strip()
