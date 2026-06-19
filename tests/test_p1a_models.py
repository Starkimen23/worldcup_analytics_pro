from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from backend.services.prediction_pipeline import predict_match_distribution
from backend.services.v4_prediction_service import SUPPORTED_V4_MODEL_VERSIONS, V4_MODEL_VERSION
from scripts.v4.train_p1a_goal_model import goal_metrics, predict_goal_distribution, scoreline_matrix
from scripts.v4.train_v4_2_p1a_model import LABELS, train_and_compare


PROJECT_ROOT = Path(__file__).resolve().parents[1]
FEATURE_STORE = PROJECT_ROOT / "data" / "processed" / "v4_2" / "match_feature_store_p1a_asof.csv"
V42_MODEL = PROJECT_ROOT / "models" / "v4_2" / "v4_2_p1a_candidate.json"
GOAL_MODEL = PROJECT_ROOT / "models" / "p1a" / "goal_model_p1a.json"


def test_v42_candidate_artifact_schema_and_probability_shape() -> None:
    payload = json.loads(V42_MODEL.read_text(encoding="utf-8"))
    weights = np.asarray(payload["weights"], dtype=float)
    assert payload["model_version"] == "v4_2_p1a_weighted_softmax_candidate"
    assert payload["feature_set_version"] == "p1a_asof_v1"
    assert payload["labels"] == LABELS
    assert weights.shape == (len(payload["feature_names"]) + 1, 3)
    assert payload["p1a_candidate"] is True
    assert payload["default"] is False


def test_p1a_backtest_sample_runs() -> None:
    frame = pd.read_csv(FEATURE_STORE, low_memory=False)
    dates = pd.to_datetime(frame["match_date"])
    sample = pd.concat(
        [
            frame[dates.dt.year < 2010].tail(80),
            frame[(dates.dt.year >= 2010) & (dates.dt.year < 2018)].head(80),
            frame[dates.dt.year >= 2018].head(80),
        ],
        ignore_index=True,
    )
    result = train_and_compare(sample, epochs=3, learning_rate=0.02, l2=0.02)
    assert set(result["metrics"]["split"]) == {"train", "validation", "test"}
    assert result["predictions"]["prob_home_win"].between(0, 1).all()


def test_goal_distribution_and_matrix_are_normalized() -> None:
    matrix = scoreline_matrix(1.4, 1.1)
    distribution = predict_goal_distribution(1.4, 1.1)
    assert float(matrix.sum()) == pytest.approx(1.0, abs=1e-12)
    assert distribution["p_home_win"] + distribution["p_draw"] + distribution["p_away_win"] == pytest.approx(1.0, abs=1e-12)
    assert sum(item["probability"] for item in distribution["scoreline_matrix"]) == pytest.approx(1.0, abs=1e-12)


def test_goal_model_artifact_is_candidate_not_default() -> None:
    payload = json.loads(GOAL_MODEL.read_text(encoding="utf-8"))
    assert payload["model_family"] == "independent_poisson_regression"
    assert len(payload["beta_home"]) == len(payload["features"]) + 1
    assert len(payload["beta_away"]) == len(payload["features"]) + 1
    assert payload["p1a_candidate"] is True
    assert payload["default"] is False


def test_goal_metric_sample_runs() -> None:
    rows = [
        {
            "actual_result": "home_win",
            "home_score": 2,
            "away_score": 1,
            "expected_goals_home": 1.5,
            "expected_goals_away": 1.0,
            "prob_home_win": 0.5,
            "prob_draw": 0.25,
            "prob_away_win": 0.25,
            "prob_over_2_5": 0.45,
        }
    ]
    metrics = goal_metrics(rows)
    assert metrics["evaluated_matches"] == 1
    assert metrics["goal_rmse"] > 0


def test_failed_gate_does_not_replace_or_expose_v41_default() -> None:
    candidate = json.loads(V42_MODEL.read_text(encoding="utf-8"))
    assert candidate["promotion"]["promotable"] is False
    assert V4_MODEL_VERSION == "v4_1_weighted_softmax_elo_form"
    assert V4_MODEL_VERSION in SUPPORTED_V4_MODEL_VERSIONS
    assert candidate["model_version"] not in SUPPORTED_V4_MODEL_VERSIONS
    with pytest.raises(ValueError):
        predict_match_distribution("Brazil", "Germany", model_version=candidate["model_version"])
    distribution = predict_match_distribution(
        "Brazil",
        "Germany",
        model_version=V4_MODEL_VERSION,
        prediction_mode="historical_replay_asof",
        as_of="2018-01-01",
    )
    assert distribution.model_version == V4_MODEL_VERSION
    assert distribution.p_home_win + distribution.p_draw + distribution.p_away_win == pytest.approx(1.0, abs=2e-4)

