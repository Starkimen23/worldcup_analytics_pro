from backend.services.model_service import get_official_world_cup_2026_simulator


def test_official_simulator_generates_champion() -> None:
    simulator = get_official_world_cup_2026_simulator(
        n_match_simulations=5,
        random_seed=7,
        model_version="ensemble_v3",
    )

    result = simulator.simulate_tournament_once()

    assert result["champion"]
    assert len(result["round_of_32_teams"]) == 32
    assert len(result["round_of_16_teams"]) == 16
    assert "third_place_ranking" in result


def test_official_simulator_summary_has_probabilities() -> None:
    simulator = get_official_world_cup_2026_simulator(
        n_match_simulations=5,
        random_seed=7,
        model_version="ensemble_v3",
    )

    _, summary = simulator.simulate_tournament_many(n_tournaments=1)

    assert summary["n_tournaments"] == 1
    assert "champion_probabilities" in summary
    assert "group_winner_probabilities" in summary
    assert "latest_knockout_results" in summary
