import pandas as pd

from src.model_ratings_v31 import build_model_ratings_v31


def test_v31_falls_back_to_v3_without_advanced_coverage() -> None:
    ratings = pd.DataFrame(
        {
            "team_name": ["France", "Brazil"],
            "model_team_name": ["France", "Brazil"],
            "model_score_v3": [99.0, 95.0],
        }
    )

    result = build_model_ratings_v31(ratings)

    assert result["model_score_v31"].tolist() == [99.0, 95.0]
    assert set(result["model_score_v31_status"]) == {"fallback_v3_no_advanced_coverage"}


def test_v31_uses_real_advanced_signal_when_available() -> None:
    ratings = pd.DataFrame(
        {
            "team_name": ["France"],
            "model_team_name": ["France"],
            "model_score_v3": [90.0],
        }
    )
    xg = pd.DataFrame({"team_name": ["France"], "recent_xg_score": [100.0]})

    result = build_model_ratings_v31(ratings, xg_features_df=xg)

    assert result.loc[0, "model_score_v31"] == 91.0
    assert result.loc[0, "model_score_v31_status"] == "v31_xg_enriched_missing_market"
