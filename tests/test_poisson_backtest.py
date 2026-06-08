import pandas as pd

from src.backtesting.poisson_backtest import (
    prepare_backtest_matches,
    run_poisson_backtest,
    summarize_backtest_results,
)


def _mock_matches() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "match_id": ["M-1", "M-2", "M-3"],
            "tournament_id": ["WC-2022", "WC-2022", "WC-2022"],
            "tournament_name": ["2022 FIFA Men's World Cup"] * 3,
            "match_date": ["2022-11-20", "2022-11-21", "2022-11-22"],
            "home_team_name": ["Brazil", "Germany", "Brazil"],
            "away_team_name": ["Germany", "Brazil", "Unknown Team"],
            "home_team_score": [2, 1, None],
            "away_team_score": [1, 1, 0],
        }
    )


def _mock_ratings() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "model_team_name": ["Brazil", "Germany"],
            "avg_goals_for": [2.0, 1.8],
            "avg_goals_against": [0.9, 1.1],
            "adjusted_power_rating": [88.0, 84.0],
            "ranking_score": [88.0, 84.0],
            "matches_played": [100, 90],
            "is_model_eligible": [True, True],
            "sample_size_label": ["high_sample", "high_sample"],
        }
    )


def test_prepare_backtest_matches_generates_actual_result() -> None:
    prepared = prepare_backtest_matches(_mock_matches())

    assert prepared.loc[0, "actual_result"] == "home_win"
    assert prepared.loc[1, "actual_result"] == "draw"


def test_prepare_backtest_matches_excludes_missing_scores() -> None:
    prepared = prepare_backtest_matches(_mock_matches())

    assert len(prepared) == 2


def test_run_poisson_backtest_returns_results_and_summary() -> None:
    results, summary = run_poisson_backtest(_mock_matches(), _mock_ratings())

    assert isinstance(results, pd.DataFrame)
    assert summary["total_matches"] == 2
    assert summary["evaluated_matches"] == 2
    assert "is_correct" in results.columns


def test_summarize_backtest_results_returns_metrics() -> None:
    results, _ = run_poisson_backtest(_mock_matches(), _mock_ratings())

    summary = summarize_backtest_results(results)

    assert "accuracy" in summary
    assert "brier_score" in summary
    assert "log_loss" in summary
    assert "calibration_error" in summary


def test_run_poisson_backtest_handles_missing_teams_without_breaking() -> None:
    matches = pd.DataFrame(
        {
            "match_id": ["M-1"],
            "tournament_id": ["WC-2022"],
            "tournament_name": ["2022 FIFA Men's World Cup"],
            "match_date": ["2022-11-20"],
            "home_team_name": ["Brazil"],
            "away_team_name": ["Unknown Team"],
            "home_team_score": [2],
            "away_team_score": [1],
        }
    )

    results, summary = run_poisson_backtest(matches, _mock_ratings())

    assert summary["evaluated_matches"] == 0
    assert summary["skipped_matches"] == 1
    assert bool(results.loc[0, "was_evaluated"]) is False
