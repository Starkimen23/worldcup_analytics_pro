import pandas as pd

from src.simulation.high_performance_monte_carlo import (
    convert_counts_to_probabilities,
    run_tournament_monte_carlo_batched,
)


def _mock_tournament(random_seed: int = 1) -> dict:
    champion = "France" if random_seed % 2 else "Spain"
    runner_up = "Spain" if champion == "France" else "France"
    standings = pd.DataFrame(
        {
            "group_name": ["Group A", "Group A", "Group A", "Group A"],
            "team_name": ["France", "Spain", "Brazil", "Japan"],
            "points": [7, 6, 4, 1],
            "goal_difference": [5, 3, 1, -6],
            "group_position": [1, 2, 3, 4],
        }
    )
    qualified = standings.iloc[:3].copy()
    round_df = pd.DataFrame({"team_a": ["France"], "team_b": ["Spain"], "winner": [champion]})
    return {
        "champion": champion,
        "runner_up": runner_up,
        "qualified_teams": qualified,
        "group_standings": standings,
        "semifinals": round_df,
        "quarterfinals": round_df,
        "round_of_16": round_df,
        "round_of_32_teams": ["France", "Spain", "Brazil", "Japan"],
        "groups": pd.DataFrame(),
        "group_matches": pd.DataFrame(),
        "third_place_table": pd.DataFrame(),
        "eliminated_teams": standings.iloc[3:].copy(),
        "round_of_32": round_df,
        "final": round_df,
        "champion_path": [],
    }


def test_convert_counts_to_probabilities() -> None:
    probabilities = convert_counts_to_probabilities({"France": 7, "Spain": 3}, 10)

    assert probabilities["France"] == 0.7
    assert probabilities["Spain"] == 0.3


def test_batched_monte_carlo_aggregates_without_full_run_storage() -> None:
    summary = run_tournament_monte_carlo_batched(
        simulator_fn=_mock_tournament,
        n_tournaments=10,
        batch_size=3,
        n_match_simulations=1000,
        performance_backend="cpu",
    )

    assert summary["n_tournaments"] == 10
    assert summary["sample_tournament"] is not None
    assert "_runs" not in summary
    assert summary["champion_probabilities"]
    assert summary["runtime_stats"]["memory_strategy"] == "aggregated_counts_plus_single_sample"
