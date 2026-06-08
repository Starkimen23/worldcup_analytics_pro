"""Backtest the Poisson goal baseline against historical matches."""

from __future__ import annotations

import re
from typing import Any

import pandas as pd

from src.backtesting.metrics import (
    bucket_prediction_confidence,
    compute_accuracy,
    compute_brier_score_1x2,
    compute_log_loss_1x2,
    infer_actual_result,
    infer_predicted_result,
)
from src.models.poisson import PoissonGoalModel


def _empty_backtest_matches() -> pd.DataFrame:
    return pd.DataFrame(
        columns=[
            "match_id",
            "tournament_id",
            "tournament_name",
            "year",
            "match_date",
            "home_team_name",
            "away_team_name",
            "home_team_score",
            "away_team_score",
            "actual_result",
        ]
    )


def _derive_year(row: pd.Series) -> int | None:
    if "year" in row.index and pd.notna(row["year"]):
        return int(row["year"])

    if "tournament_name" in row.index and pd.notna(row["tournament_name"]):
        match = re.search(r"(19|20)\d{2}", str(row["tournament_name"]))
        if match:
            return int(match.group(0))

    if "match_date" in row.index and pd.notna(row["match_date"]):
        match = re.search(r"(19|20)\d{2}", str(row["match_date"]))
        if match:
            return int(match.group(0))

    return None


def _safe_column(df: pd.DataFrame, column: str, default: object = None) -> pd.Series:
    if column in df.columns:
        return df[column]

    return pd.Series([default] * len(df), index=df.index)


def prepare_backtest_matches(matches_df: pd.DataFrame) -> pd.DataFrame:
    """Prepare historical matches for 1X2 Poisson backtesting."""
    if matches_df.empty:
        return _empty_backtest_matches()

    matches = matches_df.copy()
    home_scores = pd.to_numeric(_safe_column(matches, "home_team_score"), errors="coerce")
    away_scores = pd.to_numeric(_safe_column(matches, "away_team_score"), errors="coerce")
    valid_scores = home_scores.notna() & away_scores.notna()
    matches = matches[valid_scores].copy()
    home_scores = home_scores[valid_scores].astype(int)
    away_scores = away_scores[valid_scores].astype(int)

    prepared = pd.DataFrame(
        {
            "match_id": _safe_column(matches, "match_id"),
            "tournament_id": _safe_column(matches, "tournament_id"),
            "tournament_name": _safe_column(matches, "tournament_name"),
            "match_date": _safe_column(matches, "match_date"),
            "home_team_name": _safe_column(matches, "home_team_name"),
            "away_team_name": _safe_column(matches, "away_team_name"),
            "home_team_score": home_scores.values,
            "away_team_score": away_scores.values,
        },
        index=matches.index,
    )
    prepared["year"] = matches.apply(_derive_year, axis=1)
    prepared["actual_result"] = [
        infer_actual_result(home_goals, away_goals)
        for home_goals, away_goals in zip(
            prepared["home_team_score"],
            prepared["away_team_score"],
        )
    ]

    return prepared[
        [
            "match_id",
            "tournament_id",
            "tournament_name",
            "year",
            "match_date",
            "home_team_name",
            "away_team_name",
            "home_team_score",
            "away_team_score",
            "actual_result",
        ]
    ].reset_index(drop=True)


def run_poisson_backtest(
    matches_df: pd.DataFrame,
    ratings_df: pd.DataFrame,
    min_year: int | None = None,
    max_year: int | None = None,
    exclude_draws: bool = False,
    model: PoissonGoalModel | None = None,
) -> tuple[pd.DataFrame, dict]:
    """Run the Poisson baseline against historical matches."""
    prepared_matches = prepare_backtest_matches(matches_df)
    if min_year is not None:
        prepared_matches = prepared_matches[prepared_matches["year"] >= min_year]
    if max_year is not None:
        prepared_matches = prepared_matches[prepared_matches["year"] <= max_year]
    if exclude_draws:
        prepared_matches = prepared_matches[prepared_matches["actual_result"] != "draw"]

    fitted_model = (model or PoissonGoalModel()).fit(ratings_df)
    rows: list[dict[str, Any]] = []

    for _, match in prepared_matches.iterrows():
        base_row = {
            "match_id": match["match_id"],
            "tournament_id": match["tournament_id"],
            "tournament_name": match["tournament_name"],
            "year": match["year"],
            "home_team_name": match["home_team_name"],
            "away_team_name": match["away_team_name"],
            "home_team_score": match["home_team_score"],
            "away_team_score": match["away_team_score"],
            "actual_result": match["actual_result"],
        }
        try:
            prediction = fitted_model.predict_match_probabilities(
                str(match["home_team_name"]),
                str(match["away_team_name"]),
            )
        except ValueError as error:
            rows.append(
                {
                    **base_row,
                    "status": "skipped",
                    "predicted_result": None,
                    "prob_home_win": None,
                    "prob_draw": None,
                    "prob_away_win": None,
                    "predicted_confidence": None,
                    "expected_goals_home": None,
                    "expected_goals_away": None,
                    "total_expected_goals": None,
                    "most_likely_score": None,
                    "is_correct": None,
                    "was_evaluated": False,
                    "skip_reason": str(error),
                }
            )
            continue

        probabilities = {
            "home_win": prediction["prob_team_a_win"],
            "draw": prediction["prob_draw"],
            "away_win": prediction["prob_team_b_win"],
        }
        predicted_result = infer_predicted_result(
            probabilities["home_win"],
            probabilities["draw"],
            probabilities["away_win"],
        )
        confidence = max(probabilities.values())
        rows.append(
            {
                **base_row,
                "status": "evaluated",
                "predicted_result": predicted_result,
                "prob_home_win": probabilities["home_win"],
                "prob_draw": probabilities["draw"],
                "prob_away_win": probabilities["away_win"],
                "predicted_confidence": bucket_prediction_confidence(confidence),
                "expected_goals_home": prediction["expected_goals_team_a"],
                "expected_goals_away": prediction["expected_goals_team_b"],
                "total_expected_goals": prediction["total_expected_goals"],
                "most_likely_score": prediction["most_likely_score"],
                "is_correct": predicted_result == match["actual_result"],
                "was_evaluated": True,
                "skip_reason": None,
            }
        )

    results_df = pd.DataFrame(rows)
    summary = summarize_backtest_results(results_df)
    return results_df, summary


def _accuracy_grouped(results_df: pd.DataFrame, group_column: str) -> dict:
    if results_df.empty or group_column not in results_df.columns:
        return {}

    evaluated = results_df[results_df["was_evaluated"] == True].copy()  # noqa: E712
    if evaluated.empty:
        return {}

    grouped = evaluated.groupby(group_column, dropna=False)["is_correct"].mean()
    return {
        str(key): round(float(value), 4)
        for key, value in grouped.sort_index().items()
    }


def summarize_backtest_results(results_df: pd.DataFrame) -> dict:
    """Summarize evaluated and skipped Poisson backtest results."""
    if results_df.empty:
        return {
            "total_matches": 0,
            "evaluated_matches": 0,
            "skipped_matches": 0,
            "accuracy": 0.0,
            "brier_score": 0.0,
            "log_loss": 0.0,
            "accuracy_by_year": {},
            "accuracy_by_tournament": {},
            "accuracy_by_confidence_bucket": {},
            "average_prob_home_win": 0.0,
            "average_prob_draw": 0.0,
            "average_prob_away_win": 0.0,
            "average_total_expected_goals": 0.0,
        }

    evaluated = results_df[results_df["was_evaluated"] == True].copy()  # noqa: E712
    y_true = evaluated["actual_result"].tolist()
    y_pred = evaluated["predicted_result"].tolist()
    y_prob = [
        {
            "home_win": row["prob_home_win"],
            "draw": row["prob_draw"],
            "away_win": row["prob_away_win"],
        }
        for _, row in evaluated.iterrows()
    ]

    return {
        "total_matches": int(len(results_df)),
        "evaluated_matches": int(len(evaluated)),
        "skipped_matches": int((results_df["was_evaluated"] == False).sum()),  # noqa: E712
        "accuracy": compute_accuracy(y_true, y_pred),
        "brier_score": compute_brier_score_1x2(y_true, y_prob),
        "log_loss": compute_log_loss_1x2(y_true, y_prob),
        "accuracy_by_year": _accuracy_grouped(evaluated, "year"),
        "accuracy_by_tournament": _accuracy_grouped(evaluated, "tournament_id"),
        "accuracy_by_confidence_bucket": _accuracy_grouped(
            evaluated,
            "predicted_confidence",
        ),
        "average_prob_home_win": round(float(evaluated["prob_home_win"].mean()), 4)
        if not evaluated.empty
        else 0.0,
        "average_prob_draw": round(float(evaluated["prob_draw"].mean()), 4)
        if not evaluated.empty
        else 0.0,
        "average_prob_away_win": round(float(evaluated["prob_away_win"].mean()), 4)
        if not evaluated.empty
        else 0.0,
        "average_total_expected_goals": round(
            float(evaluated["total_expected_goals"].mean()),
            4,
        )
        if not evaluated.empty
        else 0.0,
        "calibration_error": _calibration_error(evaluated),
    }


def _calibration_error(evaluated: pd.DataFrame) -> float:
    """Compute simple ECE using confidence buckets already present in results."""
    if evaluated.empty:
        return 0.0
    total = len(evaluated)
    error = 0.0
    for _, group in evaluated.groupby("predicted_confidence", dropna=False):
        confidence = group[["prob_home_win", "prob_draw", "prob_away_win"]].max(axis=1).mean()
        accuracy = group["is_correct"].mean()
        error += (len(group) / total) * abs(float(confidence) - float(accuracy))
    return round(error, 6)
