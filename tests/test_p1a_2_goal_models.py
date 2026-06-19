from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from scripts.v4.train_p1a_2_1x2g_candidate import blend_probability_arrays, evaluate_promotion_gates
from src.models.p1a2_goal import P1A2GoalModel, calibrated_scoreline_matrix


PROJECT_ROOT = Path(__file__).resolve().parents[1]
GOAL_ARTIFACT = PROJECT_ROOT / "models" / "p1a_2" / "goal_model_candidates.json"
CANDIDATE_ARTIFACT = PROJECT_ROOT / "models" / "p1a_2" / "draft_analytica_1x2g_v1_candidate.json"


def test_p1a2_scoreline_matrix_is_normalized_and_lambdas_positive() -> None:
    artifact = json.loads(GOAL_ARTIFACT.read_text(encoding="utf-8"))
    model = P1A2GoalModel.from_artifact(artifact)
    raw = {name: 0.0 for name in model.features}
    raw.update({"neutral": 1.0, "competition_weight": 1.25, "is_major_tournament": 1.0})
    prediction = model.predict(raw)
    assert model.lambda_min <= prediction["lambda_home"] <= model.lambda_max
    assert model.lambda_min <= prediction["lambda_away"] <= model.lambda_max
    assert sum(row["probability"] for row in prediction["scoreline_matrix"]) == pytest.approx(1.0, abs=1e-6)
    assert prediction["p_home_win"] + prediction["p_draw"] + prediction["p_away_win"] == pytest.approx(1.0, abs=1e-12)


def test_dixon_coles_matrix_is_valid() -> None:
    matrix = calibrated_scoreline_matrix(1.4, 1.1, rho=-0.05)
    assert float(matrix.sum()) == pytest.approx(1.0, abs=1e-12)
    assert (matrix >= 0).all()


def test_1x2_blend_is_normalized() -> None:
    v41 = np.array([[0.45, 0.28, 0.27]])
    goal = np.array([[0.50, 0.24, 0.26]])
    blended = blend_probability_arrays(v41, goal, 0.4)
    assert blended.sum(axis=1)[0] == pytest.approx(1.0)
    with pytest.raises(ValueError):
        blend_probability_arrays(v41, goal, 1.1)


def test_promotion_gate_rejects_probability_regression() -> None:
    metrics = pd.DataFrame(
        [
            {"variant": "production_v4_1_poisson_v31", "split": "test", "log_loss": 0.88, "brier_score": 0.51, "ece": 0.02, "draw_f1": 0.23},
            {"variant": "blended_1x2_best_goal_p1a_2", "split": "test", "log_loss": 0.90, "brier_score": 0.53, "ece": 0.04, "draw_f1": 0.10},
        ]
    )
    goal_artifact = {"best_model": "best", "models": {"best": {"lambda_min": 0.2, "lambda_max": 4.0}}}
    decision = evaluate_promotion_gates(metrics, [], goal_artifact, 0.4, pd.DataFrame())
    assert decision["decision"] == "DO_NOT_PROMOTE"
    assert decision["default_ready"] is False


def test_materialized_promotion_is_shadow_only() -> None:
    candidate = json.loads(CANDIDATE_ARTIFACT.read_text(encoding="utf-8"))
    assert candidate["promotion_status"] == "SHADOW_ONLY"
    assert candidate["default"] is False
    assert candidate["feature_flags"]["ENABLE_EXPERIMENTAL_1X2G"] is False

