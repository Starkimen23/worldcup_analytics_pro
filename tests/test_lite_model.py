from __future__ import annotations

from fastapi.testclient import TestClient

from backend.api.main import app
from backend.services.v4_prediction_service import (
    _load_v4_lite_state,
    _load_v4_state,
    V4_MODEL_VERSION,
    predict_match_v4,
)
from src.lite_model import LITE_MODEL_PATH, load_lite_model_payload, predict_match_lite


client = TestClient(app)


def test_lite_model_artifact_is_compact_and_matches_v4_full_state() -> None:
    assert LITE_MODEL_PATH.exists()
    assert LITE_MODEL_PATH.stat().st_size < 150_000

    lite_payload = load_lite_model_payload()
    assert lite_payload is not None
    assert "france" in lite_payload["teams"]
    assert "mexico" in lite_payload["teams"]

    _load_v4_lite_state.cache_clear()
    _load_v4_state.cache_clear()

    lite_pred = predict_match_lite("France", "Mexico")
    v4_fast = predict_match_v4("France", "Mexico")

    assert lite_pred["prob_team_a_win"] == v4_fast["prob_team_a_win"]
    assert lite_pred["prob_draw"] == v4_fast["prob_draw"]
    assert lite_pred["prob_team_b_win"] == v4_fast["prob_team_b_win"]


def test_lite_prediction_endpoints_respond_fast() -> None:
    status_res = client.get("/predict/lite-status")
    assert status_res.status_code == 200
    status_data = status_res.json()
    assert status_data["model_ready"] is True
    assert status_data["teams"] >= 200

    pred_res = client.post("/predict/match-lite", json={"team_a": "France", "team_b": "Mexico"})
    assert pred_res.status_code == 200
    pred_data = pred_res.json()
    assert pred_data["engine"] == "wc2026_lite_v1"
    assert abs(pred_data["prob_team_a_win"] + pred_data["prob_draw"] + pred_data["prob_team_b_win"] - 1.0) < 0.01
    assert pred_data["expected_goals_team_a"] > 0
    assert pred_data["expected_goals_team_b"] > 0
