from fastapi.testclient import TestClient

from backend.api.main import app


client = TestClient(app)


def test_model_rankings_returns_rankings() -> None:
    response = client.get("/rankings/model")

    assert response.status_code == 200
    payload = response.json()
    assert "rankings" in payload
    assert payload["count"] > 0


def test_model_rankings_limit_works() -> None:
    response = client.get("/rankings/model?limit=3")

    assert response.status_code == 200
    payload = response.json()
    assert payload["count"] == 3
    assert len(payload["rankings"]) == 3
