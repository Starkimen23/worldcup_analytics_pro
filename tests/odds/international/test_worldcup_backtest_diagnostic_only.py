import pandas as pd

from scripts.backtests.backtest_worldcup_market_edge_v4_1 import (
    build_worldcup_backtest_rows,
    summarize_worldcup_backtest,
)
from scripts.reports.build_worldcup_market_edge_report import render_worldcup_report


def _predictions(y_true: str = "") -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "match_id": 1,
                "match_date": "2026-06-12",
                "home_team": "Mexico",
                "away_team": "Canada",
                "split": "test",
                "p_home_model": 0.60,
                "p_draw_model": 0.22,
                "p_away_model": 0.18,
                "y_true": y_true,
                "model_name": "m",
                "model_version": "v4_1_weighted_softmax_elo_form",
            }
        ]
    )


def _odds(result: str | None = None, close: float | None = 2.00) -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "internal_match_id": 1,
                "match_id": 1,
                "match_date": "2026-06-12",
                "competition": "FIFA World Cup 2026",
                "competition_type": "fifa_world_cup",
                "home_team_raw": "Mexico",
                "away_team_raw": "Canada",
                "bookmaker": "pinnacle",
                "market": "1x2",
                "odds_type": "snapshot",
                "odds_home": 2.10,
                "odds_draw": 3.30,
                "odds_away": 4.20,
                "odds_home_close": close,
                "is_closing": False,
                "p_home_novig_shin": 0.50,
                "p_draw_novig_shin": 0.29,
                "p_away_novig_shin": 0.21,
                "source": "local_csv",
                "source_quality_score": 0.6,
                "result_1x2": result,
            }
        ]
    )


def test_future_worldcup_odds_with_no_result_are_diagnostic_only_no_roi() -> None:
    rows = build_worldcup_backtest_rows(
        _predictions(""),
        _odds(result=None),
        novig_method="shin",
        ev_threshold=0.03,
        edge_threshold=0.02,
        min_odds=1.6,
        max_odds=5.0,
        stake_mode="flat",
        flat_stake_amount=1.0,
        initial_bankroll=100.0,
        kelly_fraction=0.25,
        max_stake_pct=0.01,
    )
    summary = summarize_worldcup_backtest(
        rows,
        predictions=_predictions(""),
        odds=_odds(result=None),
        competition_scope="worldcup",
        market_source="pinnacle",
        novig_method="shin",
    )

    assert summary["diagnostic_only"]
    assert "no_results_yet" in summary["diagnostic_only_reasons"]
    assert summary["betting_metrics"]["roi"] is None
    assert summary["conclusion"] == "future odds only, no realized backtest"


def test_historical_row_with_result_calculates_roi() -> None:
    rows = build_worldcup_backtest_rows(
        _predictions("home_win"),
        _odds(result="home_win"),
        novig_method="shin",
        ev_threshold=0.03,
        edge_threshold=0.02,
        min_odds=1.6,
        max_odds=5.0,
        stake_mode="flat",
        flat_stake_amount=1.0,
        initial_bankroll=100.0,
        kelly_fraction=0.25,
        max_stake_pct=0.01,
    )
    summary = summarize_worldcup_backtest(
        rows,
        predictions=_predictions("home_win"),
        odds=_odds(result="home_win"),
        competition_scope="worldcup",
        market_source="pinnacle",
        novig_method="shin",
    )

    home = rows[rows["outcome"] == "home"].iloc[0]
    assert bool(home["bet_flag"])
    assert round(float(home["profit"]), 2) == 1.10
    assert summary["betting_metrics"]["roi"] == 1.1


def test_clv_invalid_when_odds_taken_equals_closing_odds() -> None:
    rows = build_worldcup_backtest_rows(
        _predictions("home_win"),
        _odds(result="home_win", close=2.10),
        novig_method="shin",
        ev_threshold=0.03,
        edge_threshold=0.02,
        min_odds=1.6,
        max_odds=5.0,
        stake_mode="flat",
        flat_stake_amount=1.0,
        initial_bankroll=100.0,
        kelly_fraction=0.25,
        max_stake_pct=0.01,
    )

    home = rows[rows["outcome"] == "home"].iloc[0]
    assert home["clv_status"] == "invalid_same_as_taken"
    assert pd.isna(home["clv_decimal"])


def test_clv_positive_when_odds_taken_beats_closing_odds() -> None:
    rows = build_worldcup_backtest_rows(
        _predictions("home_win"),
        _odds(result="home_win", close=2.00),
        novig_method="shin",
        ev_threshold=0.03,
        edge_threshold=0.02,
        min_odds=1.6,
        max_odds=5.0,
        stake_mode="flat",
        flat_stake_amount=1.0,
        initial_bankroll=100.0,
        kelly_fraction=0.25,
        max_stake_pct=0.01,
    )

    home = rows[rows["outcome"] == "home"].iloc[0]
    assert home["clv_status"] == "valid"
    assert float(home["clv_decimal"]) > 0


def test_report_says_no_data_when_no_rows_exist() -> None:
    report = render_worldcup_report(
        {
            "conclusion": "no data",
            "diagnostic_only": True,
            "diagnostic_only_reasons": ["no_odds_data"],
            "coverage": {"odds_rows_selected": 0},
        },
        pd.DataFrame(),
    )

    assert "Conclusion: **no data**" in report
