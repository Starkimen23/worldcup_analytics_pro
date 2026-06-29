from fastapi.testclient import TestClient

from backend.api.main import app
from backend.api.routes import simulations as simulation_routes
from src.scenario_builder import build_scenario_from_group_mapping


client = TestClient(app)


def test_simulate_match_returns_probabilities() -> None:
    response = client.post(
        "/simulate/match",
        json={
            "team_a": "Brazil",
            "team_b": "Germany",
            "n_simulations": 100,
            "random_seed": 42,
        },
    )

    assert response.status_code == 200
    payload = response.json()
    assert "prob_team_a_win" in payload
    assert "prob_draw" in payload
    assert "prob_team_b_win" in payload
    assert payload["model_version"] == "p3h_2026_06_29"
    assert payload["scoreline_model_version"] == "p3h_2026_06_29"
    assert payload["goal_derived_1x2_usage"] == "diagnostic_only_not_principal"
    assert payload["prob_over_2_5"] == payload["over_under"]["over_2_5"]
    assert "simulated_prob_over_2_5" in payload


def test_simulate_world_cup_2026_sample_returns_summary() -> None:
    response = client.post(
        "/simulate/world-cup-2026/sample",
        json={
            "n_tournaments": 5,
            "n_match_simulations": 50,
            "random_seed": 42,
        },
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["n_tournaments"] == 5
    assert "champion_probabilities" in payload
    assert "most_common_champion" in payload


def test_simulate_match_rejects_large_simulation_count() -> None:
    response = client.post(
        "/simulate/match",
        json={
            "team_a": "Brazil",
            "team_b": "Germany",
            "n_simulations": 100001,
            "random_seed": 42,
        },
    )

    assert response.status_code == 400


def test_simulate_world_cup_2026_rejects_large_tournament_count() -> None:
    response = client.post(
        "/simulate/world-cup-2026/sample",
        json={
            "n_tournaments": 1001,
            "n_match_simulations": 50,
            "random_seed": 42,
        },
    )

    assert response.status_code == 400


def test_simulate_world_cup_2026_custom_accepts_valid_scenario(monkeypatch) -> None:
    teams = _valid_custom_teams()

    def fake_simulate_world_cup_2026_custom(**kwargs):
        assert kwargs["model_version"] == "fifa_weighted_v2"
        assert len(kwargs["teams"]) == 48
        return {
            "n_tournaments": kwargs["n_tournaments"],
            "model_version": kwargs["model_version"],
            "champion_probabilities": {"France": 1.0},
            "most_common_champion": "France",
            "disclaimer": "Sample response.",
        }

    monkeypatch.setattr(
        simulation_routes,
        "simulate_world_cup_2026_custom",
        fake_simulate_world_cup_2026_custom,
    )

    response = client.post(
        "/simulate/world-cup-2026/custom",
        json={
            "teams": teams,
            "n_tournaments": 1,
            "n_match_simulations": 5,
            "random_seed": 42,
            "model_version": "fifa_weighted_v2",
        },
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["model_version"] == "fifa_weighted_v2"
    assert payload["most_common_champion"] == "France"


def test_simulate_world_cup_2026_custom_rejects_invalid_scenario() -> None:
    response = client.post(
        "/simulate/world-cup-2026/custom",
        json={
            "teams": _valid_custom_teams()[:47],
            "n_tournaments": 1,
            "n_match_simulations": 5,
            "random_seed": 42,
            "model_version": "fifa_weighted_v2",
        },
    )

    assert response.status_code == 400
    assert "Invalid custom scenario" in response.json()["detail"]


def test_simulate_world_cup_2026_custom_rejects_invalid_model_version() -> None:
    response = client.post(
        "/simulate/world-cup-2026/custom",
        json={
            "teams": _valid_custom_teams(),
            "n_tournaments": 1,
            "n_match_simulations": 5,
            "random_seed": 42,
            "model_version": "future_model",
        },
    )

    assert response.status_code == 400
    assert "Unsupported model_version" in response.json()["detail"]


def _valid_custom_teams() -> list[dict]:
    teams = [f"Team {index:02d}" for index in range(1, 49)]
    mapping = {
        f"Group {letter}": teams[index * 4 : (index + 1) * 4]
        for index, letter in enumerate("ABCDEFGHIJKL")
    }
    return build_scenario_from_group_mapping(mapping).to_dict("records")
