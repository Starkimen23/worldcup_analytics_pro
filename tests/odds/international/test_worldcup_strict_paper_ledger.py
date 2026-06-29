from __future__ import annotations

from argparse import Namespace
from pathlib import Path

import pandas as pd

from scripts.pipelines.run_worldcup_odds_ev_pipeline import build_commands
from scripts.reports.update_worldcup_strict_paper_ledger import (
    build_strict_paper_tracking_outputs,
)


def test_strict_ledger_uses_only_primary_strict_candidates() -> None:
    ledger, watchlist, summary = build_strict_paper_tracking_outputs(
        _stability(),
        _ev_candidates(),
        timestamp=pd.Timestamp("2026-06-28T12:00:00Z").to_pydatetime(),
    )

    assert list(ledger["candidate_id"]) == ["candidate_primary"]
    assert list(watchlist["candidate_id"]) == ["candidate_watch"]
    assert summary["primary_strict"] == 1
    assert summary["watchlist"] == 1
    assert set(ledger["diagnostic_only"]) == {True}


def test_rerun_preserves_initial_odds_and_updates_current_clv() -> None:
    first_ledger, _watchlist, _summary = build_strict_paper_tracking_outputs(
        _stability(),
        _ev_candidates(odds_primary=5.60, ev_primary=0.40),
        timestamp=pd.Timestamp("2026-06-28T12:00:00Z").to_pydatetime(),
    )
    second_ledger, _watchlist, _summary = build_strict_paper_tracking_outputs(
        _stability(),
        _ev_candidates(odds_primary=5.20, ev_primary=0.55),
        existing_ledger=first_ledger,
        timestamp=pd.Timestamp("2026-06-29T12:00:00Z").to_pydatetime(),
    )
    row = second_ledger.iloc[0]

    assert float(row["odds_taken_initial"]) == 5.60
    assert float(row["odds_current"]) == 5.20
    assert row["clv_status"] == "positive_clv"
    assert float(row["clv_so_far_decimal"]) > 0
    assert row["signal_movement"] == "improved"
    assert row["status"] == "still_active"


def test_candidate_missing_from_primary_is_kept_as_lost_signal() -> None:
    first_ledger, _watchlist, _summary = build_strict_paper_tracking_outputs(
        _stability(),
        _ev_candidates(),
        timestamp=pd.Timestamp("2026-06-28T12:00:00Z").to_pydatetime(),
    )
    second_ledger, _watchlist, summary = build_strict_paper_tracking_outputs(
        _stability(primary_status="excluded"),
        _ev_candidates(odds_primary=5.80),
        existing_ledger=first_ledger,
        timestamp=pd.Timestamp("2026-06-29T12:00:00Z").to_pydatetime(),
    )
    row = second_ledger.iloc[0]

    assert row["status"] == "lost_signal"
    assert row["lost_signal_at"] == "2026-06-29T12:00:00+00:00"
    assert float(row["odds_taken_initial"]) == 5.60
    assert summary["lost_signal"] == 1


def test_negative_and_unchanged_clv_are_classified() -> None:
    first_ledger, _watchlist, _summary = build_strict_paper_tracking_outputs(
        _stability(),
        _ev_candidates(odds_primary=5.60),
        timestamp=pd.Timestamp("2026-06-28T12:00:00Z").to_pydatetime(),
    )
    negative, _watchlist, _summary = build_strict_paper_tracking_outputs(
        _stability(),
        _ev_candidates(odds_primary=5.90),
        existing_ledger=first_ledger,
        timestamp=pd.Timestamp("2026-06-29T12:00:00Z").to_pydatetime(),
    )
    unchanged, _watchlist, _summary = build_strict_paper_tracking_outputs(
        _stability(),
        _ev_candidates(odds_primary=5.60),
        existing_ledger=first_ledger,
        timestamp=pd.Timestamp("2026-06-29T12:00:00Z").to_pydatetime(),
    )

    assert negative.iloc[0]["clv_status"] == "negative_clv"
    assert unchanged.iloc[0]["clv_status"] == "unchanged"


def test_settlement_is_diagnostic_only_when_result_exists() -> None:
    ledger, _watchlist, _summary = build_strict_paper_tracking_outputs(
        _stability(),
        _ev_candidates(result_win=True, y_true="away_win", has_result=True),
        timestamp=pd.Timestamp("2026-06-28T12:00:00Z").to_pydatetime(),
    )
    row = ledger.iloc[0]

    assert row["result_status"] == "settled_diagnostic"
    assert bool(row["diagnostic_result_win"])
    assert round(float(row["diagnostic_return_per_unit"]), 6) == 4.6
    assert float(row["real_stake"]) == 0.0
    assert pd.isna(row["real_profit"])


def test_pipeline_includes_strict_paper_ledger_command_and_no_endpoint_touched() -> None:
    commands = build_commands(_args(strict_paper_ledger="true"), python_executable="python")
    flat = "\n".join(" ".join(command) for command in commands)

    assert "update_worldcup_strict_paper_ledger.py" in flat
    assert "--strict-paper-ledger" not in flat
    assert "/predict/match" not in flat
    for script in (
        Path("scripts/reports/update_worldcup_strict_paper_ledger.py"),
        Path("scripts/pipelines/run_worldcup_odds_ev_pipeline.py"),
    ):
        assert "/predict/match" not in script.read_text(encoding="utf-8")


def _stability(primary_status: str = "primary_strict") -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "candidate_id": "candidate_primary",
                "research_fixture_id": "fixture_a",
                "source_fixture_id": "source_a",
                "match_date": "2026-07-01",
                "kickoff_utc": "2026-07-01T20:00:00+00:00",
                "fixture": "Alpha vs Beta",
                "home_team": "Alpha",
                "away_team": "Beta",
                "outcome": "away",
                "adjusted_model_prob_segment": 0.32,
                "EV_segment": 0.40,
                "edge_segment": 0.12,
                "stability_class": "non_draw_stable",
                "final_status": primary_status,
                "downgrade_reason": "test",
                "diagnostic_only": True,
            },
            {
                "candidate_id": "candidate_watch",
                "research_fixture_id": "fixture_b",
                "source_fixture_id": "source_b",
                "match_date": "2026-07-02",
                "kickoff_utc": "2026-07-02T20:00:00+00:00",
                "fixture": "Gamma vs Delta",
                "home_team": "Gamma",
                "away_team": "Delta",
                "outcome": "home",
                "adjusted_model_prob_segment": 0.48,
                "EV_segment": 0.08,
                "edge_segment": 0.04,
                "stability_class": "non_draw_stable",
                "final_status": "watchlist",
                "downgrade_reason": "original_conservative_watchlist",
                "diagnostic_only": True,
            },
        ]
    )


def _ev_candidates(
    *,
    odds_primary: float = 5.60,
    ev_primary: float = 0.40,
    result_win: bool | None = None,
    y_true: str = "",
    has_result: bool = False,
) -> pd.DataFrame:
    rows = [
        _ev_row(
            "candidate_primary",
            "fixture_a",
            "source_a",
            "Alpha",
            "Beta",
            "away",
            odds_primary,
            0.32,
            0.20,
            ev_primary,
            0.12,
            result_win,
            y_true,
            has_result,
        ),
        _ev_row(
            "candidate_watch",
            "fixture_b",
            "source_b",
            "Gamma",
            "Delta",
            "home",
            2.40,
            0.48,
            0.42,
            0.08,
            0.04,
            None,
            "",
            False,
        ),
    ]
    return pd.DataFrame(rows)


def _ev_row(
    candidate_id: str,
    research_id: str,
    source_id: str,
    home: str,
    away: str,
    outcome: str,
    odds: float,
    model_prob: float,
    market_prob: float,
    ev: float,
    edge: float,
    result_win: bool | None,
    y_true: str,
    has_result: bool,
) -> dict[str, object]:
    return {
        "method": "segment_draw_shrink",
        "candidate_id": candidate_id,
        "source_candidate_id": candidate_id,
        "research_fixture_id": research_id,
        "source_fixture_id": source_id,
        "match_date": "2026-07-01",
        "kickoff_utc": "2026-07-01T20:00:00+00:00",
        "home_team": home,
        "away_team": away,
        "outcome": outcome,
        "model_prob_adjusted": model_prob,
        "market_prob_novig": market_prob,
        "odds_taken": odds,
        "edge_prob_adjusted": edge,
        "EV_adjusted": ev,
        "candidate_flag_adjusted": True,
        "bet_flag": False,
        "has_result": has_result,
        "result_win": pd.NA if result_win is None else result_win,
        "y_true": y_true,
        "bookmaker": "market_best",
        "price_mode": "best",
        "source": "theoddsapi",
        "collected_at": "2026-06-28T12:00:00+00:00",
        "feature_quality_score": 0.95,
        "diagnostic_only": True,
    }


def _args(strict_paper_ledger: str = "false") -> Namespace:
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
        draw_recalibration_stress="true",
        draw_stress_method="segment_draw_shrink",
        strict_paper_ledger=strict_paper_ledger,
        update_clv_snapshot="false",
    )
