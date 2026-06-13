from fastapi.testclient import TestClient

from backend.api.main import app

client = TestClient(app)


def test_wc2026_results_returns_pending_official_matches() -> None:
    response = client.get("/world-cup-2026/results")

    assert response.status_code == 200
    payload = response.json()
    assert payload["count"] >= 72
    assert payload["matches"]
    first = payload["matches"][0]
    assert {"home_team", "away_team", "status", "status_label", "score", "source", "home_scorers", "away_scorers"}.issubset(first)
    assert any(row["status"] == "pending" for row in payload["matches"])


def test_wc2026_results_alias_route_matches_primary_route() -> None:
    primary = client.get("/world-cup-2026/results").json()
    alias = client.get("/wc2026/results").json()

    assert alias["count"] == primary["count"]
