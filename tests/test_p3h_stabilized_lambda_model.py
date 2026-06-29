from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from src.models.p3h_stabilized_lambda_model import (
    LAMBDA_MAX,
    LAMBDA_MIN,
    dixon_coles_scoreline_matrix,
    predict_stabilized_lambdas,
    promotion_decision,
)
from src.simulation.fast_match_sampler import sample_match_outcome_mode
from src.simulation.poisson_probability_cache import compute_match_probability_package


def lambda_frame() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "lambda_home_v31": [1.2, 2.0, 0.4],
            "lambda_away_v31": [1.0, 0.8, 2.8],
            "lambda_home_p3g": [1.5, 1.6, 0.7],
            "lambda_away_p3g": [0.9, 1.2, 2.1],
        }
    )


def test_gamma_zero_reproduces_poisson_v31_lambdas() -> None:
    frame = lambda_frame()

    prediction = predict_stabilized_lambdas(frame, gamma=0.0, clip_value=0.15, total_delta=0.0)

    assert prediction.lambda_home == pytest.approx(frame["lambda_home_v31"].to_numpy(dtype=float), abs=1e-12)
    assert prediction.lambda_away == pytest.approx(frame["lambda_away_v31"].to_numpy(dtype=float), abs=1e-12)


def test_gamma_one_with_high_clip_approximates_p3g_lambdas() -> None:
    frame = lambda_frame()

    prediction = predict_stabilized_lambdas(frame, gamma=1.0, clip_value=10.0, total_delta=0.0)

    assert prediction.lambda_home == pytest.approx(frame["lambda_home_p3g"].to_numpy(dtype=float), abs=1e-12)
    assert prediction.lambda_away == pytest.approx(frame["lambda_away_p3g"].to_numpy(dtype=float), abs=1e-12)


def test_p3h_lambdas_are_positive_and_respect_caps() -> None:
    frame = pd.DataFrame(
        {
            "lambda_home_v31": [0.001, 10.0],
            "lambda_away_v31": [0.002, 9.0],
            "lambda_home_p3g": [0.001, 12.0],
            "lambda_away_p3g": [0.002, 11.0],
        }
    )

    prediction = predict_stabilized_lambdas(frame, gamma=1.0, clip_value=10.0, total_delta=0.08)

    assert float(prediction.lambda_home.min()) >= LAMBDA_MIN
    assert float(prediction.lambda_away.min()) >= LAMBDA_MIN
    assert float(prediction.lambda_home.max()) <= LAMBDA_MAX
    assert float(prediction.lambda_away.max()) <= LAMBDA_MAX


def test_p3h_scoreline_matrix_sums_to_one_and_has_no_negative_probabilities() -> None:
    matrix = dixon_coles_scoreline_matrix(1.65, 1.10, rho=-0.10, max_goals=10)

    assert float(matrix.sum()) == pytest.approx(1.0, abs=1e-12)
    assert float(matrix.min()) >= 0.0


def test_p2f_metadata_does_not_affect_p3h_lambdas() -> None:
    frame = lambda_frame()
    contaminated = frame.copy()
    contaminated["decision_policy"] = "p2f_elo_conditional_draw_threshold"
    contaminated["decision_result_type"] = "draw"

    clean = predict_stabilized_lambdas(frame, gamma=0.25, clip_value=0.35, total_delta=-0.02)
    with_p2f = predict_stabilized_lambdas(contaminated, gamma=0.25, clip_value=0.35, total_delta=-0.02)

    assert with_p2f.lambda_home == pytest.approx(clean.lambda_home, abs=1e-12)
    assert with_p2f.lambda_away == pytest.approx(clean.lambda_away, abs=1e-12)


def test_simulation_output_does_not_expose_decision_policy_fields_for_p3h() -> None:
    package = compute_match_probability_package("France", "Spain", 1.5, 1.2)
    package["decision_policy"] = "p2f_elo_conditional_draw_threshold"
    package["decision_result_type"] = "draw"

    outcome = sample_match_outcome_mode(package, np.random.default_rng(11), mode="favorite")

    assert "decision_policy" not in outcome
    assert "decision_result_type" not in outcome


def test_failed_p3h_guardrails_do_not_promote_to_production() -> None:
    checks = {
        "rolling_mean_scoreline_log_loss_improves": True,
        "material_fold_worse_count_ok": False,
        "test_scoreline_log_loss_not_materially_worse": False,
        "global_scoreline_log_loss_improves": True,
        "total_goals_bias_improves": True,
        "total_goals_bias_under_0_10": True,
        "over_2_5_guardrail_ok": False,
        "exact_top1_at_or_above_baseline": True,
        "one_x_two_log_loss_improves": True,
        "tests_passed": True,
        "p2f_untouched": True,
    }

    decision = promotion_decision(
        checks,
        selected_parameters={
            "gamma": 0.25,
            "clip_value": 0.35,
            "total_delta": -0.02,
            "rho_strategy": "expected_total_bin",
        },
    )

    assert decision["promote_to_shadow"] is True
    assert decision["promote_to_production"] is False
    assert decision["production_change_recommended"] is False
    assert decision["selected_gamma"] == 0.25
    assert decision["selected_clip"] == 0.35
    assert decision["selected_total_delta"] == -0.02
    assert decision["selected_rho_strategy"] == "expected_total_bin"


def test_p3h_report_contains_explicit_decision_when_generated() -> None:
    report_path = Path("reports/p3h_stabilized_lambda_model_report.md")
    if not report_path.exists():
        pytest.skip("P3H report artifact has not been generated yet.")

    text = report_path.read_text(encoding="utf-8")

    for field in [
        "promote_to_shadow",
        "promote_to_production",
        "production_change_recommended",
        "selected_gamma",
        "selected_clip",
        "selected_total_delta",
        "selected_rho_strategy",
        "reason",
    ]:
        assert field in text
