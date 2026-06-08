import numpy as np

from src.simulation.poisson_probability_cache import (
    build_match_probability_cache,
    compute_match_probability_package,
    get_match_package_from_cache,
    poisson_score_matrix,
)


def test_poisson_score_matrix_sums_to_one() -> None:
    matrix = poisson_score_matrix(1.6, 1.2, max_goals=10)

    assert matrix.shape == (11, 11)
    assert np.isclose(matrix.sum(), 1.0)


def test_match_probability_package_has_consistent_1x2_probabilities() -> None:
    package = compute_match_probability_package("France", "Spain", 1.7, 1.4)
    total = (
        package["team_a_win_probability"]
        + package["draw_probability"]
        + package["team_b_win_probability"]
    )

    assert abs(total - 1.0) < 0.001
    assert package["most_likely_scoreline"]
    assert len(package["flattened_probabilities"]) == 121


def test_probability_cache_resolves_matchup_packages() -> None:
    cache = build_match_probability_cache(["France", "Spain"], model_version="ensemble_v3", max_goals=8)

    package = get_match_package_from_cache(cache, "France", "Spain")

    assert len(cache["packages"]) >= 2
    assert package["team_a"] == "France"
    assert package["team_b"] == "Spain"
    assert package["max_goals"] == 8
