from src.backtesting.metrics import (
    bucket_prediction_confidence,
    compute_accuracy,
    compute_brier_score_1x2,
    compute_log_loss_1x2,
    infer_actual_result,
    infer_predicted_result,
)


def test_infer_actual_result() -> None:
    assert infer_actual_result(2, 1) == "home_win"
    assert infer_actual_result(1, 1) == "draw"
    assert infer_actual_result(0, 1) == "away_win"


def test_infer_predicted_result() -> None:
    assert infer_predicted_result(0.5, 0.2, 0.3) == "home_win"
    assert infer_predicted_result(0.2, 0.5, 0.3) == "draw"
    assert infer_predicted_result(0.2, 0.3, 0.5) == "away_win"


def test_compute_accuracy() -> None:
    assert compute_accuracy(["home_win", "draw"], ["home_win", "away_win"]) == 0.5


def test_compute_brier_score_1x2() -> None:
    score = compute_brier_score_1x2(
        ["home_win"],
        [{"home_win": 0.8, "draw": 0.1, "away_win": 0.1}],
    )

    assert score == 0.06


def test_compute_log_loss_1x2() -> None:
    loss = compute_log_loss_1x2(
        ["home_win"],
        [{"home_win": 0.8, "draw": 0.1, "away_win": 0.1}],
    )

    assert loss > 0


def test_bucket_prediction_confidence() -> None:
    assert bucket_prediction_confidence(0.70) == "very_high"
    assert bucket_prediction_confidence(0.55) == "high"
    assert bucket_prediction_confidence(0.45) == "medium"
    assert bucket_prediction_confidence(0.35) == "low"
    assert bucket_prediction_confidence(0.20) == "very_low"
