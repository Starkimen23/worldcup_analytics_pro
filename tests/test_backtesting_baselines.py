import pandas as pd

from src.backtesting.baselines import (
    get_team_ranking_score,
    predict_naive_result,
    run_naive_ranking_backtest,
)


def _ratings() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "model_team_name": ["Brazil", "Germany"],
            "ranking_score": [88.0, 80.0],
        }
    )


def _matches() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "match_id": ["M-1", "M-2"],
            "tournament_id": ["WC-2022", "WC-2022"],
            "tournament_name": ["2022 FIFA Men's World Cup"] * 2,
            "match_date": ["2022-11-20", "2022-11-21"],
            "home_team_name": ["Brazil", "Unknown"],
            "away_team_name": ["Germany", "Brazil"],
            "home_team_score": [2, 0],
            "away_team_score": [1, 1],
        }
    )


def test_get_team_ranking_score_finds_team() -> None:
    assert get_team_ranking_score("Brazil", _ratings()) == 88.0


def test_get_team_ranking_score_returns_none_for_missing_team() -> None:
    assert get_team_ranking_score("Atlantis", _ratings()) is None


def test_predict_naive_result_home_win() -> None:
    assert predict_naive_result("Brazil", "Germany", _ratings()) == "home_win"


def test_predict_naive_result_away_win() -> None:
    assert predict_naive_result("Germany", "Brazil", _ratings()) == "away_win"


def test_predict_naive_result_draw_within_threshold() -> None:
    assert (
        predict_naive_result("Brazil", "Germany", _ratings(), draw_threshold=10.0)
        == "draw"
    )


def test_run_naive_ranking_backtest_returns_results_and_summary() -> None:
    results, summary = run_naive_ranking_backtest(_matches(), _ratings())

    assert len(results) == 2
    assert summary["total_matches"] == 2
    assert summary["evaluated_matches"] == 1


def test_run_naive_ranking_backtest_handles_missing_teams() -> None:
    results, summary = run_naive_ranking_backtest(_matches(), _ratings())

    assert summary["skipped_matches"] == 1
    assert bool(results.loc[1, "was_evaluated"]) is False
