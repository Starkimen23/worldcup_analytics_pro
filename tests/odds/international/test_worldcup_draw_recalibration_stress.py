from __future__ import annotations

from argparse import Namespace
from pathlib import Path

import pandas as pd

from scripts.pipelines.run_worldcup_odds_ev_pipeline import build_commands
from scripts.reports.stress_test_worldcup_draw_recalibration import (
    build_draw_recalibration_outputs,
    build_recalibrated_probabilities,
    prepare_future_probability_frame,
)


def test_global_draw_shrink_reduces_draw_and_preserves_probability_sum() -> None:
    probabilities = _outputs()["probabilities"]
    row = _probability_row(probabilities, "draw_fixture", "global_draw_shrink")

    assert float(row["p_draw_adjusted"]) < float(row["p_draw_raw"])
    assert round(float(row["p_draw_adjusted"]), 6) == 0.28
    assert abs(float(row["probability_sum"]) - 1.0) <= 1e-8


def test_segment_draw_shrink_uses_segment_gap_when_available() -> None:
    probabilities = _outputs()["probabilities"]
    row = _probability_row(probabilities, "draw_fixture", "segment_draw_shrink")

    assert round(float(row["draw_gap_applied"]), 6) == 0.12
    assert row["draw_gap_source"] == "draw_probability_bin:0.35-0.40"
    assert round(float(row["p_draw_adjusted"]), 6) == 0.24


def test_segment_draw_shrink_falls_back_to_global_when_segment_missing() -> None:
    future = prepare_future_probability_frame(_predictions(), _features())
    probabilities = build_recalibrated_probabilities(
        future,
        _overall_only_calibration(),
        global_draw_gap_value=0.08,
        global_gap_source="calibration_segments:overall/all",
        min_draw_floor=0.05,
        cap_tolerance=0.04,
        min_segment_n=100,
        platt={"available": False, "status": "skipped_test"},
    )
    row = _probability_row(probabilities, "draw_fixture", "segment_draw_shrink")

    assert round(float(row["draw_gap_applied"]), 6) == 0.08
    assert row["draw_gap_source"] == "calibration_segments:overall/all"


def test_conservative_draw_cap_limits_draw_probability() -> None:
    probabilities = _outputs()["probabilities"]
    row = _probability_row(probabilities, "draw_fixture", "conservative_draw_cap")

    assert round(float(row["draw_cap_applied"]), 6) == 0.28
    assert round(float(row["p_draw_adjusted"]), 6) == 0.28


def test_ev_recalculation_changes_draw_ev() -> None:
    ev_rows = _outputs()["ev_candidates"]
    raw = _ev_row(ev_rows, "draw_1", "raw")
    segment = _ev_row(ev_rows, "draw_1", "segment_draw_shrink")

    assert float(raw["EV_adjusted"]) > float(segment["EV_adjusted"])
    assert bool(raw["candidate_flag_adjusted"])
    assert not bool(segment["candidate_flag_adjusted"])


def test_draw_sensitive_candidate_disappears_after_adjustment() -> None:
    stability = _outputs()["stability"]
    row = stability[stability["candidate_id"].eq("draw_1")].iloc[0]

    assert row["stability_class"] == "draw_sensitive_candidate"
    assert row["final_status"] == "excluded"


def test_non_draw_candidate_can_survive_draw_recalibration() -> None:
    stability = _outputs()["stability"]
    row = stability[stability["candidate_id"].eq("home_1")].iloc[0]

    assert row["stability_class"] == "non_draw_stable"
    assert bool(row["segment_candidate_flag"])
    assert row["final_status"] == "primary_strict"


def test_candidate_stability_matrix_is_generated() -> None:
    stability = _outputs()["stability"]

    assert len(stability) == len(_conservative_candidates())
    assert {
        "candidate_id",
        "raw_EV",
        "EV_global",
        "EV_segment",
        "EV_cap",
        "stability_class",
        "final_status",
    }.issubset(stability.columns)


def test_max_one_primary_strict_per_fixture() -> None:
    stability = _outputs()["stability"]
    primary = stability[stability["final_status"].eq("primary_strict")]

    assert primary.groupby("research_fixture_id").size().max() == 1
    conflict = stability[stability["research_fixture_id"].eq("conflict_fixture")]
    assert int(conflict["final_status"].eq("primary_strict").sum()) == 1


def test_probabilities_never_negative() -> None:
    probabilities = _outputs()["probabilities"]
    prob_cols = ["p_home_adjusted", "p_draw_adjusted", "p_away_adjusted"]

    assert (probabilities[prob_cols].astype(float) >= 0.0).all().all()


def test_draw_recalibration_pipeline_command_is_offline_and_no_endpoint_touched() -> None:
    commands = build_commands(_args(draw_recalibration_stress="true"), python_executable="python")
    flat = "\n".join(" ".join(command) for command in commands)

    assert "stress_test_worldcup_draw_recalibration.py" in flat
    assert "--draw-stress-method segment_draw_shrink" in flat
    for script in (
        Path("scripts/reports/stress_test_worldcup_draw_recalibration.py"),
        Path("scripts/pipelines/run_worldcup_odds_ev_pipeline.py"),
    ):
        assert "/predict/match" not in script.read_text(encoding="utf-8")


def _outputs() -> dict[str, pd.DataFrame | dict[str, object]]:
    return build_draw_recalibration_outputs(
        _predictions(),
        _features(),
        _odds(),
        _conservative_candidates(),
        _calibration(),
        historical_predictions=pd.DataFrame(),
        min_platt_rows=999_999,
    )


def _probability_row(probabilities: pd.DataFrame, fixture_id: str, method: str) -> pd.Series:
    return probabilities[
        probabilities["research_fixture_id"].eq(fixture_id) & probabilities["method"].eq(method)
    ].iloc[0]


def _ev_row(ev_rows: pd.DataFrame, candidate_id: str, method: str) -> pd.Series:
    return ev_rows[ev_rows["candidate_id"].eq(candidate_id) & ev_rows["method"].eq(method)].iloc[0]


def _predictions() -> pd.DataFrame:
    rows = [
        ("draw_fixture", "draw_source", "Alpha", "Beta", 0.40, 0.36, 0.24),
        ("home_fixture", "home_source", "Gamma", "Delta", 0.58, 0.25, 0.17),
        ("conflict_fixture", "conflict_source", "Epsilon", "Zeta", 0.42, 0.18, 0.40),
    ]
    return pd.DataFrame(
        [
            {
                "research_fixture_id": research_id,
                "source_fixture_id": source_id,
                "match_date": "2026-07-01",
                "kickoff_utc": "2026-07-01T20:00:00+00:00",
                "home_team": home,
                "away_team": away,
                "split": "future/current",
                "p_home_model": p_home,
                "p_draw_model": p_draw,
                "p_away_model": p_away,
                "y_true": pd.NA,
                "model_name": "WeightedSoftmaxEloFormModel",
                "model_version": "v4_1_weighted_softmax_elo_form",
                "diagnostic_only": True,
                "feature_quality_score": 1.0,
            }
            for research_id, source_id, home, away, p_home, p_draw, p_away in rows
        ]
    )


def _features() -> pd.DataFrame:
    rows = [
        ("draw_fixture", "draw_source", "Alpha", "Beta", 0.10),
        ("home_fixture", "home_source", "Gamma", "Delta", 0.12),
        ("conflict_fixture", "conflict_source", "Epsilon", "Zeta", 0.18),
    ]
    return pd.DataFrame(
        [
            {
                "research_fixture_id": research_id,
                "source_fixture_id": source_id,
                "match_date": "2026-07-01",
                "kickoff_utc": "2026-07-01T20:00:00+00:00",
                "home_team": home,
                "away_team": away,
                "elo_diff": elo_diff,
                "is_neutral": 1.0,
                "is_major_tournament": 1.0,
                "feature_quality_score": 1.0,
                "missing_feature_flags": "",
                "diagnostic_only": True,
            }
            for research_id, source_id, home, away, elo_diff in rows
        ]
    )


def _odds() -> pd.DataFrame:
    fixtures = [
        ("draw_fixture", "draw_source", "Alpha", "Beta", 2.30, 3.20, 4.40),
        ("home_fixture", "home_source", "Gamma", "Delta", 2.00, 3.30, 4.00),
        ("conflict_fixture", "conflict_source", "Epsilon", "Zeta", 2.85, 5.00, 3.00),
    ]
    rows = []
    for research_id, source_id, home, away, odds_home, odds_draw, odds_away in fixtures:
        for idx in range(3):
            rows.append(
                {
                    "source": "theoddsapi",
                    "research_fixture_id": research_id,
                    "source_fixture_id": source_id,
                    "match_date": "2026-07-01",
                    "kickoff_utc": "2026-07-01T20:00:00+00:00",
                    "competition": "FIFA World Cup",
                    "competition_type": "fifa_world_cup",
                    "home_team_raw": home,
                    "away_team_raw": away,
                    "home_team_norm": home.casefold(),
                    "away_team_norm": away.casefold(),
                    "neutral": True,
                    "bookmaker": f"book_{idx}",
                    "market": "1x2",
                    "odds_type": "current_snapshot",
                    "odds_home": odds_home,
                    "odds_draw": odds_draw,
                    "odds_away": odds_away,
                    "collected_at": "2026-06-28T12:00:00+00:00",
                    "is_closing": False,
                    "possible_club": False,
                    "needs_review": False,
                    "swapped_teams": False,
                    "source_quality_score": 1.0,
                }
            )
    return pd.DataFrame(rows)


def _conservative_candidates() -> pd.DataFrame:
    return pd.DataFrame(
        [
            _candidate("draw_1", "draw_fixture", "draw_source", "Alpha vs Beta", "Alpha", "Beta", "draw"),
            _candidate("home_1", "home_fixture", "home_source", "Gamma vs Delta", "Gamma", "Delta", "home"),
            _candidate(
                "conflict_home",
                "conflict_fixture",
                "conflict_source",
                "Epsilon vs Zeta",
                "Epsilon",
                "Zeta",
                "home",
            ),
            _candidate(
                "conflict_away",
                "conflict_fixture",
                "conflict_source",
                "Epsilon vs Zeta",
                "Epsilon",
                "Zeta",
                "away",
            ),
        ]
    )


def _candidate(
    candidate_id: str,
    research_id: str,
    source_id: str,
    fixture: str,
    home: str,
    away: str,
    outcome: str,
) -> dict[str, object]:
    return {
        "candidate_id": candidate_id,
        "research_fixture_id": research_id,
        "source_fixture_id": source_id,
        "match_date": "2026-07-01",
        "kickoff_utc": "2026-07-01T20:00:00+00:00",
        "fixture": fixture,
        "home_team": home,
        "away_team": away,
        "outcome": outcome,
        "candidate_grade": "A",
        "model_prob": 0.36,
        "odds_taken": 3.2,
        "EV_best": 0.15,
        "EV_median": 0.15,
        "risk_penalty": 0.0,
        "risk_adjusted_EV_median": 0.15,
        "eligible_for_primary": True,
        "conservative_status": "primary",
        "selection_reason": "test_primary",
        "diagnostic_only": True,
    }


def _calibration() -> pd.DataFrame:
    return pd.DataFrame(
        [
            _calibration_row("overall", "all", 5000, 0.23, 0.31, 0.08),
            _calibration_row("draw_probability_bin", "0.35-0.40", 500, 0.24, 0.36, 0.12),
            _calibration_row("draw_probability_bin", "0.20-0.25", 500, 0.21, 0.27, 0.06),
            _calibration_row("draw_probability_bin", "0.00-0.20", 500, 0.16, 0.18, 0.02),
            _calibration_row("elo_bucket", "0-50", 500, 0.24, 0.33, 0.09),
            _calibration_row("elo_bucket", "50-100", 500, 0.23, 0.31, 0.08),
            _calibration_row("neutral", "neutral", 500, 0.23, 0.31, 0.08),
            _calibration_row("tournament", "major_tournament", 500, 0.24, 0.31, 0.07),
        ]
    )


def _overall_only_calibration() -> pd.DataFrame:
    return pd.DataFrame([_calibration_row("overall", "all", 5000, 0.23, 0.31, 0.08)])


def _calibration_row(
    segment_type: str,
    segment: str,
    n: int,
    observed: float,
    predicted: float,
    gap: float,
) -> dict[str, object]:
    return {
        "segment_type": segment_type,
        "segment": segment,
        "n": n,
        "draw_brier": 0.18,
        "draw_ece": abs(gap),
        "observed_draw_rate": observed,
        "predicted_draw_rate": predicted,
        "calibration_gap": gap,
    }


def _args(draw_recalibration_stress: str = "false") -> Namespace:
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
        draw_recalibration_stress=draw_recalibration_stress,
        draw_stress_method="segment_draw_shrink",
        update_clv_snapshot="false",
    )
