from __future__ import annotations

import pandas as pd

from scripts.reports.audit_worldcup_draw_calibration_exposure import (
    build_conservative_candidates,
    build_draw_calibration_outputs,
    build_multi_outcome_audit,
    prepare_historical_draw_frame,
)


def test_draw_audit_classifies_draw_edges_and_lowers_bad_calibration() -> None:
    outputs = build_draw_calibration_outputs(
        _fixture_candidates(),
        _feature_dump(),
        pd.DataFrame(),
        pd.DataFrame(),
        pd.DataFrame(),
        _historical_predictions(),
        candidate_audit=_candidate_audit(),
        bad_calibration_gap=0.05,
        min_segment_n=10,
    )
    draw_audit = outputs["draw_audit"]

    draw = draw_audit[draw_audit["candidate_id"] == "draw_1"].iloc[0]
    assert draw["draw_edge_class"] == "aggressive"
    assert bool(draw["draw_calibration_bad"])
    assert draw["confidence_adjustment"] == "lower_confidence"


def test_historical_draw_calibration_has_required_metrics() -> None:
    historical = prepare_historical_draw_frame(_historical_predictions(), pd.DataFrame())

    assert {"draw_brier_component", "draw_actual", "elo_bucket", "draw_prob_bin"}.issubset(historical.columns)
    assert set(historical["elo_bucket"]).issubset({"0-50", "50-100", "100-200", "200+"})


def test_multi_outcome_audit_computes_exposure_type_and_sums() -> None:
    multi = build_multi_outcome_audit(_fixture_candidates(), _feature_dump())

    assert len(multi) == 1
    row = multi.iloc[0]
    assert row["exposure_type"] == "draw_plus_underdog"
    assert round(float(row["sum_model_prob_candidates"]), 6) == 0.55
    assert round(float(row["sum_market_median_prob_candidates"]), 6) == 0.40


def test_conservative_candidates_have_max_one_primary_per_fixture() -> None:
    outputs = build_draw_calibration_outputs(
        _fixture_candidates(),
        _feature_dump(),
        pd.DataFrame(),
        pd.DataFrame(),
        pd.DataFrame(),
        _historical_predictions(),
        candidate_audit=_candidate_audit(),
        bad_calibration_gap=0.05,
        min_segment_n=10,
    )
    conservative = outputs["conservative"]

    primary = conservative[conservative["conservative_status"] == "primary"]
    assert primary.groupby("research_fixture_id").size().max() == 1
    assert set(conservative["conservative_status"]).issubset({"primary", "watchlist", "excluded"})


def test_extreme_draw_bad_calibration_is_excluded_from_primary() -> None:
    fixture_candidates = _fixture_candidates().copy()
    fixture_candidates.loc[0, "market_median_prob_draw"] = 0.10
    feature_dump = _feature_dump().copy()
    feature_dump.loc[feature_dump["candidate_id"] == "draw_1", "model_prob"] = 0.36
    feature_dump.loc[feature_dump["candidate_id"] == "draw_1", "p_draw_model"] = 0.36
    audit = _candidate_audit()

    outputs = build_draw_calibration_outputs(
        fixture_candidates,
        feature_dump,
        pd.DataFrame(),
        pd.DataFrame(),
        pd.DataFrame(),
        _historical_predictions(),
        candidate_audit=audit,
        bad_calibration_gap=0.05,
        min_segment_n=10,
    )
    conservative = outputs["conservative"]
    draw = conservative[conservative["candidate_id"] == "draw_1"].iloc[0]

    assert draw["draw_edge_class"] == "extreme"
    assert draw["conservative_status"] != "primary"
    assert "extreme_draw_edge_bad_historical_calibration" in draw["selection_reason"]


def _fixture_candidates() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "research_fixture_id": "fixture_a",
                "source_fixture_id": "source_a",
                "match_date": "2026-07-01",
                "kickoff_utc": "2026-07-01T20:00:00+00:00",
                "fixture": "Alpha vs Beta",
                "home_team": "Alpha",
                "away_team": "Beta",
                "candidate_outcomes": "draw,away",
                "candidate_count": 2,
                "market_favorite": "home",
                "candidate_classification": "multi_outcome_exposure",
                "p_home_model": 0.45,
                "p_draw_model": 0.35,
                "p_away_model": 0.20,
                "market_median_prob_home": 0.60,
                "market_median_prob_draw": 0.25,
                "market_median_prob_away": 0.15,
                "EV_home_best": -0.10,
                "EV_draw_best": 0.40,
                "EV_away_best": 0.30,
                "feature_quality_score": 0.95,
                "missing_feature_flags": "",
                "is_neutral": 1.0,
                "diagnostic_only": True,
            }
        ]
    )


def _feature_dump() -> pd.DataFrame:
    common = {
        "research_fixture_id": "fixture_a",
        "source_fixture_id": "source_a",
        "match_date": "2026-07-01",
        "kickoff_utc": "2026-07-01T20:00:00+00:00",
        "fixture": "Alpha vs Beta",
        "home_team": "Alpha",
        "away_team": "Beta",
        "elo_diff": 0.10,
        "form_points_diff": 0.0,
        "form_goal_diff": 0.0,
        "opponent_elo_diff": 0.0,
        "rest_diff": 0.0,
        "is_neutral": 1.0,
        "is_friendly": 0.0,
        "is_qualifier": 0.0,
        "is_major_tournament": 1.0,
        "feature_quality_score": 0.95,
        "missing_feature_flags": "",
        "diagnostic_only": True,
    }
    return pd.DataFrame(
        [
            {
                **common,
                "candidate_id": "draw_1",
                "outcome": "draw",
                "model_prob": 0.35,
                "odds_taken": 4.0,
                "ev": 0.40,
                "edge_prob": 0.10,
            },
            {
                **common,
                "candidate_id": "away_1",
                "outcome": "away",
                "model_prob": 0.20,
                "odds_taken": 6.0,
                "ev": 0.20,
                "edge_prob": 0.05,
            },
        ]
    )


def _candidate_audit() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {"candidate_id": "draw_1", "candidate_grade": "A", "EV_best": 0.40},
            {"candidate_id": "away_1", "candidate_grade": "A", "EV_best": 0.30},
        ]
    )


def _historical_predictions() -> pd.DataFrame:
    rows = []
    for idx in range(40):
        rows.append(
            {
                "match_id": idx + 1,
                "match_date": "2020-01-01",
                "split": "test",
                "p_home_model": 0.45,
                "p_draw_model": 0.36,
                "p_away_model": 0.19,
                "y_true": "draw" if idx < 8 else "home_win",
                "elo_diff": 40 if idx < 20 else 120,
                "match_importance": "major_tournament" if idx < 20 else "friendly",
                "neutral": True if idx < 20 else False,
            }
        )
    return pd.DataFrame(rows)
