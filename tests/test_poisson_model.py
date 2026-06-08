import pandas as pd
import pytest

from src.models.poisson import PoissonGoalModel


def _mock_model_ratings() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "model_team_name": ["Brazil", "Germany", "Small Sample FC"],
            "avg_goals_for": [2.1, 2.0, 3.0],
            "avg_goals_against": [0.9, 1.1, 2.0],
            "adjusted_power_rating": [88.0, 84.0, 49.0],
            "ranking_score": [88.0, 84.0, None],
            "matches_played": [100, 90, 3],
            "is_model_eligible": [True, True, False],
            "sample_size_label": ["high_sample", "high_sample", "very_low_sample"],
            "fifa_points": [1, 9999, 5000],
            "fifa_rank": [1, 2, 3],
            "elo_rating": [1000, 2000, 3000],
        }
    )


def test_poisson_goal_model_can_fit() -> None:
    model = PoissonGoalModel().fit(_mock_model_ratings())

    assert model._is_fitted is True


def test_predict_expected_goals_returns_positive_values() -> None:
    model = PoissonGoalModel().fit(_mock_model_ratings())

    expected = model.predict_expected_goals("Brazil", "Germany")

    assert expected["expected_goals_team_a"] > 0
    assert expected["expected_goals_team_b"] > 0
    assert expected["expected_goals_team_a"] <= model.max_expected_goals
    assert expected["expected_goals_team_b"] <= model.max_expected_goals


def test_predict_score_matrix_generates_probabilities() -> None:
    model = PoissonGoalModel(max_goals=12).fit(_mock_model_ratings())

    matrix = model.predict_score_matrix("Brazil", "Germany")

    assert {"team_a_goals", "team_b_goals", "probability"}.issubset(matrix.columns)
    assert len(matrix) == 169
    assert 0.99 <= matrix["probability"].sum() <= 1.0


def test_predict_match_probabilities_returns_1x2_probabilities() -> None:
    model = PoissonGoalModel(max_goals=12).fit(_mock_model_ratings())

    prediction = model.predict_match_probabilities("Brazil", "Germany")
    total = (
        prediction["prob_team_a_win"]
        + prediction["prob_draw"]
        + prediction["prob_team_b_win"]
    )

    assert "prob_team_a_win" in prediction
    assert "prob_draw" in prediction
    assert "prob_team_b_win" in prediction
    assert "total_expected_goals" in prediction
    assert "calibration_note" in prediction
    assert "model_parameters" in prediction
    assert abs(total - 1) < 0.01


def test_rating_adjustments_stay_within_limits() -> None:
    model = PoissonGoalModel().fit(_mock_model_ratings())

    expected = model.predict_expected_goals("Brazil", "Small Sample FC")

    assert model.min_rating_adjustment <= expected["rating_adjustment_team_a"]
    assert expected["rating_adjustment_team_a"] <= model.max_rating_adjustment
    assert model.min_rating_adjustment <= expected["rating_adjustment_team_b"]
    assert expected["rating_adjustment_team_b"] <= model.max_rating_adjustment


def test_strong_team_match_total_expected_goals_is_not_absurdly_high() -> None:
    model = PoissonGoalModel().fit(_mock_model_ratings())

    prediction = model.predict_match_probabilities("Brazil", "Germany")

    assert prediction["total_expected_goals"] < 4.5


def test_predict_raises_value_error_for_missing_team() -> None:
    model = PoissonGoalModel().fit(_mock_model_ratings())

    with pytest.raises(ValueError, match="Team not found in model ratings"):
        model.predict("Brazil", "Atlantis")


def test_get_team_strength_returns_expected_fields() -> None:
    model = PoissonGoalModel().fit(_mock_model_ratings())

    strength = model.get_team_strength("Brazil")

    assert strength["model_team_name"] == "Brazil"
    assert strength["adjusted_power_rating"] == 88
    assert strength["is_model_eligible"] is True
    assert strength["sample_size_label"] == "high_sample"


def test_model_drops_external_rating_columns() -> None:
    model = PoissonGoalModel().fit(_mock_model_ratings())

    forbidden_columns = {"fifa_points", "fifa_rank", "elo_rating"}
    assert forbidden_columns.isdisjoint(set(model.team_table.columns))


def test_prediction_includes_disclaimer_and_methodology_note() -> None:
    model = PoissonGoalModel().fit(_mock_model_ratings())

    prediction = model.predict("Brazil", "Small Sample FC")

    assert prediction["disclaimer"]
    assert prediction["methodology_note"]
    assert prediction["calibration_note"]
    assert prediction["warnings"] == ["One or both teams have limited sample size."]
