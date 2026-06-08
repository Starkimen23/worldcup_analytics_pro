from fastapi.testclient import TestClient

from backend.api.main import app


client = TestClient(app)


def test_predict_match_brazil_germany() -> None:
    response = client.post(
        "/predict/match",
        json={"team_a": "Brazil", "team_b": "Germany"},
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["team_a"] == "Brazil"
    assert payload["team_b"] == "Germany"
    total_probability = (
        payload["prob_team_a_win"] + payload["prob_draw"] + payload["prob_team_b_win"]
    )
    assert abs(total_probability - 1.0) < 0.02
    assert "disclaimer" in payload
    assert payload["score_matrix"]
    top = payload["top_scorelines"][0]
    matching_cell = [
        row for row in payload["score_matrix"]
        if row["team_a_goals"] == top["team_a_goals"] and row["team_b_goals"] == top["team_b_goals"]
    ][0]
    assert matching_cell["probability"] == top["probability"]
    assert "team_a_enrichment" in payload
    assert "explanation_bullets" in payload


def test_predict_match_unknown_team_returns_error() -> None:
    response = client.post(
        "/predict/match",
        json={"team_a": "Brazil", "team_b": "Atlantis FC"},
    )

    assert response.status_code == 404
    assert "Team not found" in response.json()["detail"]
