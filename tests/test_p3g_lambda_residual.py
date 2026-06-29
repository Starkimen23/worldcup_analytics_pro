from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from backend.services.prediction_pipeline import build_match_prediction_payload
from src.models.p3g_lambda_residual import (
    LAMBDA_MAX,
    LAMBDA_MIN,
    P3G_FEATURE_NAMES,
    poisson_scoreline_matrix,
    predict_lambdas,
    promotion_decision,
)
from src.simulation.fast_match_sampler import sample_match_outcome_mode
from src.simulation.poisson_probability_cache import compute_match_probability_package


class FixedLambdaModel:
    def __init__(self, values: list[float]) -> None:
        self.values = np.asarray(values, dtype=float)

    def predict(self, dmatrix) -> np.ndarray:  # noqa: ANN001
        return self.values[: dmatrix.num_row()]


def feature_frame(rows: int = 2) -> pd.DataFrame:
    data = {name: np.zeros(rows, dtype=float) for name in P3G_FEATURE_NAMES}
    data["lambda_home_v31"] = np.asarray([1.2, 2.0][:rows], dtype=float)
    data["lambda_away_v31"] = np.asarray([1.0, 0.8][:rows], dtype=float)
    data["log_lambda_home_v31"] = np.log(data["lambda_home_v31"])
    data["log_lambda_away_v31"] = np.log(data["lambda_away_v31"])
    data["expected_total_goals_v31"] = data["lambda_home_v31"] + data["lambda_away_v31"]
    return pd.DataFrame(data)


def test_p3g_produces_positive_capped_lambdas() -> None:
    features = feature_frame()

    prediction = predict_lambdas(
        FixedLambdaModel([0.001, 9.0]),
        FixedLambdaModel([0.04, 8.0]),
        features,
    )

    assert prediction.lambda_home.min() >= LAMBDA_MIN
    assert prediction.lambda_away.min() >= LAMBDA_MIN
    assert prediction.lambda_home.max() <= LAMBDA_MAX
    assert prediction.lambda_away.max() <= LAMBDA_MAX


def test_p3g_scoreline_matrix_sums_to_one_and_has_no_negative_probabilities() -> None:
    matrix = poisson_scoreline_matrix(1.65, 1.10, max_goals=10)

    assert float(matrix.sum()) == pytest.approx(1.0, abs=1e-12)
    assert float(matrix.min()) >= 0.0


def test_p2f_metadata_does_not_affect_p3g_prediction() -> None:
    features = feature_frame()
    with_p2f = features.copy()
    with_p2f["decision_policy"] = "p2f_elo_conditional_draw_threshold"
    with_p2f["decision_result_type"] = "draw"
    home_model = FixedLambdaModel([1.1, 2.2])
    away_model = FixedLambdaModel([0.9, 1.4])

    clean = predict_lambdas(home_model, away_model, features)
    contaminated = predict_lambdas(home_model, away_model, with_p2f)

    assert contaminated.lambda_home == pytest.approx(clean.lambda_home)
    assert contaminated.lambda_away == pytest.approx(clean.lambda_away)


def test_simulation_output_does_not_expose_decision_policy_fields() -> None:
    package = compute_match_probability_package("France", "Spain", 1.5, 1.2)
    package["decision_policy"] = "p2f_elo_conditional_draw_threshold"
    package["decision_result_type"] = "draw"

    outcome = sample_match_outcome_mode(package, np.random.default_rng(11), mode="favorite")

    assert "decision_policy" not in outcome
    assert "decision_result_type" not in outcome


def test_failed_p3g_guardrails_do_not_promote_to_production() -> None:
    checks = {
        "validation_scoreline_log_loss_improves": True,
        "test_scoreline_log_loss_not_worse": False,
        "global_scoreline_log_loss_improves": True,
        "total_goals_bias_improves": True,
        "over_2_5_gap_not_worse": False,
        "exact_score_top1_not_materially_worse": True,
        "p2f_simulation_separation_ok": True,
        "test_scoreline_log_loss_improves": False,
        "total_goals_bias_under_0_10": True,
        "over_2_5_gap_under_0_012": False,
        "exact_score_top1_at_or_above_baseline": True,
        "tests_passed": True,
    }

    decision = promotion_decision(checks)

    assert decision["promote_to_shadow"] is False
    assert decision["promote_to_production"] is False
    assert decision["production_change_recommended"] is False


def test_current_prediction_endpoint_contract_still_works() -> None:
    payload = build_match_prediction_payload(
        "Brazil",
        "Japan",
        prediction_mode="pre_match",
        as_of="2026-06-29",
        live_overlay_enabled=False,
    )

    assert payload["1x2_model_version"] == "v4_1_weighted_softmax_elo_form"
    assert payload["decision_policy"] == "p2f_elo_conditional_draw_threshold"
    assert "prob_team_a_win" in payload or "p_home_win" in payload
