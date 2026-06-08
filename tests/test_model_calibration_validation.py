from __future__ import annotations

import pandas as pd

from scripts import audit_model_calibration_temporal as audit


def _sample_predictions() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "match_id": list(range(6)),
            "tournament_id": ["WC-1998", "WC-1998", "WC-2002", "WC-2002", "WC-2006", "WC-2006"],
            "year": [1998, 1998, 2002, 2002, 2006, 2006],
            "home_team_name": ["A", "B", "A", "C", "D", "E"],
            "away_team_name": ["B", "C", "D", "E", "A", "B"],
            "home_team_score": [1, 0, 2, 1, 0, 3],
            "away_team_score": [0, 0, 1, 2, 1, 1],
            "actual_result": ["home_win", "draw", "home_win", "away_win", "away_win", "home_win"],
            "predicted_result": ["home_win", "home_win", "home_win", "away_win", "away_win", "home_win"],
            "prob_home_win": [0.50, 0.40, 0.55, 0.25, 0.20, 0.60],
            "prob_draw": [0.25, 0.35, 0.20, 0.25, 0.25, 0.20],
            "prob_away_win": [0.25, 0.25, 0.25, 0.50, 0.55, 0.20],
            "was_evaluated": [True] * 6,
            "is_correct": [True, False, True, True, True, True],
            "both_teams_have_xg_and_market": [True, False, True, False, False, True],
            "pure_fallback_v3": [False, True, False, True, True, False],
            "both_teams_have_xg": [True, False, True, False, False, True],
            "one_team_has_xg": [False, False, False, False, False, False],
            "no_team_has_xg": [False, True, False, True, True, False],
            "both_teams_have_market": [True, False, True, False, False, True],
            "one_team_has_market": [False, False, False, False, False, False],
            "no_team_has_market": [False, True, False, True, True, False],
            "partial_enrichment": [False, False, False, False, False, False],
            "both_2026_qualified_or_active": [False] * 6,
            "max_predicted_probability": [0.50, 0.40, 0.55, 0.50, 0.55, 0.60],
            "favorite_side": ["home_win", "home_win", "home_win", "away_win", "away_win", "home_win"],
            "favorite_won": [True, False, True, True, True, True],
            "is_upset": [False, False, False, False, False, False],
            "entropy": [1.0] * 6,
        }
    )


def test_expanding_window_splits_are_temporal() -> None:
    splits = audit.build_expanding_window_splits()

    assert len(splits) == 6
    for split in splits:
        assert split.train_end_year is not None
        assert split.train_end_year < split.test_year


def test_strict_loto_uses_prior_years_only() -> None:
    predictions = _sample_predictions()
    splits = audit.build_strict_loto_splits(predictions)

    split_2002 = [split for split in splits if split.test_year == 2002][0]
    train = audit.train_slice(predictions, split_2002)
    test = audit.test_slice(predictions, split_2002)
    audit.assert_no_split_leakage(split_2002, train, test)

    assert train["year"].max() < test["year"].min()


def test_reliability_bucket_calculations_include_all_outcomes() -> None:
    rows = audit.build_reliability_buckets(_sample_predictions(), "global")

    assert set(rows["outcome_type"]) == {"home_win", "draw", "away_win", "max_predicted_probability"}
    assert rows.groupby("outcome_type").size().min() == 10
    assert rows["segment"].eq("global").all()


def test_temperature_calibrator_does_not_depend_on_test_rows() -> None:
    train = pd.concat([_sample_predictions()] * 30, ignore_index=True)
    test_a = _sample_predictions().copy()
    test_b = _sample_predictions().copy()
    test_b["actual_result"] = "draw"

    calibrator_a = audit.fit_temperature_calibrator(train)
    calibrator_b = audit.fit_temperature_calibrator(train)

    assert calibrator_a["params"] == calibrator_b["params"]
    assert audit.apply_calibrator(test_a, calibrator_a)[audit.PROB_COLUMNS].sum(axis=1).round(8).eq(1.0).all()
    assert audit.apply_calibrator(test_b, calibrator_b)[audit.PROB_COLUMNS].sum(axis=1).round(8).eq(1.0).all()


def test_calibrator_selection_rejects_accuracy_only_improvement() -> None:
    rows = []
    for split in ["a", "b", "c"]:
        rows.append(
            {
                "split_scheme": "recent_era_windows",
                "split_id": split,
                "candidate": "v31_current",
                "status": "trained",
                "log_loss": 1.0,
                "brier_score": 0.60,
                "calibration_error": 0.04,
            }
        )
        rows.append(
            {
                "split_scheme": "recent_era_windows",
                "split_id": split,
                "candidate": "accuracy_only_candidate",
                "status": "trained",
                "log_loss": 1.05,
                "brier_score": 0.62,
                "calibration_error": 0.04,
            }
        )

    selected, _, config = audit.select_calibration_candidate(pd.DataFrame(rows))

    assert selected == "v31_current"
    assert config["production_change_recommended"] is False


def test_segment_metrics_keep_fallback_and_enriched_separate() -> None:
    predictions = _sample_predictions()
    coverage = audit.build_coverage_tier_metrics(predictions)

    fallback = audit.metric_lookup(coverage, "coverage_tier", "pure_fallback_v3")
    enriched = audit.metric_lookup(coverage, "coverage_tier", "both_teams_have_xg_and_market")

    assert fallback["n_matches"] == 3
    assert enriched["n_matches"] == 3
