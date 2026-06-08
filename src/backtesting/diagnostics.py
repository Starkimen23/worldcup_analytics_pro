"""Diagnostics for model backtesting outputs."""

from __future__ import annotations

import pandas as pd


def _evaluated(results_df: pd.DataFrame) -> pd.DataFrame:
    if results_df.empty or "was_evaluated" not in results_df.columns:
        return pd.DataFrame()

    return results_df[results_df["was_evaluated"] == True].copy()  # noqa: E712


def _distribution(series: pd.Series) -> dict:
    counts = series.dropna().value_counts().sort_index()
    total = int(counts.sum())
    return {
        str(label): {
            "count": int(count),
            "share": round(float(count / total), 4) if total else 0.0,
        }
        for label, count in counts.items()
    }


def summarize_result_distribution(results_df: pd.DataFrame) -> dict:
    """Summarize actual 1X2 result distribution."""
    if results_df.empty or "actual_result" not in results_df.columns:
        return {}

    return _distribution(results_df["actual_result"])


def summarize_prediction_distribution(results_df: pd.DataFrame) -> dict:
    """Summarize predicted 1X2 result distribution for evaluated rows."""
    evaluated = _evaluated(results_df)
    if evaluated.empty or "predicted_result" not in evaluated.columns:
        return {}

    return _distribution(evaluated["predicted_result"])


def summarize_accuracy_by_confidence(results_df: pd.DataFrame) -> pd.DataFrame:
    """Return accuracy by confidence bucket."""
    evaluated = _evaluated(results_df)
    if evaluated.empty or "predicted_confidence" not in evaluated.columns:
        return pd.DataFrame(
            columns=["predicted_confidence", "matches", "accuracy"]
        )

    summary = evaluated.groupby("predicted_confidence", dropna=False).agg(
        matches=("is_correct", "size"),
        accuracy=("is_correct", "mean"),
    )
    return summary.reset_index().assign(
        accuracy=lambda df: df["accuracy"].round(4)
    )


def summarize_accuracy_by_year(results_df: pd.DataFrame) -> pd.DataFrame:
    """Return accuracy by tournament year."""
    evaluated = _evaluated(results_df)
    if evaluated.empty or "year" not in evaluated.columns:
        return pd.DataFrame(columns=["year", "matches", "accuracy"])

    summary = evaluated.groupby("year", dropna=False).agg(
        matches=("is_correct", "size"),
        accuracy=("is_correct", "mean"),
    )
    return summary.reset_index().assign(accuracy=lambda df: df["accuracy"].round(4))


def summarize_accuracy_by_tournament(results_df: pd.DataFrame) -> pd.DataFrame:
    """Return accuracy by tournament."""
    evaluated = _evaluated(results_df)
    if evaluated.empty or "tournament_id" not in evaluated.columns:
        return pd.DataFrame(columns=["tournament_id", "matches", "accuracy"])

    summary = evaluated.groupby("tournament_id", dropna=False).agg(
        tournament_name=("tournament_name", "first"),
        matches=("is_correct", "size"),
        accuracy=("is_correct", "mean"),
    )
    return summary.reset_index().assign(accuracy=lambda df: df["accuracy"].round(4))


def summarize_skipped_matches(results_df_or_skipped_df: pd.DataFrame) -> pd.DataFrame:
    """Return skipped match rows with skip reasons."""
    if results_df_or_skipped_df.empty:
        return pd.DataFrame(
            columns=[
                "match_id",
                "tournament_name",
                "year",
                "home_team_name",
                "away_team_name",
                "skip_reason",
            ]
        )

    data = results_df_or_skipped_df.copy()
    if "was_evaluated" in data.columns:
        data = data[data["was_evaluated"] == False].copy()  # noqa: E712

    columns = [
        "match_id",
        "tournament_name",
        "year",
        "home_team_name",
        "away_team_name",
        "skip_reason",
    ]
    for column in columns:
        if column not in data.columns:
            data[column] = None

    return data[columns].reset_index(drop=True)


def compare_model_vs_baseline(
    poisson_summary: dict,
    baseline_summary: dict,
) -> dict:
    """Compare Poisson summary against a naive baseline summary."""
    poisson_accuracy = float(poisson_summary.get("accuracy", 0.0))
    baseline_accuracy = float(baseline_summary.get("accuracy", 0.0))
    return {
        "poisson_accuracy": poisson_accuracy,
        "baseline_accuracy": baseline_accuracy,
        "accuracy_lift": round(poisson_accuracy - baseline_accuracy, 4),
        "poisson_evaluated_matches": int(poisson_summary.get("evaluated_matches", 0)),
        "baseline_evaluated_matches": int(baseline_summary.get("evaluated_matches", 0)),
        "poisson_skipped_matches": int(poisson_summary.get("skipped_matches", 0)),
        "baseline_skipped_matches": int(baseline_summary.get("skipped_matches", 0)),
    }


def build_backtest_diagnostics_report(
    poisson_results_df: pd.DataFrame,
    poisson_summary: dict,
    baseline_results_df: pd.DataFrame | None = None,
    baseline_summary: dict | None = None,
) -> dict:
    """Build a compact diagnostics report for JSON export."""
    report = {
        "poisson_summary": poisson_summary,
        "actual_result_distribution": summarize_result_distribution(poisson_results_df),
        "poisson_prediction_distribution": summarize_prediction_distribution(
            poisson_results_df
        ),
        "poisson_skipped_matches": int(
            len(summarize_skipped_matches(poisson_results_df))
        ),
    }
    if baseline_results_df is not None:
        report["baseline_prediction_distribution"] = summarize_prediction_distribution(
            baseline_results_df
        )
    if baseline_summary is not None:
        report["baseline_summary"] = baseline_summary
        report["model_vs_baseline"] = compare_model_vs_baseline(
            poisson_summary,
            baseline_summary,
        )

    return report
