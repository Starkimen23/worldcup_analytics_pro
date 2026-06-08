import pandas as pd

from src.model_ratings_v3 import FIFA_WEIGHT, SUPPORTING_DATA_WEIGHT, build_model_ratings_v3


def test_v3_enrichment_adds_columns_without_changing_fifa_dominance() -> None:
    v2 = pd.DataFrame(
        {
            "model_team_name": ["France", "Brazil"],
            "model_score_v2": [80.0, 95.0],
            "ranking_score": [80.0, 95.0],
            "reliability_score": [0.9, 1.0],
            "sample_size_label": ["high_sample", "high_sample"],
        }
    )
    fifa = pd.DataFrame(
        {
            "fifa_rank": [1, 6],
            "fifa_team_name": ["France", "Brazil"],
            "fifa_points": [1900.0, 1700.0],
        }
    )
    elo = pd.DataFrame(
        {
            "team_name": ["France", "Brazil"],
            "elo_rating": [1700, 1800],
            "elo_rank": [2, 1],
            "elo_score_0_100": [70.0, 100.0],
        }
    )
    xg = pd.DataFrame({"team_name": ["Brazil"], "recent_xg_score": [100.0], "xg_coverage_score": [100.0]})
    market = pd.DataFrame({"team_name": ["Brazil"], "market_value_score": [100.0], "market_value_coverage_score": [100.0]})

    ratings = build_model_ratings_v3(v2, fifa_df=fifa, elo_df=elo, xg_features_df=xg, market_value_features_df=market)

    assert FIFA_WEIGHT == 0.95
    assert SUPPORTING_DATA_WEIGHT == 0.05
    assert {"recent_xg_score", "market_value_score", "enrichment_coverage_score"}.issubset(ratings.columns)
    assert ratings.iloc[0]["team_name"] == "France"
    brazil = ratings[ratings["team_name"] == "Brazil"].iloc[0]
    assert brazil["model_score_v3_status"] == "fifa_dominant_full_enrichment"
    assert abs(brazil["model_score_v3"] - brazil["fifa_component"] * FIFA_WEIGHT) <= 5.01


def test_v3_enrichment_partial_status() -> None:
    v2 = pd.DataFrame({"model_team_name": ["Team A"], "model_score_v2": [70.0], "ranking_score": [70.0]})
    fifa = pd.DataFrame({"fifa_rank": [10], "fifa_team_name": ["Team A"], "fifa_points": [1600.0]})
    xg = pd.DataFrame({"team_name": ["Team A"], "recent_xg_score": [60.0], "xg_coverage_score": [80.0]})

    ratings = build_model_ratings_v3(v2, fifa_df=fifa, xg_features_df=xg, market_value_features_df=pd.DataFrame())

    assert ratings.loc[0, "model_score_v3_status"] == "fifa_dominant_missing_market_value"
