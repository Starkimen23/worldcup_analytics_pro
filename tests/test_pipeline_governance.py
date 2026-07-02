from __future__ import annotations

import pandas as pd

from scripts.generate_daily_pipeline_report import build_governance, build_promotion, compare_feature_store
from scripts.prepare_daily_update_commit import is_forbidden_commit_path


def test_commit_guard_rejects_backups_and_caches() -> None:
    assert is_forbidden_commit_path("data/processed/v4/snapshots/20260702/team_dynamic_elo_asof.csv")
    assert is_forbidden_commit_path(".pytest_cache/v/cache/nodeids")
    assert is_forbidden_commit_path("data/processed/v4/diagnostics/daily_update_20260702.log")
    assert not is_forbidden_commit_path("data/processed/v4/team_dynamic_elo_asof.csv")


def test_governance_detects_backfill_from_snapshot() -> None:
    previous_matches = pd.DataFrame(
        [
            {"match_date": "2020-01-01", "match_key": "2020-01-01|a|b|1|0"},
            {"match_date": "2020-01-03", "match_key": "2020-01-03|c|d|0|0"},
        ]
    )
    current_matches = pd.concat(
        [
            previous_matches,
            pd.DataFrame(
                [
                    {"match_date": "2020-01-02", "match_key": "2020-01-02|e|f|2|1"},
                    {"match_date": "2020-01-04", "match_key": "2020-01-04|g|h|1|1"},
                ]
            ),
        ],
        ignore_index=True,
    )
    previous_elo = pd.DataFrame([{"match_date": "2020-01-03"}])

    governance = build_governance(
        matches=current_matches,
        previous_matches=previous_matches,
        feature_store=pd.DataFrame([{"x": 1}, {"x": 9}, {"x": 3}]),
        previous_features=pd.DataFrame([{"x": 1}, {"x": 2}]),
        previous_elo=previous_elo,
        result_audit=pd.DataFrame(),
        dynamic_elo={"reason": "incremental_backfill_detected"},
        feature_summary={},
        snapshot_dir=None,
    )

    assert governance["new_match_count"] == 2
    assert governance["backfill_match_count"] == 1
    assert governance["backfill_min_date"] == "2020-01-02"
    assert governance["feature_store_changed_rows"] == 2
    assert governance["expected_rebuild_change"] is True


def test_feature_store_comparison_separates_predictive_metadata_and_precision() -> None:
    previous = pd.DataFrame(
        [
            {
                "match_id": 1,
                "match_date": "2020-01-01",
                "home_team": "A",
                "away_team": "B",
                "home_score": 1,
                "away_score": 0,
                "result": "home_win",
                "elo_diff_pre": 10.0,
                "average_opponent_elo_last_10_home": 1500.0,
                "source": "v4_feature_store",
            },
            {
                "match_id": 2,
                "match_date": "2020-01-02",
                "home_team": "C",
                "away_team": "D",
                "home_score": 0,
                "away_score": 0,
                "result": "draw",
                "elo_diff_pre": 20.0,
                "average_opponent_elo_last_10_home": 1501.0,
                "source": "v4_feature_store",
            },
        ]
    )
    current = pd.DataFrame(
        [
            {**previous.iloc[0].to_dict(), "elo_diff_pre": 10.2},
            {
                "match_id": 2,
                "match_date": "2020-01-01",
                "home_team": "X",
                "away_team": "Y",
                "home_score": 2,
                "away_score": 1,
                "result": "home_win",
                "elo_diff_pre": 5.0,
                "average_opponent_elo_last_10_home": 1499.0,
                "source": "v4_feature_store",
            },
            {**previous.iloc[1].to_dict(), "match_id": 3, "elo_diff_pre": 20.0005},
        ]
    )

    summary = compare_feature_store(
        current,
        previous,
        previous_feature_date="2020-01-02",
        numeric_tolerance=0.001,
    )

    assert summary["comparison_mode"] == "identity_aligned"
    assert summary["added_rows"] == 1
    assert summary["feature_store_added_backfill_rows"] == 1
    assert summary["feature_store_changed_rows"] == 1
    assert summary["predictive_feature_changed_rows"] == 1
    assert summary["predictive_feature_precision_changed_rows"] == 1
    assert summary["metadata_changed_rows"] == 1
    assert summary["predictive_feature_changed_columns"] == {"elo_diff_pre": 1}
    assert summary["predictive_feature_precision_columns"] == {"elo_diff_pre": 1}
    assert summary["metadata_changed_columns"] == {"match_id": 1}


def test_promotion_never_changes_production_automatically() -> None:
    promotion = build_promotion(
        governance={"review_required": False},
        model_calibration={"calibration_ran": True},
        v41_acceptance={"passed": True},
    )

    assert promotion["production_model_changed"] is False
    assert promotion["auto_promotion_enabled"] is False
    assert promotion["active_model_change_requires_explicit_flag"] is True
    assert promotion["promotion_recommendation"] == "promotable"


def test_promotion_requires_review_when_governance_flags_review() -> None:
    promotion = build_promotion(
        governance={"review_required": True},
        model_calibration={"calibration_ran": True},
        v41_acceptance={"passed": True},
    )

    assert promotion["production_model_changed"] is False
    assert promotion["promotion_recommendation"] == "review_candidate"


def test_promotion_requires_review_when_governance_has_warnings() -> None:
    promotion = build_promotion(
        governance={"review_required": False, "warnings": ["feature store changed rows exceeds threshold"]},
        model_calibration={"calibration_ran": True},
        v41_acceptance={"passed": True},
    )

    assert promotion["production_model_changed"] is False
    assert promotion["promotion_recommendation"] == "review_candidate"
