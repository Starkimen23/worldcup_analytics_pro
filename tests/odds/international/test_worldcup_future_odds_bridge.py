from __future__ import annotations

from argparse import Namespace
from pathlib import Path

import pandas as pd

from scripts.backtests.backtest_worldcup_market_edge_v4_1 import (
    build_worldcup_backtest_rows,
    prepare_worldcup_market_rows,
)
from scripts.backtests.build_v4_1_future_features_from_odds import (
    FEATURE_COLUMNS,
    build_future_features,
)
from scripts.backtests.generate_v4_1_predictions_for_odds_fixtures import (
    generate_future_predictions,
)
from scripts.odds.build_worldcup_future_fixtures_from_odds import (
    build_future_fixtures_from_odds,
)
from scripts.pipelines.run_worldcup_odds_ev_pipeline import build_commands
from scripts.reports.build_worldcup_ev_candidates_report import (
    build_paper_tracking_seed,
    render_candidate_report,
)


def test_future_fixture_builder_creates_research_id_and_groups_bookmakers() -> None:
    fixtures = build_future_fixtures_from_odds(_odds_rows(include_research=False))

    assert len(fixtures) == 1
    row = fixtures.iloc[0]
    assert str(row["research_fixture_id"]).startswith("wc2026_odds_")
    assert row["source_fixture_id"] == "fixture_1"
    assert row["bookmakers_count"] == 3
    assert row["odds_rows_count"] == 3
    assert not bool(row["has_internal_match_id"])
    assert pd.isna(row["result_1x2"])
    assert pd.isna(row["y_true"])


def test_future_feature_builder_creates_expected_9_features_without_odds_columns() -> None:
    fixtures = build_future_fixtures_from_odds(_odds_rows(include_research=False))
    features, audit = build_future_features(fixtures, _elo_history())

    assert len(features) == 1
    assert set(FEATURE_COLUMNS).issubset(features.columns)
    assert not any(column.startswith("odds_") for column in features.columns)
    assert not bool(features.iloc[0]["not_predictable"])
    assert float(features.iloc[0]["feature_quality_score"]) >= 0.7
    assert len(audit) == 1


def test_prediction_generator_works_without_y_true_or_internal_match_id() -> None:
    fixtures = build_future_fixtures_from_odds(_odds_rows(include_research=False))
    features, _ = build_future_features(fixtures, _elo_history())

    predictions = generate_future_predictions(features, _weights(), temperature=0.8)

    assert len(predictions) == 1
    row = predictions.iloc[0]
    assert row["split"] == "future/current"
    assert pd.isna(row["y_true"])
    assert pd.isna(row["internal_match_id"])
    prob_sum = row["p_home_model"] + row["p_draw_model"] + row["p_away_model"]
    assert abs(float(prob_sum) - 1.0) < 1e-9


def test_ev_candidates_join_on_research_fixture_id_without_realized_profit() -> None:
    predictions = _predictions(research_fixture_id="research_1", source_fixture_id="fixture_1")
    odds = _odds_rows(include_research=True)

    rows = build_worldcup_backtest_rows(
        predictions,
        odds,
        novig_method="shin",
        ev_threshold=0.03,
        edge_threshold=0.02,
        min_odds=1.40,
        max_odds=8.00,
        price_mode="best",
        min_bookmakers=3,
        min_feature_quality=0.70,
    )

    home = rows[rows["outcome"] == "home"].iloc[0]
    assert home["join_key_type"] == "research_fixture_id"
    assert bool(home["candidate_flag"])
    assert not bool(home["bet_flag"])
    assert float(home["stake"]) == 0.0
    assert pd.isna(home["profit"])
    assert not bool(home["has_result"])
    assert "future_fixture_no_result" in str(home["diagnostic_only_reason"])


def test_ev_candidates_can_join_on_source_fixture_id_without_internal_match_id() -> None:
    predictions = _predictions(research_fixture_id="", source_fixture_id="fixture_1")
    odds = _odds_rows(include_research=False)

    rows = build_worldcup_backtest_rows(
        predictions,
        odds,
        novig_method="shin",
        ev_threshold=0.03,
        edge_threshold=0.02,
        min_odds=1.40,
        max_odds=8.00,
        price_mode="best",
        min_bookmakers=3,
        min_feature_quality=0.70,
    )

    assert not rows.empty
    assert set(rows["join_key_type"]) == {"source_fixture_id"}
    assert rows["internal_match_id"].isna().all()


def test_market_aggregation_best_median_average_modes() -> None:
    odds = _odds_rows(include_research=True)

    best = prepare_worldcup_market_rows(odds, price_mode="best", novig_method="shin")
    median = prepare_worldcup_market_rows(odds, price_mode="median", novig_method="shin")
    average = prepare_worldcup_market_rows(odds, price_mode="average", novig_method="shin")

    assert len(best) == 1
    assert float(best.iloc[0]["odds_home"]) == 2.40
    assert best.iloc[0]["best_bookmaker_home"] == "book_c"
    assert best.iloc[0]["num_bookmakers"] == 3
    assert float(median.iloc[0]["odds_home"]) == 2.20
    assert round(float(average.iloc[0]["odds_draw"]), 6) == round((3.20 + 3.40 + 3.60) / 3, 6)


def test_candidate_filtering_respects_bookmakers_and_feature_quality() -> None:
    predictions = _predictions(research_fixture_id="research_1", source_fixture_id="fixture_1")
    odds = _odds_rows(include_research=True)

    too_few_books = build_worldcup_backtest_rows(
        predictions,
        odds,
        novig_method="shin",
        ev_threshold=0.03,
        edge_threshold=0.02,
        min_odds=1.40,
        max_odds=8.00,
        price_mode="best",
        min_bookmakers=4,
        min_feature_quality=0.70,
    )
    low_quality = build_worldcup_backtest_rows(
        predictions.assign(feature_quality_score=0.60),
        odds,
        novig_method="shin",
        ev_threshold=0.03,
        edge_threshold=0.02,
        min_odds=1.40,
        max_odds=8.00,
        price_mode="best",
        min_bookmakers=3,
        min_feature_quality=0.70,
    )

    assert not bool(too_few_books[too_few_books["outcome"] == "home"].iloc[0]["candidate_flag"])
    assert "below_min_bookmakers" in too_few_books["candidate_filter_reason"].str.cat(sep=";")
    assert not bool(low_quality[low_quality["outcome"] == "home"].iloc[0]["candidate_flag"])
    assert "below_min_feature_quality" in low_quality["candidate_filter_reason"].str.cat(sep=";")


def test_paper_tracking_seed_and_report_are_diagnostic_only() -> None:
    rows = build_worldcup_backtest_rows(
        _predictions(research_fixture_id="research_1", source_fixture_id="fixture_1"),
        _odds_rows(include_research=True),
        novig_method="shin",
        ev_threshold=0.03,
        edge_threshold=0.02,
        min_odds=1.40,
        max_odds=8.00,
        price_mode="best",
        min_bookmakers=3,
        min_feature_quality=0.70,
    )

    paper = build_paper_tracking_seed(rows)
    report = render_candidate_report(
        rows,
        odds=_odds_rows(include_research=True),
        predictions=_predictions(research_fixture_id="research_1", source_fixture_id="fixture_1"),
        paper_rows=len(paper),
        manifest={"requests_remaining": "10"},
        price_mode="best",
    )

    assert len(paper) == 1
    assert paper.iloc[0]["result_status"] == "pending"
    assert bool(paper.iloc[0]["diagnostic_only"])
    assert paper.iloc[0]["clv_status"] == "not_started"
    assert "profit" not in paper.columns
    assert "No realized ROI yet" in report
    assert "diagnostic_only | True" in report


def test_orchestrator_builds_dry_run_commands_without_production_endpoint() -> None:
    args = Namespace(
        fetch_odds="true",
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
    )

    commands = build_commands(args, python_executable="python")
    flat = "\n".join(" ".join(command) for command in commands)

    assert len(commands) == 6
    assert "fetch_theoddsapi_worldcup_2026_odds.py" in flat
    assert "build_worldcup_future_fixtures_from_odds.py" in flat
    assert "/predict/match" not in flat


def test_existing_historical_backtest_still_settles_with_match_id() -> None:
    predictions = pd.DataFrame(
        [
            {
                "match_id": 99,
                "match_date": "2026-06-12",
                "home_team": "Alpha",
                "away_team": "Beta",
                "split": "test",
                "p_home_model": 0.65,
                "p_draw_model": 0.20,
                "p_away_model": 0.15,
                "y_true": "home_win",
            }
        ]
    )
    odds = _odds_rows(include_research=False).assign(
        internal_match_id=99,
        match_id=99,
        result_1x2="home_win",
    )

    rows = build_worldcup_backtest_rows(
        predictions,
        odds,
        novig_method="shin",
        ev_threshold=0.03,
        edge_threshold=0.02,
        min_odds=1.40,
        max_odds=8.00,
        price_mode="bookmaker",
        min_bookmakers=1,
        min_feature_quality=0.0,
    )

    home = rows[rows["outcome"] == "home"].iloc[0]
    assert home["join_key_type"] == "match_id"
    assert bool(home["bet_flag"])
    assert float(home["stake"]) == 1.0
    assert round(float(home["profit"]), 2) == 1.10


def test_new_bridge_scripts_do_not_call_production_predict_endpoint() -> None:
    scripts = [
        Path("scripts/odds/build_worldcup_future_fixtures_from_odds.py"),
        Path("scripts/backtests/build_v4_1_future_features_from_odds.py"),
        Path("scripts/backtests/generate_v4_1_predictions_for_odds_fixtures.py"),
        Path("scripts/reports/build_worldcup_ev_candidates_report.py"),
        Path("scripts/pipelines/run_worldcup_odds_ev_pipeline.py"),
    ]

    for script in scripts:
        assert "/predict/match" not in script.read_text(encoding="utf-8")


def _odds_rows(*, include_research: bool) -> pd.DataFrame:
    rows = []
    for bookmaker, home, draw, away in [
        ("book_a", 2.10, 3.20, 3.90),
        ("book_b", 2.20, 3.40, 4.10),
        ("book_c", 2.40, 3.60, 4.30),
    ]:
        row = {
            "source": "theoddsapi",
            "source_fixture_id": "fixture_1",
            "internal_match_id": pd.NA,
            "match_date": "2026-07-01",
            "kickoff_utc": "2026-07-01T20:00:00+00:00",
            "competition": "FIFA World Cup",
            "competition_type": "fifa_world_cup",
            "season": "2026",
            "home_team_raw": "Alpha",
            "away_team_raw": "Beta",
            "home_team_norm": "alpha",
            "away_team_norm": "beta",
            "neutral": True,
            "bookmaker": bookmaker,
            "market": "1x2",
            "odds_type": "current_snapshot",
            "odds_home": home,
            "odds_draw": draw,
            "odds_away": away,
            "collected_at": "2026-06-28T12:00:00+00:00",
            "is_closing": False,
            "source_quality_score": 0.6,
        }
        if include_research:
            row["research_fixture_id"] = "research_1"
        rows.append(row)
    return pd.DataFrame(rows)


def _elo_history() -> pd.DataFrame:
    return pd.DataFrame(
        [
            _history_row("2026-05-01", "Alpha", "Gamma", 2, 0, 1510, 1490, 1520, 1480),
            _history_row("2026-05-10", "Delta", "Alpha", 1, 1, 1500, 1520, 1501, 1521),
            _history_row("2026-05-20", "Alpha", "Epsilon", 3, 1, 1521, 1480, 1530, 1471),
            _history_row("2026-05-02", "Beta", "Gamma", 0, 1, 1500, 1490, 1490, 1500),
            _history_row("2026-05-12", "Delta", "Beta", 1, 2, 1500, 1490, 1491, 1499),
            _history_row("2026-05-22", "Beta", "Epsilon", 1, 1, 1499, 1470, 1498, 1471),
        ]
    )


def _history_row(
    match_date: str,
    home: str,
    away: str,
    home_score: int,
    away_score: int,
    elo_pre_home: float,
    elo_pre_away: float,
    elo_post_home: float,
    elo_post_away: float,
) -> dict[str, object]:
    return {
        "match_date": match_date,
        "home_team": home,
        "away_team": away,
        "home_score": home_score,
        "away_score": away_score,
        "actual_result": "home_win" if home_score > away_score else "draw" if home_score == away_score else "away_win",
        "match_importance": "friendly",
        "neutral": True,
        "elo_pre_home": elo_pre_home,
        "elo_pre_away": elo_pre_away,
        "elo_post_home": elo_post_home,
        "elo_post_away": elo_post_away,
    }


def _weights() -> pd.DataFrame:
    rows = [
        {
            "feature": "intercept",
            "home_win": 0.10,
            "draw": 0.00,
            "away_win": -0.10,
            "train_mean": 0.0,
            "train_std": 1.0,
        }
    ]
    for feature in FEATURE_COLUMNS:
        rows.append(
            {
                "feature": feature,
                "home_win": 0.05,
                "draw": 0.00,
                "away_win": -0.05,
                "train_mean": 0.0,
                "train_std": 1.0,
            }
        )
    return pd.DataFrame(rows)


def _predictions(*, research_fixture_id: str, source_fixture_id: str) -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "research_fixture_id": research_fixture_id,
                "source_fixture_id": source_fixture_id,
                "internal_match_id": pd.NA,
                "match_date": "2026-07-01",
                "kickoff_utc": "2026-07-01T20:00:00+00:00",
                "home_team": "Alpha",
                "away_team": "Beta",
                "split": "future/current",
                "p_home_model": 0.65,
                "p_draw_model": 0.20,
                "p_away_model": 0.15,
                "y_true": pd.NA,
                "model_name": "WeightedSoftmaxEloFormModel",
                "model_version": "v4_1_weighted_softmax_elo_form",
                "diagnostic_only": True,
                "feature_quality_score": 0.80,
                "missing_feature_flags": "",
            }
        ]
    )
