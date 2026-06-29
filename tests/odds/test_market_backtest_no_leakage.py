import pandas as pd

from src.odds.metrics import check_predictions_no_market_features


def test_no_closing_as_feature_passes_for_expected_prediction_schema() -> None:
    predictions = pd.DataFrame(
        [
            {
                "match_id": 1,
                "match_date": "2022-01-01",
                "home_team": "A",
                "away_team": "B",
                "split": "test",
                "p_home_model": 0.5,
                "p_draw_model": 0.25,
                "p_away_model": 0.25,
                "y_true": "home_win",
                "model_name": "m",
                "model_version": "v",
            }
        ]
    )

    check = check_predictions_no_market_features(predictions)

    assert check.passed


def test_no_closing_as_feature_fails_for_market_columns() -> None:
    predictions = pd.DataFrame(
        [
            {
                "match_id": 1,
                "p_home_model": 0.5,
                "p_draw_model": 0.25,
                "p_away_model": 0.25,
                "y_true": "home_win",
                "closing_odds_home": 2.0,
            }
        ]
    )

    check = check_predictions_no_market_features(predictions)

    assert not check.passed
    assert "closing_odds_home" in check.reason
