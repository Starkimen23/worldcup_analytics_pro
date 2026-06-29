import pandas as pd

from scripts.backtests.backtest_market_edge_v4_1 import build_backtest_rows


def test_backtest_settlement_profit_for_win_loss() -> None:
    predictions = pd.DataFrame(
        [
            {
                "match_id": 1,
                "match_date": "2022-01-01",
                "home_team": "A",
                "away_team": "B",
                "split": "test",
                "p_home_model": 0.60,
                "p_draw_model": 0.20,
                "p_away_model": 0.20,
                "y_true": "home_win",
                "model_name": "m",
                "model_version": "v",
                "elo_diff": 25,
                "match_importance": "league",
                "neutral": False,
            }
        ]
    )
    odds = pd.DataFrame(
        [
            {
                "match_id": 1,
                "match_date": "2022-01-01",
                "league": "T",
                "home_team": "A",
                "away_team": "B",
                "bookmaker": "test",
                "odds_type": "snapshot",
                "odds_home": 2.10,
                "odds_draw": 3.20,
                "odds_away": 4.00,
                "is_closing": False,
                "p_home_novig_shin": 0.50,
                "p_draw_novig_shin": 0.30,
                "p_away_novig_shin": 0.20,
                "result_1x2": "home_win",
            }
        ]
    )

    rows = build_backtest_rows(
        predictions,
        odds,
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

    assert bool(home["bet_flag"])
    assert home["stake"] == 1.0
    assert round(float(home["profit"]), 2) == 1.10
