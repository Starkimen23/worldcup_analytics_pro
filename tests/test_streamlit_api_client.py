from __future__ import annotations

from pathlib import Path
import sys

import pytest
import requests

STREAMLIT_APP_DIR = Path(__file__).resolve().parents[1] / "frontend" / "streamlit_app"
if str(STREAMLIT_APP_DIR) not in sys.path:
    sys.path.insert(0, str(STREAMLIT_APP_DIR))

import api_client
from api_client import ApiClientError


class DummyResponse:
    def __init__(self, payload=None, status_code=200, text=""):
        self._payload = payload if payload is not None else {}
        self.status_code = status_code
        self.text = text

    def json(self):
        return self._payload

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.exceptions.HTTPError(response=self)


def test_health_check_success(monkeypatch):
    def fake_request(**kwargs):
        return DummyResponse({"status": "ok"})

    monkeypatch.setattr(api_client.requests, "request", fake_request)

    assert api_client.health_check() == {"status": "ok"}


def test_get_model_rankings_success(monkeypatch):
    def fake_request(**kwargs):
        assert kwargs["params"] == {"limit": 5, "eligible_only": True}
        return DummyResponse({"rankings": [{"model_team_name": "Brazil"}], "count": 1})

    monkeypatch.setattr(api_client.requests, "request", fake_request)

    response = api_client.get_model_rankings(limit=5, eligible_only=True)

    assert response["count"] == 1
    assert response["rankings"][0]["model_team_name"] == "Brazil"


def test_predict_match_success(monkeypatch):
    def fake_request(**kwargs):
        assert kwargs["json"] == {
            "team_a": "Brazil",
            "team_b": "Germany",
            "model_version": "ensemble_v3",
        }
        return DummyResponse({"team_a": "Brazil", "team_b": "Germany", "prob_draw": 0.2})

    monkeypatch.setattr(api_client.requests, "request", fake_request)

    response = api_client.predict_match("Brazil", "Germany")

    assert response["team_a"] == "Brazil"
    assert response["team_b"] == "Germany"


def test_simulate_world_cup_custom_success(monkeypatch):
    teams = [
        {
            "tournament_id": "CUSTOM_2026",
            "tournament_name": "Custom",
            "group_name": "Group A",
            "team_name": "France",
            "seed": 1,
        }
    ]

    def fake_request(**kwargs):
        assert kwargs["json"]["teams"] == teams
        assert kwargs["json"]["model_version"] == "ensemble_v3"
        return DummyResponse({"most_common_champion": "France"})

    monkeypatch.setattr(api_client.requests, "request", fake_request)

    response = api_client.simulate_world_cup_2026_custom(teams)

    assert response["most_common_champion"] == "France"


def test_connection_error_has_clear_message(monkeypatch):
    def fake_request(**kwargs):
        raise requests.exceptions.ConnectionError("offline")

    monkeypatch.setattr(api_client.requests, "request", fake_request)

    with pytest.raises(ApiClientError, match="Could not connect"):
        api_client.health_check()


def test_http_error_has_clear_message(monkeypatch):
    def fake_request(**kwargs):
        return DummyResponse({"detail": "Team not found"}, status_code=404)

    monkeypatch.setattr(api_client.requests, "request", fake_request)

    with pytest.raises(ApiClientError, match="404: Team not found"):
        api_client.predict_match("Atlantis", "Brazil")
