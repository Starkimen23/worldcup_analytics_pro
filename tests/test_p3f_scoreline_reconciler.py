from __future__ import annotations

import numpy as np
import pytest

from src.models.p3f_scoreline_reconciler import (
    bucket_probabilities,
    poisson_scoreline_matrix,
    reconcile_scoreline_matrix,
)
from src.simulation.fast_match_sampler import sample_match_outcome_mode
from src.simulation.poisson_probability_cache import compute_match_probability_package


def test_reconciled_matrix_sums_to_one_and_has_no_negative_probabilities() -> None:
    raw = poisson_scoreline_matrix(1.6, 1.1, max_goals=8)
    result = reconcile_scoreline_matrix(raw, {"home_win": 0.49, "draw": 0.31, "away_win": 0.20})

    assert float(result.matrix.sum()) == pytest.approx(1.0, abs=1e-12)
    assert float(result.matrix.min()) >= 0.0


def test_reconciled_buckets_respect_blended_target() -> None:
    raw = poisson_scoreline_matrix(1.5, 1.3, max_goals=8)
    result = reconcile_scoreline_matrix(
        raw,
        {"home_win": 0.42, "draw": 0.36, "away_win": 0.22},
        alpha=1.0,
        beta=0.05,
    )

    assert result.reconciled_buckets == pytest.approx(
        {"home_win": 0.42, "draw": 0.36, "away_win": 0.22},
        abs=1e-10,
    )


def test_alpha_zero_reproduces_raw_poisson_matrix_when_beta_zero() -> None:
    raw = poisson_scoreline_matrix(1.8, 0.9, max_goals=8)
    result = reconcile_scoreline_matrix(
        raw,
        {"home_win": 0.30, "draw": 0.40, "away_win": 0.30},
        alpha=0.0,
        beta=0.0,
    )

    assert result.matrix == pytest.approx(raw, abs=1e-12)
    assert result.reconciled_buckets == pytest.approx(bucket_probabilities(raw), abs=1e-12)


def test_beta_zero_matches_default_total_goals_tilt() -> None:
    raw = poisson_scoreline_matrix(1.2, 1.4, max_goals=8)
    target = {"home_win": 0.28, "draw": 0.35, "away_win": 0.37}

    default_result = reconcile_scoreline_matrix(raw, target, alpha=0.75)
    zero_beta_result = reconcile_scoreline_matrix(raw, target, alpha=0.75, beta=0.0)

    assert zero_beta_result.matrix == pytest.approx(default_result.matrix, abs=1e-12)


def test_p2f_decision_metadata_does_not_affect_scoreline_matrix() -> None:
    raw = poisson_scoreline_matrix(1.7, 1.2, max_goals=8)
    target_only = {"home_win": 0.44, "draw": 0.34, "away_win": 0.22}
    payload_with_p2f = {
        **target_only,
        "decision_policy": "p2f_elo_conditional_draw_threshold",
        "decision_result_type": "draw",
    }

    result_from_target = reconcile_scoreline_matrix(raw, target_only, alpha=1.0)
    result_from_payload = reconcile_scoreline_matrix(raw, payload_with_p2f, alpha=1.0)

    assert result_from_payload.matrix == pytest.approx(result_from_target.matrix, abs=1e-12)


def test_simulator_does_not_expose_served_decision_metadata() -> None:
    package = compute_match_probability_package("Brazil", "Japan", 1.8, 1.0)
    package["decision_policy"] = "p2f_elo_conditional_draw_threshold"
    package["decision_result_type"] = "draw"
    rng = np.random.default_rng(7)

    outcome = sample_match_outcome_mode(package, rng, mode="favorite")

    assert "decision_policy" not in outcome
    assert "decision_result_type" not in outcome
