from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest

from backend.services import p1a_2_prediction_service as p1a2
from backend.services.prediction_pipeline import predict_match_distribution_p1a2_shadow
from scripts.v4.train_p1a_3_draw_calibration import (
    apply_dixon_coles_rho,
    apply_draw_bias,
    apply_draw_temperature,
    apply_dynamic_draw_floor,
    boost_draw_scorelines,
    evaluate_draw_promotion_gates,
)
from src.models.p1a2_goal import calibrated_scoreline_matrix
from src.prediction_modes import CANONICAL_MATCH_1X2_MODEL_VERSION


PROJECT_ROOT = Path(__file__).resolve().parents[1]
P1A3_ARTIFACT = PROJECT_ROOT / "models" / "p1a_3" / "draw_calibration_candidates.json"


def test_draw_probability_calibrators_remain_normalized() -> None:
    probabilities = np.array([[0.48, 0.27, 0.25], [0.31, 0.30, 0.39]], dtype=float)
    calibrated = [
        apply_draw_bias(probabilities, 0.2),
        apply_draw_temperature(probabilities, 0.8),
        apply_dynamic_draw_floor(
            probabilities,
            np.array([25.0, 220.0]),
            elo_threshold=150.0,
            max_floor=0.30,
        ),
    ]
    for output in calibrated:
        assert output.sum(axis=1) == pytest.approx(np.ones(2), abs=1e-12)
        assert ((output >= 0.0) & (output <= 1.0)).all()


def test_scoreline_draw_adjustments_remain_normalized() -> None:
    matrices = np.stack(
        [
            calibrated_scoreline_matrix(1.35, 1.10),
            calibrated_scoreline_matrix(0.95, 0.90),
        ]
    )
    boosted = boost_draw_scorelines(matrices, factor=1.5)
    dixon_coles = apply_dixon_coles_rho(
        matrices,
        np.array([1.35, 0.95]),
        np.array([1.10, 0.90]),
        rho=-0.05,
    )
    for output in (boosted, dixon_coles):
        assert output.sum(axis=(1, 2)) == pytest.approx(np.ones(2), abs=1e-12)
        assert (output >= 0.0).all()


def test_promotion_gates_block_collapsed_draw_candidate() -> None:
    baseline = {
        "draw_f1_explicit": 0.23,
        "draw_recall": 0.18,
        "log_loss": 0.88,
        "brier_score": 0.52,
        "ece": 0.02,
    }
    collapsed = {
        "draw_f1_explicit": 0.02,
        "draw_recall": 0.01,
        "log_loss": 0.87,
        "brier_score": 0.51,
        "ece": 0.019,
    }
    decision = evaluate_draw_promotion_gates(collapsed, collapsed, baseline, baseline)
    assert decision["decision"] == "SHADOW_ONLY"
    assert decision["checks"]["test_draw_f1_within_10pct"] is False
    assert decision["checks"]["test_draw_recall_within_15pct"] is False


def test_materialized_p1a3_candidate_is_inactive_and_keeps_v41_recommendation() -> None:
    artifact = json.loads(P1A3_ARTIFACT.read_text(encoding="utf-8"))
    assert artifact["promotion"]["decision"] == "SHADOW_ONLY"
    assert artifact["default"] is False
    assert artifact["recommendation"] == "v4_1_for_1x2_plus_poisson_calibrated_v3_for_scorelines"
    assert artifact["selection_protocol"]["fit_split"] == "validation_only"
    assert artifact["selection_protocol"]["test_usage"] == "promotion_gates_only"


def test_existing_shadow_fallback_still_returns_canonical_v41(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("ENABLE_GOAL_MODEL_SHADOW", "false")
    monkeypatch.setattr(p1a2, "GOAL_MODELS_PATH", PROJECT_ROOT / "models" / "p1a_3" / "intentionally_missing.json")
    p1a2.load_p1a2_artifacts.cache_clear()
    distribution = predict_match_distribution_p1a2_shadow(
        "Brazil",
        "Germany",
        prediction_mode="historical_replay_asof",
        as_of="2022-01-01",
        internal_authorized=True,
        allow_fallback=True,
    )
    assert distribution.model_version == CANONICAL_MATCH_1X2_MODEL_VERSION
    assert distribution.sources["fallback_used"] is True
    p1a2.load_p1a2_artifacts.cache_clear()
