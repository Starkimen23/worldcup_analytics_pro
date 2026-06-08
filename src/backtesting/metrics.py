"""Evaluation metrics for 1X2 football match predictions."""

from __future__ import annotations

import math

VALID_RESULTS = ("home_win", "draw", "away_win")


def infer_actual_result(home_goals: int, away_goals: int) -> str:
    """Infer 1X2 result label from final goals."""
    if home_goals > away_goals:
        return "home_win"
    if home_goals == away_goals:
        return "draw"
    return "away_win"


def infer_predicted_result(
    prob_home_win: float,
    prob_draw: float,
    prob_away_win: float,
) -> str:
    """Return the class with the highest predicted probability."""
    probabilities = {
        "home_win": prob_home_win,
        "draw": prob_draw,
        "away_win": prob_away_win,
    }
    return max(probabilities, key=probabilities.get)


def compute_accuracy(y_true: list[str], y_pred: list[str]) -> float:
    """Compute classification accuracy."""
    if not y_true:
        return 0.0

    correct = sum(actual == predicted for actual, predicted in zip(y_true, y_pred))
    return round(correct / len(y_true), 4)


def compute_brier_score_1x2(y_true: list[str], y_prob: list[dict]) -> float:
    """Compute multiclass Brier score for 1X2 probabilities."""
    if not y_true:
        return 0.0

    total_error = 0.0
    for actual, probabilities in zip(y_true, y_prob):
        for result in VALID_RESULTS:
            observed = 1.0 if actual == result else 0.0
            predicted = float(probabilities.get(result, 0.0))
            total_error += (predicted - observed) ** 2

    return round(total_error / len(y_true), 6)


def compute_log_loss_1x2(
    y_true: list[str],
    y_prob: list[dict],
    eps: float = 1e-15,
) -> float:
    """Compute log loss for the probability assigned to the true 1X2 class."""
    if not y_true:
        return 0.0

    total_loss = 0.0
    for actual, probabilities in zip(y_true, y_prob):
        probability = float(probabilities.get(actual, 0.0))
        probability = min(max(probability, eps), 1 - eps)
        total_loss += -math.log(probability)

    return round(total_loss / len(y_true), 6)


def bucket_prediction_confidence(probability: float) -> str:
    """Bucket the maximum predicted class probability."""
    if probability >= 0.70:
        return "very_high"
    if probability >= 0.55:
        return "high"
    if probability >= 0.45:
        return "medium"
    if probability >= 0.35:
        return "low"
    return "very_low"
