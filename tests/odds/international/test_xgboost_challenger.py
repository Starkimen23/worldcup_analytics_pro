from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from scripts.models.audit_xgboost_calibration_blend import (
    blend_probs,
    select_alpha,
)
from scripts.models.audit_v4_1_draw_threshold_optimization import (
    build_threshold_sweep,
    classify_with_draw_threshold,
    select_thresholds,
)
from scripts.models.audit_v4_1_draw_offset import apply_draw_offset
from scripts.models.audit_v4_1_dirichlet_calibration import apply_dirichlet
from scripts.models.audit_v4_1_dirichlet_draw_floor import apply_draw_floor
from scripts.models.audit_v4_1_elo_conditional_threshold import classify_elo_conditional
from scripts.backtests.generate_xgboost_predictions_for_odds_fixtures import DEFAULT_OUTPUT
from scripts.models.train_xgboost_1x2_challenger import (
    FEATURE_NAMES,
    apply_temperature,
    assert_no_forbidden_features,
    make_temporal_splits,
    normalize_probabilities,
)
from scripts.reports.build_worldcup_matchday_decision_report import (
    build_matchday_decision_report,
)
from scripts.reports.compare_v4_1_xgboost_worldcup_candidates import (
    classify_agreement_status,
)


def test_xgboost_training_respects_temporal_split_policy() -> None:
    frame = _training_frame([2009, 2010, 2017, 2018, 2022])

    splits = make_temporal_splits(frame, FEATURE_NAMES)

    assert splits["train"]["max_year"] < 2010
    assert splits["validation"]["min_year"] >= 2010
    assert splits["validation"]["max_year"] < 2018
    assert splits["test"]["min_year"] >= 2018


def test_xgboost_probabilities_sum_to_one() -> None:
    raw = np.asarray([[2.0, 1.0, 1.0], [0.1, 0.2, 0.7]], dtype=float)

    probs = apply_temperature(normalize_probabilities(raw), temperature=1.35)

    assert np.allclose(probs.sum(axis=1), 1.0)
    assert np.all(probs >= 0.0)


def test_xgboost_feature_list_does_not_use_odds() -> None:
    assert_no_forbidden_features(FEATURE_NAMES)
    assert not any("odds" in feature.casefold() for feature in FEATURE_NAMES)


def test_generated_xgboost_predictions_sum_to_one_when_present() -> None:
    path = Path(DEFAULT_OUTPUT)
    if not path.exists():
        return
    predictions = pd.read_csv(path)

    sums = predictions[["p_home_xgb", "p_draw_xgb", "p_away_xgb"]].sum(axis=1)

    assert np.allclose(sums.to_numpy(dtype=float), 1.0)
    assert predictions["diagnostic_only"].astype(bool).all()


def test_comparator_detects_confirmed_by_xgb() -> None:
    status = classify_agreement_status(
        p_xgb=0.55,
        p_market=0.48,
        ev_xgb=0.10,
        edge_xgb=0.07,
        ev_threshold=0.03,
        edge_threshold=0.02,
    )

    assert status == "confirmed_by_xgb"


def test_comparator_detects_contradicted_by_xgb() -> None:
    status = classify_agreement_status(
        p_xgb=0.44,
        p_market=0.48,
        ev_xgb=0.02,
        edge_xgb=-0.04,
        ev_threshold=0.03,
        edge_threshold=0.02,
    )

    assert status == "contradicted_by_xgb"


def test_matchday_report_is_generated() -> None:
    comparison = pd.DataFrame(
        [
            {
                "fixture": "Brazil vs Japan",
                "outcome": "away",
                "p_v4_1_adjusted": 0.31,
                "p_xgb": 0.32,
                "p_market_median": 0.18,
                "odds_taken": 5.70,
                "EV_v4_1_adjusted": 0.76,
                "EV_xgb": 0.82,
                "agreement_status": "confirmed_by_xgb",
                "final_today_status": "paper_track_primary",
                "baseline_status": "primary_strict",
                "source": "baseline_candidate",
                "reason": "test",
            }
        ]
    )
    odds = pd.DataFrame(
        [
            {
                "source_fixture_id": "fixture-1",
                "kickoff_utc": "2026-06-29T17:00:00+00:00",
                "home_team_raw": "Brazil",
                "away_team_raw": "Japan",
                "bookmaker": "market_best",
            }
        ]
    )

    report = build_matchday_decision_report(comparison, odds)

    assert "World Cup 2026 Matchday Decision Report" in report
    assert "Brazil vs Japan" in report
    assert "diagnostic_only: `true`" in report


def test_xgboost_workflow_does_not_touch_production_prediction_service() -> None:
    service_path = Path("backend/services/v4_prediction_service.py")
    service_text = service_path.read_text(encoding="utf-8")

    assert "xgboost_1x2_challenger" not in service_text
    assert "xgb_1x2_challenger" not in service_text


def test_p1b_blend_alpha_selected_by_validation_log_loss() -> None:
    grid = pd.DataFrame(
        [
            {"split": "validation", "alpha": 0.0, "log_loss": 0.91, "ece": 0.02, "abs_draw_calibration_gap": 0.05},
            {"split": "validation", "alpha": 0.4, "log_loss": 0.89, "ece": 0.03, "abs_draw_calibration_gap": 0.04},
            {"split": "validation", "alpha": 0.8, "log_loss": 0.90, "ece": 0.01, "abs_draw_calibration_gap": 0.03},
            {"split": "test", "alpha": 0.2, "log_loss": 0.10, "ece": 0.01, "abs_draw_calibration_gap": 0.01},
        ]
    )

    assert select_alpha(grid) == 0.4


def test_p1b_blend_probabilities_sum_to_one() -> None:
    v4_probs = np.asarray([[0.50, 0.25, 0.25], [0.20, 0.30, 0.50]])
    xgb_probs = np.asarray([[0.40, 0.35, 0.25], [0.10, 0.25, 0.65]])

    blended = blend_probs(v4_probs, xgb_probs, alpha=0.35)

    assert np.allclose(blended.sum(axis=1), 1.0)
    assert np.all(blended >= 0.0)


def test_p1b_metadata_never_promotes_production() -> None:
    metadata_path = Path("models/xgboost/xgb_calibration_blend_audit_metadata.json")
    if not metadata_path.exists():
        return
    metadata = metadata_path.read_text(encoding="utf-8")

    assert '"diagnostic_only": true' in metadata
    assert '"promote_to_production": false' in metadata


def test_p2a_draw_threshold_classifier_uses_draw_gate_then_home_away() -> None:
    probs = np.asarray(
        [
            [0.38, 0.34, 0.28],
            [0.45, 0.36, 0.19],
            [0.25, 0.20, 0.55],
        ]
    )

    predicted = classify_with_draw_threshold(probs, threshold=0.35)

    assert predicted.tolist() == [0, 1, 2]


def test_p2a_threshold_selection_uses_validation_rows_only() -> None:
    predictions = pd.DataFrame(
        [
            *_prediction_rows("validation", [0.60, 0.20, 0.20], "home_win", 4),
            *_prediction_rows("validation", [0.25, 0.36, 0.39], "draw", 4),
            *_prediction_rows("validation", [0.20, 0.20, 0.60], "away_win", 4),
            *_prediction_rows("test", [0.10, 0.90, 0.00], "home_win", 6),
            *_prediction_rows("test", [0.00, 0.90, 0.10], "away_win", 6),
        ]
    )
    sweep = build_threshold_sweep(predictions, np.asarray([0.30, 0.35, 0.40]))

    selection = select_thresholds(sweep)

    assert selection["recommended"]["split"] == "validation"
    assert selection["recommended"]["decision_policy"] == "draw_threshold"


def test_p2a_metadata_never_promotes_production() -> None:
    metadata_path = Path("models/xgboost/p2a_v4_1_draw_threshold_metadata.json")
    if not metadata_path.exists():
        return
    metadata = metadata_path.read_text(encoding="utf-8")

    assert '"diagnostic_only": true' in metadata
    assert '"promote_to_production": false' in metadata
    assert '"probabilities_changed": false' in metadata


def test_p2e_draw_offset_preserves_simplex_and_raises_draw_probability() -> None:
    probs = np.asarray([[0.50, 0.20, 0.30], [0.25, 0.35, 0.40]], dtype=float)

    adjusted = apply_draw_offset(probs, draw_offset=0.05)

    assert np.allclose(adjusted.sum(axis=1), 1.0)
    assert np.all(adjusted[:, 1] > probs[:, 1])


def test_p2e_metadata_never_promotes_production() -> None:
    metadata_path = Path("models/xgboost/p2e_v4_1_draw_offset_metadata.json")
    if not metadata_path.exists():
        return
    metadata = metadata_path.read_text(encoding="utf-8")

    assert '"diagnostic_only": true' in metadata
    assert '"promote_to_production": false' in metadata


def test_p2b_dirichlet_preserves_simplex() -> None:
    probs = np.asarray([[0.50, 0.20, 0.30], [0.25, 0.35, 0.40]], dtype=float)
    calibrator = {
        "matrix": np.eye(3).tolist(),
        "bias": [0.0, 0.0, 0.0],
    }

    calibrated = apply_dirichlet(probs, calibrator)

    assert np.allclose(calibrated.sum(axis=1), 1.0)
    assert np.all(calibrated >= 0.0)


def test_p2b_metadata_never_promotes_production() -> None:
    metadata_path = Path("models/v4/p2b_v4_1_dirichlet_calibration_metadata.json")
    if not metadata_path.exists():
        return
    metadata = metadata_path.read_text(encoding="utf-8")

    assert '"diagnostic_only": true' in metadata
    assert '"promote_to_production": false' in metadata


def test_p2f_elo_conditional_threshold_segments_draw_decisions() -> None:
    probs = np.asarray(
        [
            [0.40, 0.33, 0.27],
            [0.41, 0.36, 0.23],
            [0.34, 0.39, 0.27],
        ],
        dtype=float,
    )
    elo_abs = np.asarray([30.0, 100.0, 220.0], dtype=float)

    predicted = classify_elo_conditional(
        probs,
        elo_abs,
        close_threshold=0.325,
        medium_threshold=0.375,
    )

    assert predicted.tolist() == [1, 0, 0]


def test_p2f_metadata_promotes_production_decision_layer() -> None:
    metadata_path = Path("models/v4/p2f_v4_1_elo_conditional_threshold_metadata.json")
    if not metadata_path.exists():
        return
    metadata = metadata_path.read_text(encoding="utf-8")

    assert '"diagnostic_only": false' in metadata
    assert '"promote_to_production": true' in metadata
    assert '"production_decision_policy_version": "p2f_2026_06_29"' in metadata
    assert '"probabilities_changed": false' in metadata


def test_p2g_draw_floor_preserves_simplex() -> None:
    probs = np.asarray([[0.72, 0.08, 0.20], [0.30, 0.30, 0.40]], dtype=float)

    adjusted = apply_draw_floor(probs, draw_floor=0.20)

    assert np.allclose(adjusted.sum(axis=1), 1.0)
    assert adjusted[0, 1] > probs[0, 1]


def test_p2g_metadata_never_promotes_production() -> None:
    metadata_path = Path("models/v4/p2g_v4_1_dirichlet_draw_floor_metadata.json")
    if not metadata_path.exists():
        return
    metadata = metadata_path.read_text(encoding="utf-8")

    assert '"diagnostic_only": true' in metadata
    assert '"promote_to_production": false' in metadata


def _training_frame(years: list[int]) -> pd.DataFrame:
    rows = []
    labels = ["home_win", "draw", "away_win"]
    for idx, year in enumerate(years):
        row = {
            "match_date": f"{year}-01-01",
            "home_team": f"Home {year}",
            "away_team": f"Away {year}",
            "actual_result": labels[idx % len(labels)],
            "label": idx % len(labels),
            "year": year,
        }
        for feature_idx, feature in enumerate(FEATURE_NAMES):
            row[feature] = float(idx + feature_idx) / 10.0
        rows.append(row)
    return pd.DataFrame(rows)


def _prediction_rows(split: str, probs: list[float], actual_result: str, count: int) -> list[dict[str, object]]:
    return [
        {
            "split": split,
            "match_date": f"2020-01-{idx + 1:02d}",
            "home_team": f"Home {split} {actual_result} {idx}",
            "away_team": f"Away {split} {actual_result} {idx}",
            "actual_result": actual_result,
            "prob_home_win": probs[0],
            "prob_draw": probs[1],
            "prob_away_win": probs[2],
        }
        for idx in range(count)
    ]
