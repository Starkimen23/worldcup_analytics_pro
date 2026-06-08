import pandas as pd

from src.model_ratings_v3 import (
    FIFA_WEIGHT,
    SUPPORTING_DATA_WEIGHT,
    build_model_ratings_v3,
)


def test_model_ratings_v3_is_fifa_dominant() -> None:
    v2 = pd.DataFrame(
        {
            "model_team_name": ["Fifa Leader", "Historic Giant"],
            "model_score_v2": [55.0, 100.0],
            "ranking_score": [50.0, 100.0],
            "reliability_score": [0.70, 1.0],
            "sample_size_label": ["medium_sample", "high_sample"],
        }
    )
    fifa = pd.DataFrame(
        {
            "fifa_rank": [1, 8],
            "fifa_team_name": ["Fifa Leader", "Historic Giant"],
            "fifa_points": [1900.0, 1650.0],
        }
    )
    elo = pd.DataFrame(
        {
            "team_name": ["Fifa Leader", "Historic Giant"],
            "elo_rating": [1600, 1800],
            "elo_rank": [12, 1],
            "elo_score_0_100": [60.0, 100.0],
        }
    )

    ratings = build_model_ratings_v3(v2, fifa_df=fifa, elo_df=elo)

    assert FIFA_WEIGHT == 0.95
    assert SUPPORTING_DATA_WEIGHT == 0.05
    assert ratings.iloc[0]["team_name"] == "Fifa Leader"
    assert "supporting_data_component" in ratings.columns


def test_supporting_data_changes_score_by_at_most_five_points_with_fifa() -> None:
    v2 = pd.DataFrame({"model_team_name": ["Team A"], "model_score_v2": [10.0], "ranking_score": [10.0]})
    fifa = pd.DataFrame({"fifa_rank": [1], "fifa_team_name": ["Team A"], "fifa_points": [1900.0]})
    elo = pd.DataFrame({"team_name": ["Team A"], "elo_rating": [1200], "elo_rank": [120], "elo_score_0_100": [0.0]})

    ratings = build_model_ratings_v3(v2, fifa_df=fifa, elo_df=elo)
    row = ratings.iloc[0]
    fifa_only_score = row["fifa_component"] * FIFA_WEIGHT

    assert abs(row["model_score_v3"] - fifa_only_score) <= 5.01


def test_missing_fifa_gets_insufficient_status() -> None:
    v2 = pd.DataFrame({"model_team_name": ["No FIFA"], "model_score_v2": [85.0], "ranking_score": [85.0]})

    ratings = build_model_ratings_v3(v2, fifa_df=pd.DataFrame(), elo_df=pd.DataFrame())

    assert ratings.loc[0, "model_score_v3_status"] == "insufficient_fifa_data"
    assert ratings.loc[0, "model_score_v3"] < ratings.loc[0, "supporting_data_component"]
