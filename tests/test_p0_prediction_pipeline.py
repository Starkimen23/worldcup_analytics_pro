from __future__ import annotations

import pandas as pd
from fastapi.testclient import TestClient

from backend.api.main import app
from backend.services.prediction_pipeline import build_match_prediction_payload


client = TestClient(app)


def test_served_payload_contract_is_structured_and_asof_safe() -> None:
    payload = build_match_prediction_payload(
        "Mexico",
        "South Africa",
        prediction_mode="historical_replay_asof",
        as_of="2026-06-11",
    )
    required = {
        "contract_version",
        "prediction_mode",
        "as_of",
        "data_cutoff",
        "features_used",
        "raw_model_probs",
        "postprocessed_probs",
        "poisson_lambdas",
        "goal_lambdas",
        "scoreline_source",
        "scoreline_matrix_source",
        "live_overlay_enabled",
        "overlay_applied",
        "calibrator_version",
        "warnings",
        "data_quality",
        "1x2_model_version",
        "scoreline_model_version",
        "decision_policy",
        "decision_policy_version",
        "argmax_result",
    }
    assert required.issubset(payload)
    assert pd.Timestamp(payload["data_cutoff"]) < pd.Timestamp(payload["as_of"])
    assert payload["overlay_applied"] is False
    assert payload["scoreline_model_version"] is None
    assert payload["poisson_lambdas"] == {"home": None, "away": None}
    assert payload["goal_lambdas"] == {"home": None, "away": None}
    assert payload["decision_policy"] == "p2f_elo_conditional_draw_threshold"
    assert payload["decision_policy_version"] == "p2f_2026_06_29"
    assert payload["p2f_promoted_to_production"] is True


def test_prediction_endpoint_uses_same_contract() -> None:
    response = client.post(
        "/predict/match",
        json={
            "team_a": "Mexico",
            "team_b": "South Africa",
            "prediction_mode": "historical_replay_asof",
            "forecast_date": "2026-06-11",
        },
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["contract_version"] == "match_distribution_v1"
    assert payload["prediction_mode"] == "historical_replay_asof"
    assert payload["1x2_model_version"] == "v4_1_weighted_softmax_elo_form"
    assert payload["scoreline_matrix_source"] == payload["scoreline_source"]
