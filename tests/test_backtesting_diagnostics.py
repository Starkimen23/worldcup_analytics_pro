import pandas as pd

from src.backtesting.diagnostics import (
    build_backtest_diagnostics_report,
    compare_model_vs_baseline,
    summarize_accuracy_by_confidence,
    summarize_accuracy_by_tournament,
    summarize_accuracy_by_year,
    summarize_prediction_distribution,
    summarize_result_distribution,
)


def _results() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "match_id": ["M-1", "M-2", "M-3"],
            "tournament_id": ["WC-2022", "WC-2022", "WC-2018"],
            "tournament_name": ["2022 FIFA Men's World Cup"] * 2
            + ["2018 FIFA Men's World Cup"],
            "year": [2022, 2022, 2018],
            "actual_result": ["home_win", "draw", "away_win"],
            "predicted_result": ["home_win", "home_win", None],
            "predicted_confidence": ["high", "low", None],
            "is_correct": [True, False, None],
            "was_evaluated": [True, True, False],
            "skip_reason": [None, None, "Team not found"],
        }
    )


def test_summarize_result_distribution() -> None:
    distribution = summarize_result_distribution(_results())

    assert distribution["home_win"]["count"] == 1
    assert distribution["draw"]["count"] == 1


def test_summarize_prediction_distribution() -> None:
    distribution = summarize_prediction_distribution(_results())

    assert distribution["home_win"]["count"] == 2


def test_summarize_accuracy_by_confidence() -> None:
    summary = summarize_accuracy_by_confidence(_results())

    assert set(summary["predicted_confidence"]) == {"high", "low"}


def test_summarize_accuracy_by_year() -> None:
    summary = summarize_accuracy_by_year(_results())

    assert 2022 in set(summary["year"])


def test_summarize_accuracy_by_tournament() -> None:
    summary = summarize_accuracy_by_tournament(_results())

    assert "WC-2022" in set(summary["tournament_id"])


def test_compare_model_vs_baseline() -> None:
    comparison = compare_model_vs_baseline(
        {"accuracy": 0.6, "evaluated_matches": 10, "skipped_matches": 1},
        {"accuracy": 0.5, "evaluated_matches": 10, "skipped_matches": 1},
    )

    assert comparison["accuracy_lift"] == 0.1


def test_build_backtest_diagnostics_report() -> None:
    report = build_backtest_diagnostics_report(
        _results(),
        {"accuracy": 0.5, "evaluated_matches": 2, "skipped_matches": 1},
        _results(),
        {"accuracy": 0.4, "evaluated_matches": 2, "skipped_matches": 1},
    )

    assert "poisson_summary" in report
    assert "model_vs_baseline" in report
