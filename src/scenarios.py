"""Scenario loading and model-rating quality utilities."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from src.config import DEFAULT_ENCODING


def load_scenario(path: Path) -> pd.DataFrame:
    """Load a scenario CSV from a portable path."""
    if not path.exists():
        raise FileNotFoundError(f"Scenario file not found: {path}")

    return pd.read_csv(path, encoding=DEFAULT_ENCODING)


def validate_scenario_teams_against_ratings(
    scenario_df: pd.DataFrame,
    ratings_df: pd.DataFrame,
) -> dict:
    """Validate scenario teams against model-ready ratings."""
    if "team_name" not in scenario_df.columns:
        return {
            "total_teams": int(len(scenario_df)),
            "teams_found_in_ratings": [],
            "teams_missing_from_ratings": [],
            "non_model_eligible_teams": [],
            "very_low_sample_teams": [],
            "duplicate_teams": [],
            "is_clean": False,
            "errors": ["Scenario must include a team_name column."],
        }

    rating_name_column = _rating_name_column(ratings_df)
    if rating_name_column is None:
        scenario_teams = _unique_team_names(scenario_df["team_name"])
        return {
            "total_teams": int(len(scenario_df)),
            "teams_found_in_ratings": [],
            "teams_missing_from_ratings": scenario_teams,
            "non_model_eligible_teams": [],
            "very_low_sample_teams": [],
            "duplicate_teams": _duplicate_team_names(scenario_df["team_name"]),
            "is_clean": False,
            "errors": ["Ratings must include model_team_name or team_name."],
        }

    scenario = scenario_df.copy()
    ratings = ratings_df.copy()
    merged = scenario.merge(
        ratings,
        left_on="team_name",
        right_on=rating_name_column,
        how="left",
        suffixes=("", "_rating"),
    )
    found_mask = merged[rating_name_column].notna()
    teams_found = sorted(
        merged.loc[found_mask, "team_name"].dropna().astype(str).unique().tolist()
    )
    teams_missing = sorted(
        merged.loc[~found_mask, "team_name"].dropna().astype(str).unique().tolist()
    )

    non_model_eligible: list[str] = []
    if "is_model_eligible" in merged.columns:
        eligible_mask = merged["is_model_eligible"].fillna(False).astype(bool)
        non_model_eligible = sorted(
            merged.loc[found_mask & ~eligible_mask, "team_name"]
            .dropna()
            .astype(str)
            .unique()
            .tolist()
        )

    very_low_sample: list[str] = []
    if "sample_size_label" in merged.columns:
        very_low_sample = sorted(
            merged.loc[
                found_mask & (merged["sample_size_label"] == "very_low_sample"),
                "team_name",
            ]
            .dropna()
            .astype(str)
            .unique()
            .tolist()
        )

    duplicate_teams = _duplicate_team_names(scenario["team_name"])
    is_clean = (
        not duplicate_teams
        and not teams_missing
        and not non_model_eligible
        and not very_low_sample
    )
    return {
        "total_teams": int(len(scenario_df)),
        "teams_found_in_ratings": teams_found,
        "teams_missing_from_ratings": teams_missing,
        "non_model_eligible_teams": non_model_eligible,
        "very_low_sample_teams": very_low_sample,
        "duplicate_teams": duplicate_teams,
        "is_clean": is_clean,
        "errors": [],
    }


def get_model_eligible_teams(ratings_df: pd.DataFrame) -> pd.DataFrame:
    """Return model-eligible teams sorted by ranking_score descending."""
    rating_name_column = _rating_name_column(ratings_df)
    if rating_name_column is None or "is_model_eligible" not in ratings_df.columns:
        return pd.DataFrame(columns=ratings_df.columns)

    eligible = ratings_df[ratings_df["is_model_eligible"].fillna(False).astype(bool)].copy()
    if "ranking_score" in eligible.columns:
        eligible["ranking_score"] = pd.to_numeric(
            eligible["ranking_score"],
            errors="coerce",
        )
        eligible = eligible.sort_values(
            ["ranking_score", rating_name_column],
            ascending=[False, True],
            na_position="last",
        )
    else:
        eligible = eligible.sort_values(rating_name_column)

    return eligible.reset_index(drop=True)


def suggest_replacement_teams(
    scenario_df: pd.DataFrame,
    ratings_df: pd.DataFrame,
    limit: int = 20,
) -> pd.DataFrame:
    """Suggest model-eligible teams that are not already present in the scenario."""
    if "team_name" not in scenario_df.columns:
        return pd.DataFrame()

    rating_name_column = _rating_name_column(ratings_df)
    if rating_name_column is None:
        return pd.DataFrame()

    existing_teams = set(scenario_df["team_name"].dropna().astype(str))
    eligible = get_model_eligible_teams(ratings_df)
    if eligible.empty:
        return eligible

    suggestions = eligible[
        ~eligible[rating_name_column].astype(str).isin(existing_teams)
    ].copy()
    if "sample_size_label" in suggestions.columns:
        suggestions = suggestions[
            suggestions["sample_size_label"] != "very_low_sample"
        ].copy()
    if "ranking_score" in suggestions.columns:
        suggestions = suggestions.sort_values(
            ["ranking_score", rating_name_column],
            ascending=[False, True],
            na_position="last",
        )

    return suggestions.head(limit).reset_index(drop=True)


def _rating_name_column(ratings_df: pd.DataFrame) -> str | None:
    if "model_team_name" in ratings_df.columns:
        return "model_team_name"
    if "team_name" in ratings_df.columns:
        return "team_name"
    return None


def _unique_team_names(series: pd.Series) -> list[str]:
    return sorted(series.dropna().astype(str).unique().tolist())


def _duplicate_team_names(series: pd.Series) -> list[str]:
    return sorted(
        series.loc[series.duplicated()].dropna().astype(str).unique().tolist()
    )
