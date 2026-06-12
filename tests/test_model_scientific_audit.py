from __future__ import annotations

import pandas as pd

from backend.services.explainability_service import explain_match_prediction
from backend.services.v4_prediction_service import V4_MODEL_VERSION
from scripts import audit_model_scientific as audit


def test_scientific_audit_declares_required_outputs() -> None:
    outputs = {
        audit.OUT_INVENTORY.name,
        audit.OUT_JOIN_COVERAGE.name,
        audit.OUT_UNMATCHED.name,
        audit.OUT_FEATURE_COVERAGE.name,
        audit.OUT_LEAKAGE.name,
        audit.OUT_FEATURE_AUDIT.name,
        audit.OUT_BASELINE_CSV.name,
        audit.OUT_BASELINE_MD.name,
        audit.OUT_TEMPORAL.name,
        audit.OUT_LOTO.name,
        audit.OUT_RECENT.name,
        audit.OUT_COVERAGE.name,
        audit.OUT_STRESS.name,
        audit.OUT_CALIBRATION_BUCKETS.name,
        audit.OUT_CALIBRATION_MD.name,
        audit.OUT_WEIGHT_GRID.name,
        audit.OUT_WEIGHT_SELECTION.name,
        audit.OUT_SELECTED_CONFIG.name,
        audit.OUT_SIM_REPORT.name,
        audit.OUT_SCORE_MATRIX.name,
        audit.OUT_EXECUTIVE.name,
    }

    required = {
        "data_inventory_model_audit.csv",
        "model_join_coverage.csv",
        "model_unmatched_teams.csv",
        "model_feature_coverage_by_team.csv",
        "leakage_audit_report.md",
        "feature_audit_report.md",
        "model_baseline_comparison.csv",
        "model_baseline_comparison.md",
        "backtest_temporal.csv",
        "backtest_leave_tournament_out.csv",
        "backtest_recent_era.csv",
        "backtest_coverage_segments.csv",
        "backtest_stress_segments.csv",
        "calibration_buckets.csv",
        "calibration_report.md",
        "model_v31_weight_grid.csv",
        "model_v31_weight_selection.md",
        "model_v31_selected_config.json",
        "simulation_validation_report.md",
        "score_matrix_validation.csv",
        "MODEL_AUDIT_WC2026.md",
    }

    assert required <= outputs


def test_uniform_random_baseline_is_not_home_argmax_biased() -> None:
    prepared = pd.DataFrame(
        {
            "match_id": list(range(9)),
            "tournament_id": ["T"] * 9,
            "tournament_name": ["Synthetic"] * 9,
            "year": [2022] * 9,
            "match_date": ["2022-01-01"] * 9,
            "home_team_name": ["A"] * 9,
            "away_team_name": ["B"] * 9,
            "home_team_score": [1] * 9,
            "away_team_score": [0] * 9,
            "actual_result": ["home_win"] * 9,
        }
    )

    result = audit.evaluate_uniform_random_baseline(prepared)

    assert set(result["predicted_result"]).issubset({"home_win", "draw", "away_win"})
    assert result["predicted_result"].nunique() > 1
    assert result["prob_home_win"].eq(1 / 3).all()
    assert result["prob_draw"].eq(1 / 3).all()
    assert result["prob_away_win"].eq(1 / 3).all()


def test_explain_match_prediction_returns_structured_coverage() -> None:
    explanation = explain_match_prediction("France", "Brazil")

    probabilities = explanation["probabilities"]
    probability_sum = sum(value for value in probabilities.values() if value is not None)

    assert explanation["model_version"] == V4_MODEL_VERSION
    assert abs(probability_sum - 1.0) <= 0.002
    assert explanation["summary"]
    assert explanation["main_drivers"]
    assert explanation["risk_factors"]
    assert set(explanation["data_coverage"]) >= {"team_a", "team_b", "methodology_disclaimer"}
