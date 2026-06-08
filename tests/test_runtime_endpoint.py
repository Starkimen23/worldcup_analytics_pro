from fastapi.testclient import TestClient

from backend.api.main import app


client = TestClient(app)


def test_system_runtime_endpoint_returns_capabilities() -> None:
    response = client.get("/system/runtime")

    assert response.status_code == 200
    payload = response.json()
    assert "cpu_logical_cores" in payload
    assert "gpu_available" in payload
    assert "recommended_backend" in payload


def test_official_api_accepts_10000_tournaments_with_mock(monkeypatch) -> None:
    received = {}

    def fake_service(**kwargs):
        received.update(kwargs)
        return {
            "n_tournaments": kwargs["n_tournaments"],
            "n_match_simulations": kwargs["n_match_simulations"],
            "champion_probabilities": {},
            "runtime_stats": {"batch_size": kwargs["batch_size"]},
        }

    monkeypatch.setattr(
        "backend.api.routes.simulations.simulate_world_cup_2026_official",
        fake_service,
    )

    response = client.post(
        "/simulate/world-cup-2026/official",
        json={
            "n_tournaments": 10000,
            "n_match_simulations": 1000,
            "random_seed": 42,
            "model_version": "ensemble_v3",
            "performance_backend": "auto",
            "batch_size": 500,
        },
    )

    assert response.status_code == 200
    assert received["n_tournaments"] == 10000
    assert received["batch_size"] == 500


def test_official_api_rejects_tournament_limit() -> None:
    response = client.post(
        "/simulate/world-cup-2026/official",
        json={
            "n_tournaments": 999999,
            "n_match_simulations": 1000,
            "random_seed": 42,
            "model_version": "ensemble_v3",
            "performance_backend": "auto",
            "batch_size": 500,
        },
    )

    assert response.status_code == 400
    assert "50,000 torneos" in response.json()["detail"]
