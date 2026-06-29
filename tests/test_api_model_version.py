from fastapi.testclient import TestClient

from backend.api.main import app


client = TestClient(app)


def test_predict_match_accepts_fifa_weighted_model_version() -> None:
    response = client.post(
        "/predict/match",
        json={
            "team_a": "France",
            "team_b": "Spain",
            "model_version": "fifa_weighted_v2",
        },
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["model_version"] in {"fifa_weighted_v2", "baseline_v1"}
    assert "rating_column_used" in payload


def test_predict_match_accepts_baseline_model_version() -> None:
    response = client.post(
        "/predict/match",
        json={
            "team_a": "Brazil",
            "team_b": "Germany",
            "model_version": "baseline_v1",
        },
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["model_version"] == "baseline_v1"
    assert payload["rating_column_used"] in {
        "ranking_score",
        "adjusted_power_rating",
        "ranking_score/adjusted_power_rating",
    }


def test_predict_match_accepts_ensemble_model_version() -> None:
    response = client.post(
        "/predict/match",
        json={
            "team_a": "France",
            "team_b": "Spain",
            "model_version": "ensemble_v3",
        },
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["model_version"] == "ensemble_v3"
    assert payload["rating_column_used"] == "model_score_v3"


def test_predict_match_rejects_invalid_model_version() -> None:
    response = client.post(
        "/predict/match",
        json={
            "team_a": "Brazil",
            "team_b": "Germany",
            "model_version": "future_model",
        },
    )

    assert response.status_code == 400
    assert "Unsupported model_version" in response.json()["detail"]


def test_simulate_match_accepts_model_version() -> None:
    response = client.post(
        "/simulate/match",
        json={
            "team_a": "Brazil",
            "team_b": "Germany",
            "n_simulations": 100,
            "random_seed": 42,
            "model_version": "fifa_weighted_v2",
        },
    )

    assert response.status_code == 200
    payload = response.json()
    assert "model_version" in payload
    assert "rating_column_used" in payload


def test_official_world_cup_simulation_accepts_ensemble_model_version() -> None:
    response = client.post(
        "/simulate/world-cup-2026/official",
        json={
            "n_tournaments": 1,
            "n_match_simulations": 5,
            "random_seed": 42,
            "model_version": "ensemble_v3",
        },
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["model_version"] == "ensemble_v3"
    assert "champion_probabilities" in payload
    assert "group_winner_probabilities" in payload


def test_official_world_cup_simulation_accepts_v4_1_model_version() -> None:
    response = client.post(
        "/simulate/world-cup-2026/official",
        json={
            "n_tournaments": 1,
            "n_match_simulations": 5,
            "random_seed": 42,
            "model_version": "v4_1_weighted_softmax_elo_form",
        },
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["model_version"] == "v4_1_weighted_softmax_elo_form"
    assert payload["scoreline_model_version"] == "p3h_2026_06_29"
    assert payload["goal_model_version"] == "p3h_2026_06_29"
    assert payload["poisson_scoreline_fallback_model"] == "ensemble_v3_1"
    assert "champion_probabilities" in payload


def test_official_world_cup_simulation_rejects_invalid_model_version() -> None:
    response = client.post(
        "/simulate/world-cup-2026/official",
        json={
            "n_tournaments": 1,
            "n_match_simulations": 5,
            "random_seed": 42,
            "model_version": "future_model",
        },
    )

    assert response.status_code == 400
    assert "Unsupported model_version" in response.json()["detail"]


def test_official_group_matches_endpoint_returns_72_matches() -> None:
    response = client.get("/world-cup-2026/group-matches")

    assert response.status_code == 200
    payload = response.json()
    assert payload["count"] == 72
    assert len(payload["matches"]) == 72


def test_official_bracket_slots_endpoint_returns_config() -> None:
    response = client.get("/world-cup-2026/bracket-slots")

    assert response.status_code == 200
    payload = response.json()
    assert payload["validation"]["is_valid"] is True
    assert len(payload["bracket_slots"]) == 31


def test_official_world_cup_once_endpoint_returns_full_breakdown() -> None:
    response = client.post(
        "/simulate/world-cup-2026/official/once",
        json={
            "random_seed": 42,
            "model_version": "ensemble_v3",
        },
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["model_version"] == "ensemble_v3"
    assert len(payload["group_matches"]) == 72
    assert len(payload["group_standings"]) == 48
    assert len(payload["third_place_table"]) == 12
    assert len(payload["round_of_32"]) == 16
    assert len(payload["final"]) == 1
    assert payload["champion"]
