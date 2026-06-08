import pandas as pd

from src.model_ratings_v3 import build_model_ratings_v3


def test_model_ratings_v3_builds_full_ensemble() -> None:
    v2 = pd.DataFrame(
        {
            "model_team_name": ["France", "Brazil"],
            "model_score_v2": [98.0, 88.0],
            "ranking_score": [82.0, 95.0],
            "reliability_score": [0.95, 0.9],
            "sample_size_label": ["high_sample", "high_sample"],
            "avg_goals_for": [1.8, 2.0],
            "avg_goals_against": [0.8, 1.0],
            "adjusted_power_rating": [90, 95],
            "matches_played": [80, 100],
            "is_model_eligible": [True, True],
        }
    )
    fifa = pd.DataFrame(
        {
            "fifa_rank": [1, 6],
            "fifa_team_name": ["France", "Brazil"],
            "fifa_points": [1900.0, 1720.0],
        }
    )
    elo = pd.DataFrame(
        {
            "team_name": ["France", "Brazil"],
            "elo_rating": [1750, 1680],
            "elo_rank": [1, 2],
            "elo_score_0_100": [100, 70],
        }
    )

    ratings = build_model_ratings_v3(v2, fifa_df=fifa, elo_df=elo)

    assert "model_score_v3" in ratings.columns
    assert ratings.loc[ratings["team_name"] == "France", "model_score_v3_status"].iloc[0] == "fifa_dominant_full_data"
    assert ratings.iloc[0]["team_name"] == "France"


def test_model_ratings_v3_tolerates_missing_elo() -> None:
    v2 = pd.DataFrame(
        {
            "model_team_name": ["Team A"],
            "model_score_v2": [75.0],
            "ranking_score": [70.0],
            "reliability_score": [0.8],
            "sample_size_label": ["medium_sample"],
        }
    )
    fifa = pd.DataFrame({"fifa_rank": [20], "fifa_team_name": ["Team A"], "fifa_points": [1500.0]})

    ratings = build_model_ratings_v3(v2, fifa_df=fifa, elo_df=None)

    assert ratings.loc[0, "model_score_v3_status"] == "fifa_dominant_missing_elo"
    assert pd.notna(ratings.loc[0, "model_score_v3"])


def test_model_ratings_v3_uses_aliases_for_fifa_rows() -> None:
    v2 = pd.DataFrame({"model_team_name": ["USA"], "model_score_v2": [80.0], "ranking_score": [78.0]})
    fifa = pd.DataFrame({"fifa_rank": [10], "fifa_team_name": ["United States"], "fifa_points": [1650.0]})
    aliases = pd.DataFrame({"source_name": ["United States"], "canonical_name": ["USA"]})

    ratings = build_model_ratings_v3(v2, fifa_df=fifa, aliases_df=aliases)

    assert ratings.loc[0, "fifa_team_name"] == "United States"
    assert ratings.loc[0, "model_score_v3_status"] == "fifa_dominant_missing_elo"
