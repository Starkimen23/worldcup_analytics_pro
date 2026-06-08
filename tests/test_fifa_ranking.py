from __future__ import annotations

import pandas as pd

from src.fifa_ranking import (
    build_fifa_manual_template,
    load_fifa_ranking_csv,
    merge_fifa_with_model_ratings,
    normalize_team_name_for_fifa_merge,
    standardize_fifa_ranking_df,
    validate_fifa_ranking_df,
)


def test_normalize_team_name_for_fifa_merge():
    assert normalize_team_name_for_fifa_merge("  Côte d'Ivoire ") == "cote d ivoire"
    assert normalize_team_name_for_fifa_merge("USA") == "united states"
    assert normalize_team_name_for_fifa_merge(None) is None


def test_build_fifa_manual_template_creates_file(tmp_path):
    output_path = tmp_path / "fifa_mens_ranking_manual.csv"

    result = build_fifa_manual_template(output_path)

    assert result.exists()
    loaded = pd.read_csv(result)
    assert list(loaded.columns) == [
        "fifa_rank",
        "fifa_team_name",
        "fifa_points",
        "fifa_confederation",
        "fifa_last_updated",
        "fifa_source_url",
    ]


def test_validate_fifa_ranking_df_detects_missing_columns():
    validation = validate_fifa_ranking_df(pd.DataFrame({"fifa_team_name": ["Brazil"]}))

    assert validation["is_valid"] is False
    assert "fifa_rank" in validation["missing_columns"]
    assert "fifa_points" in validation["missing_columns"]


def test_standardize_fifa_ranking_df_converts_types():
    df = pd.DataFrame(
        {
            "fifa_rank": ["1"],
            "fifa_team_name": [" Argentina "],
            "fifa_points": ["1885.36"],
        }
    )

    standardized = standardize_fifa_ranking_df(df, source_url="https://inside.fifa.com/fifa-world-ranking/men")

    assert int(standardized.loc[0, "fifa_rank"]) == 1
    assert standardized.loc[0, "fifa_team_name"] == "Argentina"
    assert standardized.loc[0, "fifa_points"] == 1885.36
    assert standardized.loc[0, "fifa_team_key"] == "argentina"
    assert standardized.loc[0, "fifa_source_url"] == "https://inside.fifa.com/fifa-world-ranking/men"


def test_merge_fifa_with_model_ratings_matches_teams():
    model_df = pd.DataFrame(
        {
            "model_team_name": ["Brazil", "Germany"],
            "ranking_score": [90.0, 88.0],
        }
    )
    fifa_df = pd.DataFrame(
        {
            "fifa_rank": [5, 10],
            "fifa_team_name": ["Brazil", "Germany"],
            "fifa_points": [1776.0, 1700.0],
        }
    )

    merged = merge_fifa_with_model_ratings(model_df, fifa_df)

    assert set(merged["fifa_match_status"]) == {"matched"}
    assert "fifa_rank" in merged.columns
    assert merged.loc[merged["model_team_name"] == "Brazil", "fifa_points"].iloc[0] == 1776.0


def test_merge_fifa_with_model_ratings_marks_unmatched():
    model_df = pd.DataFrame({"model_team_name": ["Atlantis"], "ranking_score": [50.0]})
    fifa_df = pd.DataFrame(
        {
            "fifa_rank": [1],
            "fifa_team_name": ["Brazil"],
            "fifa_points": [1800.0],
        }
    )

    merged = merge_fifa_with_model_ratings(model_df, fifa_df)

    assert merged.loc[0, "fifa_match_status"] == "unmatched"
    assert pd.isna(merged.loc[0, "fifa_rank"])


def test_load_fifa_ranking_csv_loads_valid_file(tmp_path):
    path = tmp_path / "fifa.csv"
    pd.DataFrame(
        {
            "fifa_rank": [1],
            "fifa_team_name": ["Argentina"],
            "fifa_points": [1885.36],
        }
    ).to_csv(path, index=False)

    loaded = load_fifa_ranking_csv(path)

    assert loaded.loc[0, "fifa_team_name"] == "Argentina"
