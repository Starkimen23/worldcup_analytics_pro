import pytest

from src.simulation.world_cup_2026_fast import (
    simulate_official_world_cup_monte_carlo_fast,
    simulate_official_world_cup_once_fast,
)


def test_fast_official_world_cup_once_generates_full_breakdown() -> None:
    result = simulate_official_world_cup_once_fast(
        model_version="ensemble_v3",
        random_seed=42,
        sampling_mode="favorite",
        max_goals=8,
    )

    assert result["model_version"] == "ensemble_v3"
    assert result["sampling_mode"] == "favorite"
    assert len(result["groups"]) == 48
    assert len(result["group_matches"]) == 72
    assert len(result["qualified_teams"]) == 32
    assert result["champion"]
    assert result["final"]
    assert result["group_matches"][0]["upset_label"] in {
        "Resultado esperado",
        "Sorpresa",
        "Alta sorpresa",
    }


def test_fast_official_world_cup_monte_carlo_summary_has_runtime_stats() -> None:
    summary = simulate_official_world_cup_monte_carlo_fast(
        n_tournaments=2,
        model_version="ensemble_v3",
        random_seed=42,
        sampling_mode="monte_carlo",
        batch_size=1,
        max_goals=8,
    )

    assert summary["n_tournaments"] == 2
    assert summary["n_match_simulations"] is None
    assert summary["runtime_stats"]["engine"] == "fast_vectorized_probability_cache"
    assert summary["runtime_stats"]["cache_size"] > 0
    assert summary["runtime_stats"]["n_match_simulations_note"]
    assert "champion_probabilities" in summary
    assert "sample_tournament" in summary


def test_fast_official_world_cup_rejects_invalid_sampling_mode() -> None:
    with pytest.raises(ValueError, match="Invalid sampling_mode"):
        simulate_official_world_cup_once_fast(sampling_mode="always_home_win")
