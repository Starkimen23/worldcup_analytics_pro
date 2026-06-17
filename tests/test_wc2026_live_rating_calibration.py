import pandas as pd

from scripts.calibrate_wc2026_live_ratings import (
    BASE_SCORE_COLUMN,
    LIVE_ADJUSTMENT_COLUMN,
    calibrate_ratings,
)


def test_wc2026_live_rating_calibration_is_bounded_and_idempotent() -> None:
    ratings = pd.DataFrame(
        [
            {"team_name": "Favorite", "model_team_name": "Favorite", "model_score_v31": 90.0, "model_score_v31_rank": 1},
            {"team_name": "Underdog", "model_team_name": "Underdog", "model_score_v31": 60.0, "model_score_v31_rank": 2},
        ]
    )
    live = pd.DataFrame(
        [
            {
                "home_team": "Underdog",
                "away_team": "Favorite",
                "home_score": 2,
                "away_score": 0,
            }
        ]
    )

    calibrated, diagnostics = calibrate_ratings(ratings, live, k_factor=3.0, max_adjustment=2.0)
    recalibrated, _ = calibrate_ratings(calibrated, live, k_factor=3.0, max_adjustment=2.0)

    underdog = calibrated.loc[calibrated["team_name"] == "Underdog"].iloc[0]
    favorite = calibrated.loc[calibrated["team_name"] == "Favorite"].iloc[0]

    assert underdog[BASE_SCORE_COLUMN] == 60.0
    assert favorite[BASE_SCORE_COLUMN] == 90.0
    assert underdog[LIVE_ADJUSTMENT_COLUMN] > 0
    assert favorite[LIVE_ADJUSTMENT_COLUMN] < 0
    assert underdog[LIVE_ADJUSTMENT_COLUMN] <= 2.0
    assert favorite[LIVE_ADJUSTMENT_COLUMN] >= -2.0
    assert diagnostics[LIVE_ADJUSTMENT_COLUMN].abs().max() <= 2.0
    pd.testing.assert_series_equal(calibrated["model_score_v31"], recalibrated["model_score_v31"])
