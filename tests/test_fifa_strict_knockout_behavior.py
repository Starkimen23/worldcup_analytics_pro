import numpy as np

from src.simulation.fast_match_sampler import sample_match_outcome_mode
from src.simulation.poisson_probability_cache import build_match_probability_cache, get_match_package_from_cache


def test_fifa_strict_package_has_lower_draw_than_balanced_for_mismatch() -> None:
    balanced = build_match_probability_cache(
        ["France", "DR Congo"],
        model_version="ensemble_v3",
        calibration_mode="balanced",
        max_goals=8,
    )
    strict = build_match_probability_cache(
        ["France", "DR Congo"],
        model_version="ensemble_v3",
        calibration_mode="fifa_strict",
        max_goals=8,
    )

    balanced_package = get_match_package_from_cache(balanced, "France", "DR Congo")
    strict_package = get_match_package_from_cache(strict, "France", "DR Congo")

    assert strict_package["draw_probability"] < balanced_package["draw_probability"]
    assert strict_package["team_a_win_probability"] > balanced_package["team_a_win_probability"]


def test_favorite_mode_advances_higher_advance_probability() -> None:
    cache = build_match_probability_cache(
        ["France", "DR Congo"],
        model_version="ensemble_v3",
        calibration_mode="fifa_strict",
        max_goals=8,
    )
    package = get_match_package_from_cache(cache, "France", "DR Congo")

    outcome = sample_match_outcome_mode(package, np.random.default_rng(42), mode="favorite", knockout=True)

    assert outcome["winner"] == "France"
    assert outcome["team_a_advance_probability"] > outcome["team_b_advance_probability"]


def test_api_accepts_calibration_mode(monkeypatch) -> None:
    from fastapi.testclient import TestClient

    from backend.api.main import app
    from backend.api.routes import simulations as simulation_routes

    def fake_simulate_world_cup_2026_official(**kwargs):
        assert kwargs["calibration_mode"] == "fifa_strict"
        return {
            "n_tournaments": kwargs["n_tournaments"],
            "model_version": kwargs["model_version"],
            "engine": kwargs["engine"],
            "sampling_mode": kwargs["sampling_mode"],
            "calibration_mode": kwargs["calibration_mode"],
            "champion_probabilities": {"France": 1.0},
            "most_common_champion": "France",
        }

    monkeypatch.setattr(
        simulation_routes,
        "simulate_world_cup_2026_official",
        fake_simulate_world_cup_2026_official,
    )

    response = TestClient(app).post(
        "/simulate/world-cup-2026/official",
        json={
            "n_tournaments": 10,
            "n_match_simulations": 100,
            "calibration_mode": "fifa_strict",
        },
    )

    assert response.status_code == 200
    assert response.json()["calibration_mode"] == "fifa_strict"
