from __future__ import annotations

import pandas as pd

from src.model_ratings_v2 import (
    DEFAULT_FIFA_WEIGHT,
    DEFAULT_HISTORICAL_WEIGHT,
    DEFAULT_RELIABILITY_WEIGHT,
    MODEL_SCORE_V2_FORMULA,
    assign_model_tier_v2,
    build_fifa_current_strength_score,
    build_historical_strength_score,
    build_model_score_v2,
    build_team_model_ratings_v2,
    min_max_scale,
)


def _sample_df() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "model_team_name": ["Brazil", "Germany", "Atlantis"],
            "ranking_score": [90.0, 80.0, 50.0],
            "adjusted_power_rating": [88.0, 78.0, 48.0],
            "reliability_score": [1.0, 0.8, 0.5],
            "fifa_points": [1800.0, 1700.0, pd.NA],
            "fifa_rank": [1, 2, pd.NA],
            "fifa_team_name": ["Brazil", "Germany", pd.NA],
            "fifa_match_status": ["matched", "matched", "unmatched"],
        }
    )


def test_min_max_scale_normal_values():
    result = min_max_scale(pd.Series([0, 5, 10]))

    assert result.tolist() == [0.0, 50.0, 100.0]


def test_min_max_scale_inverted():
    result = min_max_scale(pd.Series([0, 5, 10]), higher_is_better=False)

    assert result.tolist() == [100.0, 50.0, 0.0]


def test_fifa_current_strength_score_uses_fifa_points():
    scores = build_fifa_current_strength_score(_sample_df())

    assert scores.iloc[0] == 100.0
    assert scores.iloc[1] == 0.0
    assert pd.isna(scores.iloc[2])


def test_historical_strength_score_uses_ranking_score():
    scores = build_historical_strength_score(_sample_df())

    assert scores.iloc[0] == 100.0
    assert scores.iloc[2] == 0.0


def test_model_score_v2_weights_fifa_and_history():
    df = _sample_df()
    df["fifa_current_strength_score"] = build_fifa_current_strength_score(df)
    df["historical_strength_score"] = build_historical_strength_score(df)

    scores = build_model_score_v2(df)

    expected_brazil = (
        100 * DEFAULT_FIFA_WEIGHT
        + 100 * DEFAULT_HISTORICAL_WEIGHT
        + 100 * DEFAULT_RELIABILITY_WEIGHT
    )
    assert scores.iloc[0] == expected_brazil


def test_build_team_model_ratings_v2_statuses_and_fallback():
    result = build_team_model_ratings_v2(_sample_df())
    statuses = dict(zip(result["model_team_name"], result["model_score_v2_status"]))

    assert statuses["Brazil"] == "fifa_enhanced"
    assert statuses["Germany"] == "fifa_enhanced"
    assert statuses["Atlantis"] == "historical_fallback_no_fifa"


def test_build_team_model_ratings_v2_no_elo_column_and_preserves_fifa_points():
    df = _sample_df()
    original_points = df["fifa_points"].copy()

    result = build_team_model_ratings_v2(df)

    assert "elo_rating" not in result.columns
    assert df["fifa_points"].equals(original_points)


def test_assign_model_tier_v2():
    assert assign_model_tier_v2(90) == "Elite"
    assert assign_model_tier_v2(80) == "Contender"
    assert assign_model_tier_v2(70) == "Strong"
    assert assign_model_tier_v2(60) == "Competitive"
    assert assign_model_tier_v2(50) == "Developing"
    assert assign_model_tier_v2(30) == "Long Shot"
    assert assign_model_tier_v2(pd.NA) == "Unrated"


def test_build_team_model_ratings_v2_sorted_descending():
    result = build_team_model_ratings_v2(_sample_df())

    assert result.iloc[0]["model_team_name"] == "Brazil"
    assert result["model_score_v2"].is_monotonic_decreasing


def test_model_score_v2_is_fifa_heavy_for_current_strength():
    df = pd.DataFrame(
        {
            "model_team_name": ["Current Leader", "Historical Giant"],
            "ranking_score": [50.0, 100.0],
            "adjusted_power_rating": [50.0, 100.0],
            "reliability_score": [1.0, 1.0],
            "fifa_points": [1900.0, 1700.0],
            "fifa_match_status": ["matched", "matched"],
        }
    )

    result = build_team_model_ratings_v2(df)

    assert result.iloc[0]["model_team_name"] == "Current Leader"


def test_output_includes_formula_metadata_columns():
    result = build_team_model_ratings_v2(_sample_df())

    assert (result["fifa_weight"] == DEFAULT_FIFA_WEIGHT).all()
    assert (result["historical_weight"] == DEFAULT_HISTORICAL_WEIGHT).all()
    assert (result["reliability_weight"] == DEFAULT_RELIABILITY_WEIGHT).all()
    assert (result["model_score_v2_formula"] == MODEL_SCORE_V2_FORMULA).all()
