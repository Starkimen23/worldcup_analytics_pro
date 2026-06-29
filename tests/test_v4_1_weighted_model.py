from __future__ import annotations

from pathlib import Path

import pandas as pd

import numpy as np

from backend.services.v4_prediction_service import (
    P2F_CLOSE_DRAW_THRESHOLD,
    P2F_DECISION_POLICY,
    P2F_MEDIUM_DRAW_THRESHOLD,
    V4_MODEL_VERSION,
    _decision_from_probs,
    predict_match_v4,
)

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DIAGNOSTICS_DIR = PROJECT_ROOT / "data" / "processed" / "v4" / "diagnostics"


def test_v4_1_acceptance_thresholds_pass() -> None:
    acceptance = pd.read_csv(DIAGNOSTICS_DIR / "v4_1_weighted_softmax_acceptance.csv")

    assert set(acceptance["check"]) == {
        "validation_non_neutral_hw_argmax",
        "validation_draw_f1",
        "validation_ece",
    }
    assert acceptance["passed"].astype(bool).all()


def test_v4_1_serving_uses_weighted_model_and_temperature() -> None:
    prediction = predict_match_v4("France", "Spain")

    assert prediction["model_version"] == V4_MODEL_VERSION
    assert prediction["model_name"] == "WeightedSoftmaxEloFormModel"
    assert prediction["temperature"] == 0.8
    assert prediction["decision_policy"] == P2F_DECISION_POLICY
    assert prediction["decision_policy_version"] == "p2f_2026_06_29"
    assert prediction["p2f_promoted_to_production"] is True
    total = (
        prediction["prob_team_a_win"]
        + prediction["prob_draw"]
        + prediction["prob_team_b_win"]
    )
    assert abs(total - 1.0) <= 0.002


def test_p2f_close_segment_can_promote_draw_without_changing_probs() -> None:
    probs = np.asarray([0.36, P2F_CLOSE_DRAW_THRESHOLD + 0.001, 0.31], dtype=float)

    decision = _decision_from_probs(probs, elo_gap=30.0, model_version=V4_MODEL_VERSION)

    assert decision["pred_idx"] == 1
    assert decision["argmax_idx"] == 0
    assert decision["decision_elo_segment"] == "close"
    assert decision["decision_rule"] == "draw_threshold_met"


def test_p2f_medium_segment_uses_home_away_gate_below_draw_threshold() -> None:
    probs = np.asarray([0.35, P2F_MEDIUM_DRAW_THRESHOLD - 0.005, 0.28], dtype=float)

    decision = _decision_from_probs(probs, elo_gap=100.0, model_version=V4_MODEL_VERSION)

    assert decision["pred_idx"] == 0
    assert decision["argmax_idx"] == 1
    assert decision["decision_elo_segment"] == "medium"
    assert decision["decision_rule"] == "home_away_argmax_after_draw_gate"


def test_p2f_lopsided_segment_keeps_argmax() -> None:
    probs = np.asarray([0.42, 0.39, 0.19], dtype=float)

    decision = _decision_from_probs(probs, elo_gap=200.0, model_version=V4_MODEL_VERSION)

    assert decision["pred_idx"] == 0
    assert decision["argmax_idx"] == 0
    assert decision["decision_elo_segment"] == "lopsided"
    assert decision["decision_draw_threshold"] is None
