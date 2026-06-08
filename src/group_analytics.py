"""Group-level analytics for custom and sample World Cup scenarios."""

from __future__ import annotations

import re

import pandas as pd

from src.fifa_ranking import normalize_team_name_for_fifa_merge


def compute_group_strength(
    scenario_df: pd.DataFrame,
    ratings_df: pd.DataFrame,
) -> pd.DataFrame:
    """Compute group difficulty and parity from scenario teams and ratings."""
    merged = _merge_scenario_ratings(scenario_df, ratings_df)
    if merged.empty:
        return pd.DataFrame(
            columns=[
                "group_name",
                "team_count",
                "average_model_score",
                "max_model_score",
                "min_model_score",
                "group_parity_score",
                "group_difficulty_score",
                "group_difficulty_label",
            ]
        )

    grouped = (
        merged.groupby("group_name", as_index=False)
        .agg(
            team_count=("team_name", "count"),
            average_model_score=("group_model_score", "mean"),
            max_model_score=("group_model_score", "max"),
            min_model_score=("group_model_score", "min"),
        )
        .fillna(0)
    )
    spread = grouped["max_model_score"] - grouped["min_model_score"]
    grouped["group_parity_score"] = (100 - spread).clip(0, 100).round(2)
    grouped["group_difficulty_score"] = (
        grouped["average_model_score"] * 0.70
        + grouped["max_model_score"] * 0.20
        + grouped["group_parity_score"] * 0.10
    ).round(2)
    grouped["group_difficulty_label"] = grouped["group_difficulty_score"].map(
        _group_difficulty_label
    )
    return grouped.sort_values(
        ["group_difficulty_score", "group_name"],
        ascending=[False, True],
    ).reset_index(drop=True)


def compute_team_group_context(
    scenario_df: pd.DataFrame,
    ratings_df: pd.DataFrame,
) -> pd.DataFrame:
    """Compute each team's relative strength within its group."""
    merged = _merge_scenario_ratings(scenario_df, ratings_df)
    if merged.empty:
        return pd.DataFrame(
            columns=[
                "team_name",
                "group_name",
                "group_model_score",
                "group_average_score",
                "relative_group_strength",
                "group_rank_by_model",
                "projected_group_status",
            ]
        )

    merged["group_average_score"] = merged.groupby("group_name")["group_model_score"].transform(
        "mean"
    )
    merged["relative_group_strength"] = (
        merged["group_model_score"] - merged["group_average_score"]
    ).round(2)
    merged = merged.sort_values(
        ["group_name", "group_model_score", "team_name"],
        ascending=[True, False, True],
    )
    merged["group_rank_by_model"] = merged.groupby("group_name").cumcount() + 1
    merged["projected_group_status"] = merged["group_rank_by_model"].map(
        _projected_group_status
    )
    columns = [
        "team_name",
        "group_name",
        "group_model_score",
        "group_average_score",
        "relative_group_strength",
        "group_rank_by_model",
        "projected_group_status",
    ]
    return merged[columns].reset_index(drop=True)


def _merge_scenario_ratings(scenario_df: pd.DataFrame, ratings_df: pd.DataFrame) -> pd.DataFrame:
    if scenario_df.empty or ratings_df.empty:
        return pd.DataFrame()
    scenario = scenario_df.copy()
    ratings = ratings_df.copy()
    if "team_name" not in scenario.columns:
        return pd.DataFrame()
    if "model_team_name" not in ratings.columns and "team_name" in ratings.columns:
        ratings["model_team_name"] = ratings["team_name"]
    if "model_team_name" not in ratings.columns:
        return pd.DataFrame()
    score_column = "model_score_v3" if "model_score_v3" in ratings.columns else "model_score_v2" if "model_score_v2" in ratings.columns else "ranking_score"
    if score_column not in ratings.columns:
        ratings[score_column] = 0

    scenario["_team_key"] = scenario["team_name"].map(_team_key)
    ratings["_team_key"] = ratings["model_team_name"].map(_team_key)
    ratings["group_model_score"] = pd.to_numeric(ratings[score_column], errors="coerce")
    return scenario.merge(
        ratings[["_team_key", "group_model_score"]],
        on="_team_key",
        how="left",
    )


def _team_key(value: object) -> str | None:
    key = normalize_team_name_for_fifa_merge(value)
    if key:
        return key
    if value is None or pd.isna(value):
        return None
    text = str(value).casefold().strip()
    text = re.sub(r"[^a-z0-9]+", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def _group_difficulty_label(score: float) -> str:
    if score >= 82:
        return "Group of Death"
    if score >= 72:
        return "Very Hard"
    if score >= 60:
        return "Balanced"
    if score >= 48:
        return "Moderate"
    return "Soft"


def _projected_group_status(rank: int) -> str:
    if rank == 1:
        return "Favorite to win group"
    if rank == 2:
        return "Likely knockout qualifier"
    if rank == 3:
        return "At risk"
    return "Long shot"
