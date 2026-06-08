from src.simulation.vectorized_poisson import (
    simulate_many_poisson_matches_numpy,
    simulate_poisson_match_numpy,
)


def test_vectorized_poisson_match_probabilities_sum_to_one() -> None:
    result = simulate_poisson_match_numpy(1.4, 1.1, n_simulations=5000, random_seed=7)

    total = (
        result["team_a_win_probability"]
        + result["draw_probability"]
        + result["team_b_win_probability"]
    )

    assert abs(total - 1.0) < 0.01
    assert result["backend_used"] == "cpu_numpy"


def test_vectorized_many_poisson_matches_returns_one_result_per_match() -> None:
    results = simulate_many_poisson_matches_numpy(
        [1.1, 1.5, 1.8],
        [1.0, 1.2, 0.9],
        n_simulations=1000,
        random_seed=7,
    )

    assert len(results) == 3
    assert all("scoreline_distribution" in result for result in results)
