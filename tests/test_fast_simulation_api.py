from fastapi.testclient import TestClient

from backend.api.main import app
from backend.api.routes import simulations as simulation_routes


client = TestClient(app)


def test_official_simulation_api_defaults_to_fast_engine(monkeypatch) -> None:
    def fake_simulate_world_cup_2026_official(**kwargs):
        assert kwargs["engine"] == "fast"
        assert kwargs["sampling_mode"] == "monte_carlo"
        assert kwargs["max_goals"] == 10
        return _summary(kwargs)

    monkeypatch.setattr(
        simulation_routes,
        "simulate_world_cup_2026_official",
        fake_simulate_world_cup_2026_official,
    )

    response = client.post(
        "/simulate/world-cup-2026/official",
        json={"n_tournaments": 10000, "n_match_simulations": 1000},
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["engine"] == "fast"
    assert payload["runtime_stats"]["engine"] == "fast_vectorized_probability_cache"


def test_official_simulation_api_accepts_legacy_engine(monkeypatch) -> None:
    def fake_simulate_world_cup_2026_official(**kwargs):
        assert kwargs["engine"] == "legacy"
        return _summary(kwargs)

    monkeypatch.setattr(
        simulation_routes,
        "simulate_world_cup_2026_official",
        fake_simulate_world_cup_2026_official,
    )

    response = client.post(
        "/simulate/world-cup-2026/official",
        json={
            "n_tournaments": 10,
            "n_match_simulations": 50,
            "engine": "legacy",
            "sampling_mode": "favorite",
        },
    )

    assert response.status_code == 200
    assert response.json()["sampling_mode"] == "favorite"


def test_official_simulation_api_rejects_invalid_engine() -> None:
    response = client.post(
        "/simulate/world-cup-2026/official",
        json={
            "n_tournaments": 1,
            "n_match_simulations": 1,
            "engine": "turbo",
        },
    )

    assert response.status_code == 400
    assert "engine must be one of" in response.json()["detail"]


def test_official_simulation_api_rejects_invalid_sampling_mode() -> None:
    response = client.post(
        "/simulate/world-cup-2026/official",
        json={
            "n_tournaments": 1,
            "n_match_simulations": 1,
            "sampling_mode": "scripted",
        },
    )

    assert response.status_code == 400
    assert "sampling_mode must be one of" in response.json()["detail"]


def _summary(kwargs: dict) -> dict:
    return {
        "n_tournaments": kwargs["n_tournaments"],
        "n_match_simulations": kwargs["n_match_simulations"],
        "model_version": kwargs["model_version"],
        "sampling_mode": kwargs["sampling_mode"],
        "engine": kwargs["engine"],
        "champion_probabilities": {"France": 1.0},
        "most_common_champion": "France",
        "runtime_stats": {
            "engine": "fast_vectorized_probability_cache",
            "elapsed_seconds": 0.01,
            "tournaments_per_second": 1000,
            "cache_size": 2256,
            "n_match_simulations_note": "n_match_simulations not used by fast analytical engine",
        },
    }
