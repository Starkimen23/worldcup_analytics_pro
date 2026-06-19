from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from backend.services import p1a_4_prediction_service as p1a4
from backend.services.prediction_pipeline import (
    predict_match_distribution,
    predict_match_distribution_p1a4_reconciled,
)
from scripts.v4.backtest_p1a_4_reconciled_served import run_served_backtest
from src.models.p1a2_goal import calibrated_scoreline_matrix
from src.models.p1a4_reconciliation import (
    reconcile_scoreline_matrix_to_1x2,
    scoreline_bucket_probabilities,
)
from src.prediction_modes import (
    CANONICAL_MATCH_1X2_MODEL_VERSION,
    CANONICAL_SCORELINE_MODEL_VERSION,
)

PROJECT_ROOT = Path(__file__).resolve().parents[1]
FEATURE_STORE = PROJECT_ROOT / "data" / "processed" / "v4_2" / "match_feature_store_p1a_asof.csv"
ARTIFACT_PATH = PROJECT_ROOT / "models" / "p1a_4" / "scoreline_reconciliation_candidate.json"


def test_reconciled_matrix_sums_to_one_and_matches_target_buckets() -> None:
    source = calibrated_scoreline_matrix(1.45, 1.05)
    target = np.asarray([0.52, 0.27, 0.21])
    reconciled = reconcile_scoreline_matrix_to_1x2(source, *target)
    assert float(reconciled.sum()) == pytest.approx(1.0, abs=1e-12)
    assert scoreline_bucket_probabilities(reconciled) == pytest.approx(target, abs=1e-12)


def test_reconciliation_preserves_relative_shape_inside_bucket() -> None:
    source = calibrated_scoreline_matrix(1.30, 0.95)
    reconciled = reconcile_scoreline_matrix_to_1x2(source, 0.45, 0.30, 0.25)
    assert reconciled[2, 0] / reconciled[1, 0] == pytest.approx(source[2, 0] / source[1, 0])
    assert reconciled[1, 1] / reconciled[0, 0] == pytest.approx(source[1, 1] / source[0, 0])


def test_zero_bucket_fallback_allocates_target_mass_safely() -> None:
    source = np.zeros((3, 3), dtype=float)
    source[0, 0] = 0.6
    source[0, 1] = 0.4
    reconciled = reconcile_scoreline_matrix_to_1x2(source, 0.40, 0.35, 0.25)
    assert float(reconciled.sum()) == pytest.approx(1.0, abs=1e-12)
    assert scoreline_bucket_probabilities(reconciled) == pytest.approx([0.40, 0.35, 0.25], abs=1e-12)
    assert reconciled[1, 0] == pytest.approx(reconciled[2, 0])
    assert reconciled[2, 0] == pytest.approx(reconciled[2, 1])


def test_candidate_artifact_is_canary_and_non_default() -> None:
    artifact = json.loads(ARTIFACT_PATH.read_text(encoding="utf-8"))
    assert artifact["scoreline_model_version"] == p1a4.SCORELINE_MODEL_VERSION
    assert artifact["one_x_two_model_version"] == CANONICAL_MATCH_1X2_MODEL_VERSION
    assert artifact["promotion"]["decision"] == "CANARY_USER_OPTION"
    assert artifact["default"] is False
    assert artifact["feature_flag_default"] is False


def test_candidate_does_not_activate_without_flag(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ENABLE_RECONCILED_GOAL_MODEL", "false")
    with pytest.raises(ValueError, match="disabled by feature flag"):
        predict_match_distribution_p1a4_reconciled(
            "Brazil",
            "Germany",
            prediction_mode="historical_replay_asof",
            as_of="2022-01-01",
            internal_authorized=True,
        )


def test_candidate_requires_explicit_internal_authorization(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ENABLE_RECONCILED_GOAL_MODEL", "true")
    with pytest.raises(ValueError, match="explicit internal authorization"):
        predict_match_distribution_p1a4_reconciled(
            "Brazil",
            "Germany",
            prediction_mode="historical_replay_asof",
            as_of="2022-01-01",
        )


def test_match_distribution_reports_separate_versions_and_exact_v41(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("ENABLE_RECONCILED_GOAL_MODEL", "true")
    p1a4.load_p1a4_artifacts.cache_clear()
    kwargs = {
        "prediction_mode": "historical_replay_asof",
        "as_of": "2022-01-01",
        "neutral": True,
        "live_overlay_enabled": False,
    }
    production = predict_match_distribution("Brazil", "Germany", **kwargs)
    candidate = predict_match_distribution_p1a4_reconciled(
        "Brazil",
        "Germany",
        internal_authorized=True,
        allow_fallback=False,
        **kwargs,
    )
    assert candidate.model_version == CANONICAL_MATCH_1X2_MODEL_VERSION
    assert candidate.sources["one_x_two_model_version"] == CANONICAL_MATCH_1X2_MODEL_VERSION
    assert candidate.sources["scoreline_model_version"] == p1a4.SCORELINE_MODEL_VERSION
    assert candidate.p_home_win == pytest.approx(production.p_home_win, abs=1e-12)
    assert candidate.p_draw == pytest.approx(production.p_draw, abs=1e-12)
    assert candidate.p_away_win == pytest.approx(production.p_away_win, abs=1e-12)
    assert sum(float(row["probability"]) for row in candidate.scoreline_matrix) == pytest.approx(1.0, abs=1e-12)
    p1a4.load_p1a4_artifacts.cache_clear()


def test_candidate_falls_back_to_production_on_artifact_failure(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("ENABLE_RECONCILED_GOAL_MODEL", "true")
    monkeypatch.setattr(p1a4, "CANDIDATE_PATH", PROJECT_ROOT / "models" / "p1a_4" / "intentionally_missing.json")
    p1a4.load_p1a4_artifacts.cache_clear()
    distribution = predict_match_distribution_p1a4_reconciled(
        "Brazil",
        "Germany",
        prediction_mode="historical_replay_asof",
        as_of="2022-01-01",
        internal_authorized=True,
        allow_fallback=True,
    )
    assert distribution.model_version == CANONICAL_MATCH_1X2_MODEL_VERSION
    assert distribution.sources["fallback_used"] is True
    assert any(warning["code"] == "p1a4_reconciled_fallback" for warning in distribution.warnings)
    p1a4.load_p1a4_artifacts.cache_clear()


def test_served_backtest_sample_runs(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ENABLE_RECONCILED_GOAL_MODEL", "true")
    p1a4.load_p1a4_artifacts.cache_clear()
    frame = pd.read_csv(FEATURE_STORE, low_memory=False)
    result = run_served_backtest(frame, sample_size=6)
    assert result["sample_size"] == 6
    assert result["max_1x2_abs_diff"] <= 1e-12
    assert result["max_matrix_sum_abs_error"] <= 1e-12
    assert result["fallback_count"] == 0
    assert result["one_x_two_model_versions"] == [CANONICAL_MATCH_1X2_MODEL_VERSION]
    assert result["scoreline_model_versions"] == [p1a4.SCORELINE_MODEL_VERSION]
    p1a4.load_p1a4_artifacts.cache_clear()


def test_public_default_and_frontend_remain_unchanged(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ENABLE_RECONCILED_GOAL_MODEL", "false")
    distribution = predict_match_distribution("Brazil", "Germany", prediction_mode="pre_match", as_of="2022-01-01")
    assert distribution.sources["1x2_model_version"] == CANONICAL_MATCH_1X2_MODEL_VERSION
    assert distribution.sources["scoreline_model_version"] == CANONICAL_SCORELINE_MODEL_VERSION
    source_root = PROJECT_ROOT / "frontend" / "react_app" / "src"
    public_source = "\n".join(path.read_text(encoding="utf-8") for path in source_root.rglob("*.ts*"))
    assert p1a4.SCORELINE_MODEL_VERSION not in public_source
    env_text = (PROJECT_ROOT / ".env.example").read_text(encoding="utf-8")
    assert "ENABLE_RECONCILED_GOAL_MODEL=false" in env_text
