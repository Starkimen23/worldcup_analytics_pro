"""Naive baseline models for backtesting comparison."""

from __future__ import annotations

from typing import Any

import pandas as pd

from src.backtesting.metrics import compute_accuracy, infer_actual_result
from src.backtesting.poisson_backtest import prepare_backtest_matches
from src.entities import normalize_team_name


def get_team_ranking_score(team_name: str, ratings_df: pd.DataFrame) -> float | None:
    """Return ranking_score for a team name, or None when unavailable."""
    normalized_name = normalize_team_name(team_name)
    if normalized_name is None or ratings_df.empty or "model_team_name" not in ratings_df:
        return None

    lookup = ratings_df.copy()
    lookup["_normalized_team_name"] = lookup["model_team_name"].map(
        lambda value: normalize_team_name(value)
    )
    match = lookup[
        lookup["_normalized_team_name"].str.casefold() == normalized_name.casefold()
    ]
    if match.empty or "ranking_score" not in match.columns:
        return None

    ranking_score = pd.to_numeric(match.iloc[0]["ranking_score"], errors="coerce")
    if pd.isna(ranking_score):
        return None

    return float(ranking_score)


def predict_naive_result(
    home_team_name: str,
    away_team_name: str,
    ratings_df: pd.DataFrame,
    draw_threshold: float = 3.0,
) -> str | None:
    """Predict 1X2 from ranking_score difference."""
    home_score = get_team_ranking_score(home_team_name, ratings_df)
    away_score = get_team_ranking_score(away_team_name, ratings_df)
    if home_score is None or away_score is None:
        return None

    diff = home_score - away_score
    if diff > draw_threshold:
        return "home_win"
    if diff < -draw_threshold:
        return "away_win"
    return "draw"


def run_naive_ranking_backtest(
    matches_df: pd.DataFrame,
    ratings_df: pd.DataFrame,
    min_year: int | None = None,
    max_year: int | None = None,
    draw_threshold: float = 3.0,
) -> tuple[pd.DataFrame, dict]:
    """Backtest a simple ranking-score baseline."""
    prepared_matches = prepare_backtest_matches(matches_df)
    if min_year is not None:
        prepared_matches = prepared_matches[prepared_matches["year"] >= min_year]
    if max_year is not None:
        prepared_matches = prepared_matches[prepared_matches["year"] <= max_year]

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
            "actual_result": infer_actual_result(
                int(match["home_team_score"]),
                int(match["away_team_score"]),
            ),
        }
        predicted_result = predict_naive_result(
            str(match["home_team_name"]),
            str(match["away_team_name"]),
            ratings_df,
            draw_threshold=draw_threshold,
        )
        if predicted_result is None:
            rows.append(
                {
                    **base_row,
                    "status": "skipped",
                    "predicted_result": None,
                    "is_correct": None,
                    "was_evaluated": False,
                    "skip_reason": "Missing ranking_score for one or both teams.",
                }
            )
            continue

        rows.append(
            {
                **base_row,
                "status": "evaluated",
                "predicted_result": predicted_result,
                "is_correct": predicted_result == base_row["actual_result"],
                "was_evaluated": True,
                "skip_reason": None,
            }
        )

    results_df = pd.DataFrame(rows)
    evaluated = results_df[results_df["was_evaluated"] == True] if not results_df.empty else results_df  # noqa: E712
    y_true = evaluated["actual_result"].tolist() if not evaluated.empty else []
    y_pred = evaluated["predicted_result"].tolist() if not evaluated.empty else []
    summary = {
        "total_matches": int(len(results_df)),
        "evaluated_matches": int(len(evaluated)),
        "skipped_matches": int((results_df["was_evaluated"] == False).sum())  # noqa: E712
        if not results_df.empty
        else 0,
        "accuracy": compute_accuracy(y_true, y_pred),
        "draw_threshold": draw_threshold,
    }
    return results_df, summary
