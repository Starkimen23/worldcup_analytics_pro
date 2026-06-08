from fastapi.testclient import TestClient

from backend.api.main import app

client = TestClient(app)


def test_player_summary_endpoint_returns_public_fields() -> None:
    response = client.get("/data/players/summary?page_size=5")

    assert response.status_code == 200
    payload = response.json()
    assert payload["rows"]
    row = payload["rows"][0]
    assert "display_name" in row
    assert "position" in row
    assert "goals" in row
    for column in ["female", "goal_keeper", "defender", "midfielder", "forward"]:
        assert column not in row


def test_player_summary_aggregates_goals_when_available() -> None:
    response = client.get("/data/players/summary?search=Klose&page_size=20")

    assert response.status_code == 200
    payload = response.json()
    assert any(int(row.get("goals") or 0) > 0 for row in payload["rows"])


def test_player_detail_endpoint_returns_goals_and_matches() -> None:
    summary = client.get("/data/players/summary?search=Klose&page_size=1").json()
    player_id = summary["rows"][0]["player_id"]

    response = client.get(f"/data/players/{player_id}")

    assert response.status_code == 200
    payload = response.json()
    assert "player" in payload
    assert "goals" in payload
    assert "matches" in payload
