from fastapi.testclient import TestClient

from backend.api.main import app
from backend.api.routes.simulations import HARD_MONTE_CARLO_LIMIT, PUBLIC_SIMULATION_LIMIT_MESSAGE

client = TestClient(app)


def test_public_official_simulation_hard_limit_is_1000() -> None:
    assert HARD_MONTE_CARLO_LIMIT == 1000


def test_public_official_simulation_rejects_large_tournament_count() -> None:
    response = client.post(
        "/simulate/world-cup-2026/official",
        json={"n_tournaments": 1001, "n_match_simulations": 500, "engine": "fast"},
    )

    assert response.status_code == 400
    assert response.json()["detail"] == PUBLIC_SIMULATION_LIMIT_MESSAGE


def test_public_official_simulation_rejects_legacy_engine() -> None:
    response = client.post(
        "/simulate/world-cup-2026/official",
        json={"n_tournaments": 100, "n_match_simulations": 500, "engine": "legacy"},
    )

    assert response.status_code == 400
    assert response.json()["detail"] == PUBLIC_SIMULATION_LIMIT_MESSAGE
