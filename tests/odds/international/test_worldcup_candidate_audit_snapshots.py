from __future__ import annotations

from argparse import Namespace
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from scripts.backtests.update_worldcup_clv_snapshots import update_clv_snapshots
from scripts.pipelines.run_worldcup_odds_ev_pipeline import build_commands
from scripts.reports.build_worldcup_fixture_candidate_report import build_fixture_candidate_outputs
from scripts.reports.audit_worldcup_ev_candidates import build_candidate_audit


def test_candidate_audit_grades_robust_candidate_as_a_or_b() -> None:
    audit, flags, _summary = build_candidate_audit(
        _candidate(),
        _features(),
        _predictions(),
        _odds([2.10, 2.00, 2.00]),
    )

    assert audit.iloc[0]["robustness_class"] == "robust_candidate"
    assert audit.iloc[0]["candidate_grade"] in {"A", "B"}
    assert flags.empty


def test_best_only_candidate_is_c_or_d() -> None:
    audit, _flags, _summary = build_candidate_audit(
        _candidate(),
        _features(),
        _predictions(p_home=0.52, p_draw=0.28, p_away=0.20),
        _odds([2.05, 1.90, 1.90]),
    )

    assert audit.iloc[0]["robustness_class"] == "best_only_candidate"
    assert audit.iloc[0]["candidate_grade"] in {"C", "D"}


def test_team_order_issue_is_rejected() -> None:
    predictions = _predictions().assign(home_team="Beta", away_team="Alpha")

    audit, flags, _summary = build_candidate_audit(
        _candidate(),
        _features(),
        predictions,
        _odds([2.10, 2.00, 2.00]),
    )

    assert audit.iloc[0]["candidate_grade"] == "REJECT"
    assert "possible_team_order_issue" in set(flags["flag"])


def test_probabilities_not_sum_to_one_is_rejected() -> None:
    predictions = _predictions(p_home=0.70, p_draw=0.30, p_away=0.20)

    audit, flags, _summary = build_candidate_audit(
        _candidate(),
        _features(),
        predictions,
        _odds([2.10, 2.00, 2.00]),
    )

    assert audit.iloc[0]["candidate_grade"] == "REJECT"
    assert "probabilities_not_sum_to_one" in set(flags["flag"])


def test_low_feature_quality_is_warning() -> None:
    audit, flags, _summary = build_candidate_audit(
        _candidate(),
        _features(feature_quality_score=0.50),
        _predictions(),
        _odds([2.10, 2.00, 2.00]),
    )

    assert audit.iloc[0]["candidate_grade"] != "REJECT"
    assert "low_feature_quality" in set(flags["flag"])


def test_high_best_vs_median_gap_creates_flag() -> None:
    audit, flags, _summary = build_candidate_audit(
        _candidate(),
        _features(),
        _predictions(),
        _odds([2.40, 2.00, 2.00]),
    )

    assert float(audit.iloc[0]["best_vs_median_gap"]) > 0.10
    assert "best_price_outlier" in set(flags["flag"])


def test_ev_best_median_average_are_calculated() -> None:
    audit, _flags, _summary = build_candidate_audit(
        _candidate(),
        _features(),
        _predictions(p_home=0.60, p_draw=0.25, p_away=0.15),
        _odds([2.10, 2.00, 1.90]),
    )
    row = audit.iloc[0]

    assert round(float(row["EV_best"]), 6) == round(0.60 * 2.10 - 1.0, 6)
    assert round(float(row["EV_median"]), 6) == round(0.60 * 2.00 - 1.0, 6)
    assert round(float(row["EV_average"]), 6) == round(0.60 * 2.00 - 1.0, 6)


def test_snapshot_first_run_creates_first_snapshot(tmp_path: Path) -> None:
    tracking, manifest = update_clv_snapshots(
        _odds([2.10, 2.00, 2.00]),
        _candidate(),
        output_dir=tmp_path / "snapshots",
        report_output=tmp_path / "clv.md",
        timestamp=datetime(2026, 6, 28, 12, 0, tzinfo=timezone.utc),
    )

    assert set(tracking["clv_status"]) == {"first_snapshot"}
    assert manifest["status_counts"] == {"first_snapshot": 1}
    assert (tmp_path / "snapshots" / "latest_clv_tracking.csv").exists()


def test_snapshot_second_run_positive_when_odds_drop(tmp_path: Path) -> None:
    output_dir = tmp_path / "snapshots"
    update_clv_snapshots(
        _odds([2.10, 2.00, 2.00]),
        _candidate(),
        output_dir=output_dir,
        report_output=tmp_path / "clv.md",
        timestamp=datetime(2026, 6, 28, 12, 0, tzinfo=timezone.utc),
    )
    tracking, _manifest = update_clv_snapshots(
        _odds([1.90, 1.90, 1.90]),
        _candidate(),
        output_dir=output_dir,
        report_output=tmp_path / "clv.md",
        timestamp=datetime(2026, 6, 29, 12, 0, tzinfo=timezone.utc),
    )

    assert tracking.iloc[0]["clv_status"] == "moved_positive"
    assert float(tracking.iloc[0]["clv_so_far_decimal"]) > 0


def test_snapshot_second_run_negative_when_odds_rise(tmp_path: Path) -> None:
    output_dir = tmp_path / "snapshots"
    update_clv_snapshots(
        _odds([2.10, 2.00, 2.00]),
        _candidate(),
        output_dir=output_dir,
        report_output=tmp_path / "clv.md",
        timestamp=datetime(2026, 6, 28, 12, 0, tzinfo=timezone.utc),
    )
    tracking, _manifest = update_clv_snapshots(
        _odds([2.30, 2.30, 2.30]),
        _candidate(),
        output_dir=output_dir,
        report_output=tmp_path / "clv.md",
        timestamp=datetime(2026, 6, 29, 12, 0, tzinfo=timezone.utc),
    )

    assert tracking.iloc[0]["clv_status"] == "moved_negative"
    assert float(tracking.iloc[0]["clv_so_far_decimal"]) < 0


def test_orchestrator_includes_audit_and_snapshot_when_flags_true() -> None:
    commands = build_commands(_args(), python_executable="python")
    flat = "\n".join(" ".join(command) for command in commands)

    assert "audit_worldcup_ev_candidates.py" in flat
    assert "update_worldcup_clv_snapshots.py" in flat
    assert "/predict/match" not in flat


def test_fixture_level_report_groups_multiple_candidate_outcomes() -> None:
    candidates = pd.concat(
        [
            _candidate(),
            _candidate().assign(
                candidate_id="candidate_2",
                outcome="draw",
                model_prob=0.25,
                odds_taken=3.20,
                ev=-0.20,
            ),
        ],
        ignore_index=True,
    )

    fixture_rows, feature_dump = build_fixture_candidate_outputs(
        candidates,
        _features(),
        _predictions(),
        _odds([2.10, 2.00, 2.00]),
    )

    assert len(fixture_rows) == 1
    assert fixture_rows.iloc[0]["candidate_outcomes"] == "home,draw"
    assert fixture_rows.iloc[0]["candidate_classification"] == "multi_outcome_exposure"
    assert len(feature_dump) == 2


def test_candidate_feature_dump_contains_v4_features_and_team_order() -> None:
    _fixture_rows, feature_dump = build_fixture_candidate_outputs(
        _candidate(),
        _features(),
        _predictions(),
        _odds([2.10, 2.00, 2.00]),
    )
    row = feature_dump.iloc[0]

    for column in (
        "elo_diff",
        "form_points_diff",
        "form_goal_diff",
        "opponent_elo_diff",
        "rest_diff",
        "is_neutral",
        "is_friendly",
        "is_qualifier",
        "is_major_tournament",
    ):
        assert column in feature_dump.columns
    assert row["team_order"] == "home=Alpha|away=Beta"
    assert row["source_fixture_id"] == "fixture_1"
    assert row["research_fixture_id"] == "research_1"
    assert row["bookmaker"] == "market_best"
    assert row["price_mode"] == "best"


def test_p2g_scripts_do_not_call_production_predict_endpoint() -> None:
    scripts = [
        Path("scripts/reports/audit_worldcup_ev_candidates.py"),
        Path("scripts/reports/build_worldcup_fixture_candidate_report.py"),
        Path("scripts/backtests/update_worldcup_clv_snapshots.py"),
        Path("scripts/pipelines/run_worldcup_odds_ev_pipeline.py"),
    ]

    for script in scripts:
        assert "/predict/match" not in script.read_text(encoding="utf-8")


def _candidate() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "candidate_id": "candidate_1",
                "research_fixture_id": "research_1",
                "source_fixture_id": "fixture_1",
                "internal_match_id": pd.NA,
                "match_date": "2026-07-01",
                "kickoff_utc": "2026-07-01T20:00:00+00:00",
                "home_team": "Alpha",
                "away_team": "Beta",
                "outcome": "home",
                "model_prob": 0.60,
                "market_prob_novig": 0.49,
                "odds_taken": 2.10,
                "bookmaker": "market_best",
                "price_mode": "best",
                "ev": 0.26,
                "edge_prob": 0.11,
                "collected_at": "2026-06-28T12:00:00+00:00",
                "source": "theoddsapi",
                "feature_quality_score": 0.95,
                "clv_status": "not_started",
                "result_status": "pending",
                "diagnostic_only": True,
            }
        ]
    )


def _features(feature_quality_score: float = 0.95) -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "research_fixture_id": "research_1",
                "source_fixture_id": "fixture_1",
                "kickoff_utc": "2026-07-01T20:00:00+00:00",
                "match_date": "2026-07-01",
                "home_team": "Alpha",
                "away_team": "Beta",
                "home_team_norm": "alpha",
                "away_team_norm": "beta",
                "elo_diff": 0.10,
                "form_points_diff": 0.05,
                "form_goal_diff": 0.03,
                "opponent_elo_diff": 0.02,
                "rest_diff": 0.01,
                "is_neutral": 1.0,
                "is_friendly": 0.0,
                "is_qualifier": 0.0,
                "is_major_tournament": 1.0,
                "feature_quality_score": feature_quality_score,
                "missing_feature_flags": "",
                "not_predictable": False,
                "diagnostic_only": True,
            }
        ]
    )


def _predictions(p_home: float = 0.60, p_draw: float = 0.25, p_away: float = 0.15) -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "research_fixture_id": "research_1",
                "source_fixture_id": "fixture_1",
                "match_date": "2026-07-01",
                "kickoff_utc": "2026-07-01T20:00:00+00:00",
                "home_team": "Alpha",
                "away_team": "Beta",
                "split": "future/current",
                "p_home_model": p_home,
                "p_draw_model": p_draw,
                "p_away_model": p_away,
                "y_true": pd.NA,
                "diagnostic_only": True,
                "feature_quality_score": 0.95,
            }
        ]
    )


def _odds(home_prices: list[float]) -> pd.DataFrame:
    rows = []
    for idx, price in enumerate(home_prices):
        rows.append(
            {
                "source": "theoddsapi",
                "source_fixture_id": "fixture_1",
                "research_fixture_id": "research_1",
                "internal_match_id": pd.NA,
                "match_date": "2026-07-01",
                "kickoff_utc": "2026-07-01T20:00:00+00:00",
                "competition": "FIFA World Cup",
                "competition_type": "fifa_world_cup",
                "home_team_raw": "Alpha",
                "away_team_raw": "Beta",
                "home_team_norm": "alpha",
                "away_team_norm": "beta",
                "neutral": True,
                "bookmaker": f"book_{idx}",
                "market": "1x2",
                "odds_type": "current_snapshot",
                "odds_home": price,
                "odds_draw": 3.20,
                "odds_away": 4.00,
                "collected_at": "2026-06-28T12:00:00+00:00",
                "is_closing": False,
                "possible_club": False,
                "needs_review": False,
                "swapped_teams": False,
            }
        )
    return pd.DataFrame(rows)


def _args() -> Namespace:
    return Namespace(
        fetch_odds="false",
        source="theoddsapi",
        sport_key="soccer_fifa_world_cup",
        regions="us,uk,eu,au",
        markets="h2h",
        api_key_env="THE_ODDS_API_KEY",
        price_mode="best",
        novig_method="shin",
        ev_threshold=0.03,
        edge_threshold=0.02,
        min_odds=1.40,
        max_odds=8.00,
        min_bookmakers=3,
        min_feature_quality=0.70,
        dry_run="true",
        build_market_edge_report="false",
        audit_candidates="true",
        update_clv_snapshot="true",
    )
