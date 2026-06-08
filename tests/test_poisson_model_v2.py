import pandas as pd

from backend.services.model_service import (
    BASELINE_POISSON_PARAMETERS,
    ENSEMBLE_POISSON_PARAMETERS,
    FIFA_WEIGHTED_POISSON_PARAMETERS,
    get_model_calibration_profile,
)
from scripts.compare_model_versions import compare_model_versions
from src.models.poisson import PoissonGoalModel


def _ratings_with_v2() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "model_team_name": ["France", "Brazil", "Fallback FC"],
            "avg_goals_for": [1.9, 2.1, 1.2],
            "avg_goals_against": [0.8, 1.0, 1.4],
            "adjusted_power_rating": [82.0, 90.0, 52.0],
            "ranking_score": [80.0, 92.0, 48.0],
            "model_score_v2": [96.0, 88.0, None],
            "matches_played": [80, 100, 20],
            "is_model_eligible": [True, True, True],
            "sample_size_label": ["high_sample", "high_sample", "medium_sample"],
        }
    )


def test_poisson_model_uses_model_score_v2_when_requested() -> None:
    model = PoissonGoalModel(
        rating_column="model_score_v2",
        fallback_rating_columns=["ranking_score", "adjusted_power_rating"],
        model_version="fifa_weighted_v2",
    ).fit(_ratings_with_v2())

    strength = model.get_team_strength("France")
    prediction = model.predict("France", "Brazil")

    assert strength["rating_used"] == "model_score_v2"
    assert strength["rating_value"] == 96
    assert prediction["model_version"] == "fifa_weighted_v2"
    assert prediction["rating_column_used"] == "model_score_v2"


def test_poisson_model_falls_back_when_model_score_v2_missing() -> None:
    model = PoissonGoalModel(
        rating_column="model_score_v2",
        fallback_rating_columns=["ranking_score", "adjusted_power_rating"],
        model_version="fifa_weighted_v2",
    ).fit(_ratings_with_v2())

    strength = model.get_team_strength("Fallback FC")
    prediction = model.predict("Fallback FC", "France")

    assert strength["rating_used"] == "ranking_score"
    assert strength["rating_value"] == 48
    assert prediction["rating_column_used"] == "ranking_score/model_score_v2"


def test_baseline_v1_uses_historical_rating_columns() -> None:
    model = PoissonGoalModel(
        rating_column="ranking_score",
        fallback_rating_columns=["adjusted_power_rating"],
        model_version="baseline_v1",
    ).fit(_ratings_with_v2())

    strength = model.get_team_strength("Brazil")

    assert strength["rating_used"] == "ranking_score"
    assert strength["rating_value"] == 92


def test_model_version_calibration_profiles_keep_baseline_intact() -> None:
    baseline = get_model_calibration_profile("baseline_v1")

    assert baseline == BASELINE_POISSON_PARAMETERS
    assert baseline["baseline_goals"] == 1.20
    assert baseline["attack_weight"] == 0.60
    assert baseline["defense_weight"] == 0.40
    assert baseline["rating_weight"] == 0.20
    assert baseline["min_rating_adjustment"] == 0.75
    assert baseline["max_rating_adjustment"] == 1.25


def test_fifa_weighted_v2_calibration_is_more_rating_sensitive() -> None:
    baseline = get_model_calibration_profile("baseline_v1")
    fifa_weighted = get_model_calibration_profile("fifa_weighted_v2")

    assert fifa_weighted == FIFA_WEIGHTED_POISSON_PARAMETERS
    assert fifa_weighted["rating_weight"] > baseline["rating_weight"]
    assert fifa_weighted["attack_weight"] < baseline["attack_weight"]
    assert fifa_weighted["defense_weight"] < baseline["defense_weight"]
    assert fifa_weighted["min_rating_adjustment"] < baseline["min_rating_adjustment"]
    assert fifa_weighted["max_rating_adjustment"] > baseline["max_rating_adjustment"]


def test_fifa_weighted_v2_has_larger_effect_with_large_rating_gap() -> None:
    baseline = PoissonGoalModel(
        **BASELINE_POISSON_PARAMETERS,
        rating_column="ranking_score",
        fallback_rating_columns=["adjusted_power_rating"],
        model_version="baseline_v1",
    ).fit(_ratings_with_v2())
    fifa_weighted = PoissonGoalModel(
        **FIFA_WEIGHTED_POISSON_PARAMETERS,
        rating_column="model_score_v2",
        fallback_rating_columns=["ranking_score", "adjusted_power_rating"],
        model_version="fifa_weighted_v2",
    ).fit(_ratings_with_v2())

    baseline_prediction = baseline.predict("France", "Brazil")
    fifa_prediction = fifa_weighted.predict("France", "Brazil")

    assert fifa_prediction["prob_team_a_win"] > baseline_prediction["prob_team_a_win"]
    assert fifa_prediction["rating_adjustment_team_a"] > baseline_prediction["rating_adjustment_team_a"]
    assert fifa_prediction["total_expected_goals"] <= (
        fifa_weighted.max_expected_goals * 2
    )


def test_fifa_weighted_v2_output_includes_parameters_and_rating_metadata() -> None:
    model = PoissonGoalModel(
        **FIFA_WEIGHTED_POISSON_PARAMETERS,
        rating_column="model_score_v2",
        fallback_rating_columns=["ranking_score", "adjusted_power_rating"],
        model_version="fifa_weighted_v2",
    ).fit(_ratings_with_v2())

    prediction = model.predict("France", "Brazil")
    total_probability = (
        prediction["prob_team_a_win"]
        + prediction["prob_draw"]
        + prediction["prob_team_b_win"]
    )

    assert "model_parameters" in prediction
    assert prediction["model_parameters"]["rating_weight"] == 0.95
    assert prediction["rating_column_used"] == "model_score_v2"
    assert 0.99 <= total_probability <= 1.01
    assert prediction["expected_goals_team_a"] <= model.max_expected_goals
    assert prediction["expected_goals_team_b"] <= model.max_expected_goals


def test_ensemble_v3_uses_model_score_v3_when_requested() -> None:
    ratings = _ratings_with_v2()
    ratings["model_score_v3"] = [99.0, 84.0, None]
    model = PoissonGoalModel(
        **ENSEMBLE_POISSON_PARAMETERS,
        rating_column="model_score_v3",
        fallback_rating_columns=["model_score_v2", "ranking_score", "adjusted_power_rating"],
        model_version="ensemble_v3",
    ).fit(ratings)

    prediction = model.predict("France", "Brazil")

    assert prediction["model_version"] == "ensemble_v3"
    assert prediction["rating_column_used"] == "model_score_v3"
    assert prediction["model_parameters"]["rating_weight"] == ENSEMBLE_POISSON_PARAMETERS["rating_weight"]


def test_compare_model_versions_function_is_importable() -> None:
    comparisons = compare_model_versions([("Brazil", "Germany")])

    assert len(comparisons) == 1
    assert comparisons[0]["team_a"] == "Brazil"
    assert "baseline_v1" in comparisons[0]
    assert "fifa_weighted_v2" in comparisons[0]
