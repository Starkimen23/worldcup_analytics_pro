import pandas as pd

from src.models.poisson import PoissonGoalModel
from src.simulation.match_simulator import (
    SIMULATION_COLUMNS,
    MonteCarloMatchSimulator,
)


def _ratings() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "model_team_name": ["Brazil", "Germany"],
            "avg_goals_for": [2.1, 2.0],
            "avg_goals_against": [0.9, 1.1],
            "adjusted_power_rating": [88.0, 84.0],
            "ranking_score": [88.0, 84.0],
            "matches_played": [100, 90],
            "is_model_eligible": [True, True],
            "sample_size_label": ["high_sample", "high_sample"],
        }
    )


def _simulator(seed: int = 42) -> MonteCarloMatchSimulator:
    model = PoissonGoalModel().fit(_ratings())
    return MonteCarloMatchSimulator(model, n_simulations=100, random_seed=seed)


def test_monte_carlo_match_simulator_can_instantiate() -> None:
    simulator = _simulator()

    assert simulator.n_simulations == 100


def test_simulate_match_generates_expected_rows_and_columns() -> None:
    simulations = _simulator().simulate_match("Brazil", "Germany")

    assert len(simulations) == 100
    assert list(simulations.columns) == SIMULATION_COLUMNS


def test_simulate_match_result_values_are_valid() -> None:
    simulations = _simulator().simulate_match("Brazil", "Germany")

    assert set(simulations["result"]).issubset({"team_a_win", "draw", "team_b_win"})


def test_summarize_simulations_returns_probabilities() -> None:
    simulator = _simulator()
    simulations = simulator.simulate_match("Brazil", "Germany")
    summary = simulator.summarize_simulations(simulations, "Brazil", "Germany")
    total_probability = (
        summary["prob_team_a_win"] + summary["prob_draw"] + summary["prob_team_b_win"]
    )

    assert abs(total_probability - 1) < 0.01
    assert "prob_over_2_5" in summary
    assert "prob_both_teams_score" in summary
    assert summary["score_matrix"]
    assert {"team_a_goals", "team_b_goals"}.issubset(summary["top_scorelines"][0])


def test_run_returns_summary() -> None:
    result = _simulator().run("Brazil", "Germany")

    assert "summary" in result
    assert "simulations_df" in result


def test_same_random_seed_is_reproducible() -> None:
    first = _simulator(seed=7).simulate_match("Brazil", "Germany")
    second = _simulator(seed=7).simulate_match("Brazil", "Germany")

    assert first[["team_a_goals", "team_b_goals"]].equals(
        second[["team_a_goals", "team_b_goals"]]
    )


def test_summary_includes_disclaimer_and_simulation_note() -> None:
    summary = _simulator().run("Brazil", "Germany")["summary"]

    assert summary["disclaimer"]
    assert summary["simulation_note"]
