from fastapi.testclient import TestClient

from backend.api.main import app

client = TestClient(app)


def test_official_groups_endpoint_returns_enriched_groups() -> None:
    response = client.get("/world-cup-2026/official-groups")

    assert response.status_code == 200
    payload = response.json()
    assert len(payload["groups"]) == 12
    assert len(payload["teams"]) == 48
    first_team = payload["groups"][0]["teams"][0]
    assert {"team_name", "group_label", "fifa_rank", "elo_rating", "model_score_v3"}.issubset(first_team)


def test_official_groups_compat_endpoint_returns_same_shape() -> None:
    response = client.get("/data/official-groups")

    assert response.status_code == 200
    payload = response.json()
    assert "groups" in payload
    assert "teams" in payload


def test_cors_allows_local_react_origin() -> None:
    response = client.options(
        "/health",
        headers={
            "Origin": "http://localhost:3000",
            "Access-Control-Request-Method": "GET",
        },
    )

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://localhost:3000"


def test_round_of_32_endpoint_returns_validated_bracket() -> None:
    response = client.get("/world-cup-2026/round-of-32")

    assert response.status_code == 200
    payload = response.json()
    validation = payload["validation"]
    assert payload["count"] == 32
    assert len(payload["round_of_32"]) == 16
    assert validation["is_valid"] is True
    assert validation["qualified_count"] == 32
    assert validation["round_of_32_match_count"] == 16
    assert validation["unresolved_match_ids"] == []
    assert validation["duplicate_teams"] == []
    assert validation["duplicate_slots"] == []
