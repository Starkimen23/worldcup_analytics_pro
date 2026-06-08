import pandas as pd

from src.advanced_analytics import (
    compute_dark_horse_score,
    compute_favorite_risk_score,
    compute_team_tiers,
)


def _ratings() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "model_team_name": ["France", "Morocco", "Brazil", "Tiny FC"],
            "model_score_v2": [96, 80, 88, 72],
            "ranking_score": [70, 45, 90, 40],
            "reliability_score": [1.0, 0.8, 1.0, 0.2],
            "sample_size_label": ["high_sample", "medium_sample", "high_sample", "very_low_sample"],
            "model_score_v2_status": [
                "fifa_enhanced",
                "fifa_enhanced",
                "fifa_enhanced",
                "historical_fallback_no_fifa",
            ],
        }
    )


def test_dark_horse_score_returns_labels() -> None:
    result = compute_dark_horse_score(_ratings())

    assert "dark_horse_score" in result.columns
    assert "dark_horse_label" in result.columns
    assert set(result["dark_horse_label"]).issubset(
        {"Elite contender", "Strong dark horse", "Moderate upside", "Low upside"}
    )


def test_favorite_risk_score_returns_labels() -> None:
    result = compute_favorite_risk_score(_ratings())

    assert "favorite_risk_score" in result.columns
    assert "favorite_risk_label" in result.columns
    assert "High risk favorite" in set(result["favorite_risk_label"])


def test_team_tiers_uses_model_score_v2() -> None:
    result = compute_team_tiers(_ratings())

    france = result[result["team_name"] == "France"].iloc[0]
    assert france["team_tier"] == "Tier 1 — Title Favorites"


def test_advanced_analytics_tolerates_missing_columns() -> None:
    ratings = pd.DataFrame({"team_name": ["A", "B"], "ranking_score": [60, 50]})

    assert not compute_dark_horse_score(ratings).empty
    assert not compute_favorite_risk_score(ratings).empty
    assert not compute_team_tiers(ratings).empty
