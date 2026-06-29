from __future__ import annotations

import pandas as pd
import pytest

from backend.services.v4_prediction_service import get_team_state_asof, predict_match_v4
from backend.schemas.predictions import MatchPredictionRequest
from backend.schemas.simulations import MatchSimulationRequest, WorldCup2026OfficialSimulationRequest
from src.prediction_modes import PredictionMode, resolve_as_of


def _state(events: list[dict]) -> dict:
    return {"history": {"test": events}, "history_dates": {"test": [row["date"] for row in events]}}


def _event(date: str, points: int, elo_post: float) -> dict:
    return {
        "date": pd.Timestamp(date),
        "points": points,
        "goals_for": points,
        "goals_against": 0,
        "opponent_elo": 1500.0,
        "elo_post": elo_post,
    }


def test_historical_replay_requires_as_of() -> None:
    with pytest.raises(ValueError, match="requires forecast_date/as_of"):
        resolve_as_of(PredictionMode.HISTORICAL_REPLAY_ASOF, None)


def test_canonical_defaults_are_explicit_by_layer() -> None:
    prediction = MatchPredictionRequest(team_a="A", team_b="B")
    match_simulation = MatchSimulationRequest(team_a="A", team_b="B")
    tournament = WorldCup2026OfficialSimulationRequest()
    assert prediction.model_version == "v4_1_weighted_softmax_elo_form"
    assert prediction.prediction_mode == PredictionMode.PRE_MATCH
    assert match_simulation.model_version == "p3h_2026_06_29"
    assert tournament.model_version == "v4_1_weighted_softmax_elo_form"
    assert tournament.simulation_mode.value == "remaining_conditional"


def test_team_state_asof_is_unchanged_by_future_match() -> None:
    base = [_event("2020-01-01", 3, 1510), _event("2020-06-01", 1, 1515)]
    before = get_team_state_asof(_state(base), "Test", "2021-01-01")
    after = get_team_state_asof(
        _state([*base, _event("2022-01-01", 3, 1550)]),
        "Test",
        "2021-01-01",
    )
    assert before == after


def test_forecast_date_changes_available_state() -> None:
    state = _state([_event("2020-01-01", 3, 1510), _event("2020-06-01", 1, 1515)])
    early = get_team_state_asof(state, "Test", "2020-03-01")
    late = get_team_state_asof(state, "Test", "2021-01-01")
    assert early["matches_available"] == 1
    assert late["matches_available"] == 2
    assert early["elo"] == 1510
    assert late["elo"] == 1515


def test_team_without_history_uses_documented_fallback() -> None:
    state = get_team_state_asof({"history": {}, "history_dates": {}}, "Unknown", "2020-01-01")
    assert state["elo"] == 1500.0
    assert state["days_since_last_match"] == 30
    assert state["data_quality"]["fallback_used"] is True


def test_pre_tournament_frozen_disables_live_and_respects_cutoff() -> None:
    prediction = predict_match_v4(
        "Mexico",
        "South Africa",
        prediction_mode=PredictionMode.PRE_TOURNAMENT_FROZEN.value,
        forecast_date="2026-06-18",
        live_overlay_enabled=True,
    )
    assert prediction["as_of"].startswith("2026-06-11")
    assert prediction["wc2026_live_overlay"]["applied"] is False
    assert prediction["wc2026_live_overlay"]["reason"] == "disabled_for_frozen_or_historical_mode"
    assert pd.Timestamp(prediction["data_cutoff"]) < pd.Timestamp(prediction["as_of"])


def test_live_overlay_duplicate_guard_disables_second_adjustment() -> None:
    prediction = predict_match_v4(
        "Mexico",
        "South Africa",
        prediction_mode=PredictionMode.PRE_MATCH.value,
        forecast_date="2026-06-18",
        live_overlay_enabled=True,
    )
    assert prediction["wc2026_live_overlay"]["applied"] is False
    assert prediction["wc2026_live_overlay"]["reason"] == "live_results_already_in_feature_store"
    assert any(row["code"] == "live_overlay_duplicate_guard" for row in prediction["warnings"])
