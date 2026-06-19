from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import pytest

from backend.services import p1a_2_prediction_service as p1a2
from backend.services.prediction_pipeline import (
    predict_match_distribution,
    predict_match_distribution_p1a2_shadow,
)
from scripts.v4.backtest_p1a_2_1x2g_served import run_served_backtest
from src.prediction_modes import CANONICAL_MATCH_1X2_MODEL_VERSION, CANONICAL_SCORELINE_MODEL_VERSION


PROJECT_ROOT = Path(__file__).resolve().parents[1]
FEATURE_STORE = PROJECT_ROOT / "data" / "processed" / "v4_2" / "match_feature_store_p1a_asof.csv"


def test_default_remains_v41_plus_poisson_v31(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ENABLE_GOAL_MODEL_SHADOW", "false")
    distribution = predict_match_distribution("Brazil", "Germany", prediction_mode="pre_match", as_of="2022-01-01")
    assert distribution.model_version == CANONICAL_MATCH_1X2_MODEL_VERSION
    assert distribution.sources["1x2_model_version"] == CANONICAL_MATCH_1X2_MODEL_VERSION
    assert distribution.sources["scoreline_model_version"] == CANONICAL_SCORELINE_MODEL_VERSION


def test_shadow_candidate_requires_flag_or_internal_authorization(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ENABLE_GOAL_MODEL_SHADOW", "false")
    with pytest.raises(ValueError, match="disabled"):
        predict_match_distribution_p1a2_shadow("Brazil", "Germany", prediction_mode="historical_replay_asof", as_of="2022-01-01")
    distribution = predict_match_distribution_p1a2_shadow(
        "Brazil",
        "Germany",
        prediction_mode="historical_replay_asof",
        as_of="2022-01-01",
        internal_authorized=True,
        allow_fallback=False,
    )
    assert distribution.model_version == p1a2.CANDIDATE_MODEL_VERSION


def test_public_pipeline_does_not_expose_shadow_candidate(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ENABLE_EXPERIMENTAL_1X2G", "true")
    with pytest.raises(ValueError):
        predict_match_distribution("Brazil", "Germany", model_version=p1a2.CANDIDATE_MODEL_VERSION)


def test_shadow_falls_back_safely_when_artifact_is_missing(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("ENABLE_GOAL_MODEL_SHADOW", "false")
    monkeypatch.setattr(p1a2, "GOAL_MODELS_PATH", tmp_path / "missing.json")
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
    assert any(warning["code"] == "p1a2_shadow_fallback" for warning in distribution.warnings)
    p1a2.load_p1a2_artifacts.cache_clear()


def test_shadow_match_distribution_reports_separate_versions(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ENABLE_GOAL_MODEL_SHADOW", "false")
    p1a2.load_p1a2_artifacts.cache_clear()
    distribution = predict_match_distribution_p1a2_shadow(
        "Brazil",
        "Germany",
        prediction_mode="historical_replay_asof",
        as_of="2022-01-01",
        internal_authorized=True,
        allow_fallback=False,
    )
    assert distribution.sources["one_x_two_model_version"] == p1a2.CANDIDATE_MODEL_VERSION
    assert distribution.sources["scoreline_model_version"] == p1a2.CANDIDATE_SCORELINE_VERSION
    assert distribution.sources["promotion_status"] == "SHADOW_ONLY"
    assert distribution.sources["fallback_used"] is False
    assert sum(item["probability"] for item in distribution.scoreline_matrix) == pytest.approx(1.0, abs=1e-6)


def test_served_backtest_sample_runs(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ENABLE_GOAL_MODEL_SHADOW", "false")
    frame = pd.read_csv(FEATURE_STORE, low_memory=False)
    result = run_served_backtest(frame, sample_size=8)
    assert result["sample_size"] == 8
    assert {row["served_model"] for row in result["metrics"]} == {"production_v4_1", "p1a2_shadow"}


def test_frontend_does_not_offer_shadow_candidate() -> None:
    source_root = PROJECT_ROOT / "frontend" / "react_app" / "src"
    public_source = "\n".join(path.read_text(encoding="utf-8") for path in source_root.rglob("*.ts*"))
    assert p1a2.CANDIDATE_MODEL_VERSION not in public_source


def test_env_defaults_keep_experimental_selection_off() -> None:
    env_text = (PROJECT_ROOT / ".env.example").read_text(encoding="utf-8")
    assert "ENABLE_EXPERIMENTAL_1X2G=false" in env_text
    assert "ENABLE_GOAL_MODEL_SHADOW=true" in env_text

