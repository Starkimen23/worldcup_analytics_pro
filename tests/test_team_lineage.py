import pandas as pd

from src.team_lineage import (
    aggregate_lineage_features,
    apply_team_lineage,
    assign_sample_size_label,
    build_model_team_ratings,
    compute_adjusted_power_rating,
    compute_ranking_score,
    compute_reliability_score,
    get_team_status,
    is_model_eligible,
    normalize_model_team_name,
)


def test_normalize_model_team_name_consolidates_west_germany() -> None:
    assert normalize_model_team_name("West Germany") == "Germany"
    assert normalize_model_team_name("Germany") == "Germany"


def test_get_team_status_marks_legacy_teams() -> None:
    assert get_team_status("Soviet Union") == "legacy"
    assert get_team_status("Yugoslavia") == "legacy"


def test_apply_team_lineage_adds_model_columns() -> None:
    dataframe = pd.DataFrame({"team_name": ["West Germany", "Brazil"]})

    result = apply_team_lineage(dataframe)

    assert "historical_team_name" in result.columns
    assert "model_team_name" in result.columns
    assert "team_status" in result.columns
    assert result.loc[0, "model_team_name"] == "Germany"


def test_aggregate_lineage_features_consolidates_germany_and_west_germany() -> None:
    features = pd.DataFrame(
        {
            "team_name": ["Germany", "West Germany", "Brazil"],
            "matches_played": [10, 20, 5],
            "wins": [6, 12, 4],
            "draws": [2, 4, 1],
            "losses": [2, 4, 0],
            "goals_for": [20, 40, 10],
            "goals_against": [10, 20, 3],
            "tournaments_played": [3, 5, 2],
            "first_tournament_year": [1994, 1954, 1930],
            "last_tournament_year": [2022, 1990, 2022],
        }
    )

    result = aggregate_lineage_features(features)
    germany = result[result["model_team_name"] == "Germany"].iloc[0]

    assert germany["matches_played"] == 30
    assert germany["wins"] == 18
    assert germany["win_rate"] == 0.6
    assert germany["first_tournament_year"] == 1954
    assert "West Germany" in germany["historical_sources"]


def test_compute_reliability_score_is_between_zero_and_one() -> None:
    assert 0 <= compute_reliability_score(0) <= 1
    assert 0 <= compute_reliability_score(10, 2) <= 1
    assert compute_reliability_score(100, 20) == 1


def test_compute_adjusted_power_rating_moves_low_sample_to_baseline() -> None:
    adjusted = compute_adjusted_power_rating(90, reliability_score=0.2)

    assert adjusted == 58


def test_assign_sample_size_label() -> None:
    assert assign_sample_size_label(50) == "high_sample"
    assert assign_sample_size_label(20) == "medium_sample"
    assert assign_sample_size_label(10) == "low_sample"
    assert assign_sample_size_label(3) == "very_low_sample"
    assert assign_sample_size_label(0) == "no_sample"


def test_is_model_eligible() -> None:
    assert is_model_eligible(10, "active") is True
    assert is_model_eligible(9, "active") is False
    assert is_model_eligible(100, "legacy") is False


def test_compute_ranking_score() -> None:
    assert compute_ranking_score(60, True) == 60
    assert compute_ranking_score(60, False) is None


def test_build_model_team_ratings_excludes_legacy_by_default() -> None:
    features = pd.DataFrame(
        {
            "team_name": ["Germany", "West Germany", "Soviet Union"],
            "matches_played": [10, 20, 10],
            "wins": [6, 12, 5],
            "draws": [2, 4, 2],
            "losses": [2, 4, 3],
            "goals_for": [20, 40, 15],
            "goals_against": [10, 20, 12],
            "goal_difference": [10, 20, 3],
            "win_rate": [0.6, 0.6, 0.5],
            "avg_goals_for": [2.0, 2.0, 1.5],
            "avg_goals_against": [1.0, 1.0, 1.2],
            "tournaments_played": [3, 5, 3],
            "first_tournament_year": [1994, 1954, 1958],
            "last_tournament_year": [2022, 1990, 1990],
            "titles": [1, 3, 0],
            "runner_up_finishes": [1, 2, 1],
            "third_place_finishes": [1, 1, 0],
            "fourth_place_finishes": [0, 0, 0],
            "penalty_kicks_taken": [5, 10, 0],
            "penalty_kicks_converted": [4, 8, 0],
            "penalty_conversion_rate": [0.8, 0.8, 0],
            "penalty_shootout_wins": [1, 2, 0],
        }
    )
    ratings = pd.DataFrame(
        {
            "team_name": ["Germany", "West Germany", "Soviet Union"],
            "matches_played": [10, 20, 10],
            "power_rating": [70, 80, 60],
        }
    )

    result = build_model_team_ratings(features, ratings)

    assert "Soviet Union" not in set(result["model_team_name"])
    assert "West Germany" not in set(result["model_team_name"])
    assert "Germany" in set(result["model_team_name"])


def test_build_model_team_ratings_keeps_very_low_sample_out_of_main_ranking() -> None:
    features = pd.DataFrame(
        {
            "team_name": ["Brazil", "Small Sample FC"],
            "matches_played": [50, 3],
            "wins": [35, 3],
            "draws": [5, 0],
            "losses": [10, 0],
            "goals_for": [100, 10],
            "goals_against": [40, 1],
            "goal_difference": [60, 9],
            "win_rate": [0.7, 1.0],
            "avg_goals_for": [2.0, 3.3333],
            "avg_goals_against": [0.8, 0.3333],
            "tournaments_played": [10, 1],
            "first_tournament_year": [1930, 2022],
            "last_tournament_year": [2022, 2022],
            "titles": [5, 0],
            "runner_up_finishes": [2, 0],
            "third_place_finishes": [2, 0],
            "fourth_place_finishes": [1, 0],
            "penalty_kicks_taken": [10, 0],
            "penalty_kicks_converted": [8, 0],
            "penalty_conversion_rate": [0.8, 0],
            "penalty_shootout_wins": [2, 0],
        }
    )

    result = build_model_team_ratings(features)
    main_ranking = result[result["is_model_eligible"]]

    assert "Small Sample FC" not in set(main_ranking["model_team_name"])
    small_sample = result[result["model_team_name"] == "Small Sample FC"].iloc[0]
    assert small_sample["sample_size_label"] == "very_low_sample"
    assert bool(small_sample["is_model_eligible"]) is False
    assert pd.isna(small_sample["ranking_score"])
