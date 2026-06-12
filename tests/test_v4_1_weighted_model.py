from __future__ import annotations

from pathlib import Path

import pandas as pd

from backend.services.v4_prediction_service import V4_MODEL_VERSION, predict_match_v4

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
    total = (
        prediction["prob_team_a_win"]
        + prediction["prob_draw"]
        + prediction["prob_team_b_win"]
    )
    assert abs(total - 1.0) <= 0.002
