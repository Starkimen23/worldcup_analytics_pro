import numpy as np

from src.simulation.fast_match_sampler import (
    sample_many_scorelines_from_package,
    sample_match_outcome_mode,
)
from src.simulation.poisson_probability_cache import compute_match_probability_package


def test_favorite_mode_does_not_make_favorite_lose() -> None:
    package = compute_match_probability_package("France", "Team B", 2.3, 0.7)
    rng = np.random.default_rng(42)

    outcome = sample_match_outcome_mode(package, rng, mode="favorite")

    assert outcome["winner"] == "France"
    assert outcome["result_type"] == "team_a_win"


def test_favorite_mode_ignores_served_decision_layer_for_simulation() -> None:
    package = compute_match_probability_package("France", "Spain", 1.5, 1.1)
    package["team_a_win_probability"] = 0.42
    package["draw_probability"] = 0.34
    package["team_b_win_probability"] = 0.24
    package["decision_result_type"] = "draw"
    rng = np.random.default_rng(42)

    outcome = sample_match_outcome_mode(package, rng, mode="favorite")

    assert outcome["winner"] == "France"
    assert outcome["result_type"] == "team_a_win"
    assert outcome["upset_label"] == "Resultado esperado"
    assert "decision_policy" not in outcome
    assert "decision_result_type" not in outcome


def test_most_likely_mode_uses_most_likely_scoreline() -> None:
    package = compute_match_probability_package("France", "Spain", 1.4, 1.2)
    rng = np.random.default_rng(42)

    outcome = sample_match_outcome_mode(package, rng, mode="most_likely")

    assert f"{outcome['team_a_goals']}-{outcome['team_b_goals']}" == package["most_likely_scoreline"]


def test_monte_carlo_mode_can_return_varied_results() -> None:
    package = compute_match_probability_package("France", "Spain", 1.4, 1.2)
    rng = np.random.default_rng(42)

    scorelines = set()
    for _ in range(50):
        outcome = sample_match_outcome_mode(package, rng, mode="monte_carlo")
        scorelines.add((outcome["team_a_goals"], outcome["team_b_goals"]))

    assert len(scorelines) > 1


def test_sample_many_scorelines_returns_requested_count() -> None:
    package = compute_match_probability_package("France", "Spain", 1.4, 1.2)
    rng = np.random.default_rng(42)

    scores = sample_many_scorelines_from_package(package, 25, rng)

    assert len(scores) == 25
    assert {"team_a_goals", "team_b_goals"}.issubset(scores.columns)
