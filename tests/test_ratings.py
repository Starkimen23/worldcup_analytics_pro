import pandas as pd

from src.ratings import (
    assign_rating_tier,
    build_internal_team_ratings,
    min_max_scale,
    safe_rate,
    save_team_ratings,
)


def test_min_max_scale_with_normal_values() -> None:
    result = min_max_scale(pd.Series([0, 5, 10]))

    assert result.tolist() == [0, 50, 100]


def test_min_max_scale_with_lower_is_better() -> None:
    result = min_max_scale(pd.Series([0, 5, 10]), higher_is_better=False)

    assert result.tolist() == [100, 50, 0]


def test_min_max_scale_with_constant_series() -> None:
    result = min_max_scale(pd.Series([5, 5, 5]))

    assert result.tolist() == [50, 50, 50]


def test_safe_rate_avoids_division_by_zero() -> None:
    assert safe_rate(10, 0) == 0
    assert safe_rate(10, 2) == 5


def test_assign_rating_tier() -> None:
    assert assign_rating_tier(90) == "Elite"
    assert assign_rating_tier(75) == "Strong"
    assert assign_rating_tier(60) == "Competitive"
    assert assign_rating_tier(45) == "Developing"
    assert assign_rating_tier(20) == "Long Shot"
    assert assign_rating_tier(None) == "Unrated"


def test_build_internal_team_ratings_returns_dataframe_with_power_rating() -> None:
    features = pd.DataFrame(
        {
            "team_id": ["T-01", "T-02"],
            "team_name": ["Brazil", "Argentina"],
            "matches_played": [100, 80],
            "goals_for": [220, 150],
            "goals_against": [80, 90],
            "goal_difference": [140, 60],
            "win_rate": [0.70, 0.55],
            "avg_goals_for": [2.2, 1.875],
            "avg_goals_against": [0.8, 1.125],
            "tournaments_played": [20, 18],
            "titles": [5, 3],
            "runner_up_finishes": [2, 3],
            "third_place_finishes": [2, 0],
            "fourth_place_finishes": [1, 0],
            "penalty_kicks_taken": [10, 4],
            "penalty_conversion_rate": [0.8, 0.5],
            "penalty_shootout_wins": [3, 1],
        }
    )

    ratings = build_internal_team_ratings(features)

    assert isinstance(ratings, pd.DataFrame)
    assert "power_rating" in ratings.columns
    assert len(ratings) == 2


def test_build_internal_team_ratings_does_not_include_external_rating_columns() -> None:
    features = pd.DataFrame(
        {
            "team_id": ["T-01"],
            "team_name": ["Brazil"],
            "matches_played": [10],
        }
    )

    ratings = build_internal_team_ratings(features)

    forbidden_columns = {"fifa_points", "fifa_rank", "elo_rating"}
    assert forbidden_columns.isdisjoint(set(ratings.columns))


def test_save_team_ratings_writes_file(tmp_path) -> None:
    ratings = pd.DataFrame({"team_id": ["T-01"], "power_rating": [90.0]})
    output_path = tmp_path / "team_internal_ratings.csv"

    saved_path = save_team_ratings(ratings, output_path)

    assert saved_path == output_path
    assert output_path.exists()
