import pytest

from src.value_analyzer import compute_value_edge, implied_probability_from_decimal_odds


def test_implied_probability_from_decimal_odds() -> None:
    assert implied_probability_from_decimal_odds(2.0) == 0.5


def test_implied_probability_rejects_invalid_odds() -> None:
    with pytest.raises(ValueError):
        implied_probability_from_decimal_odds(1.0)


def test_compute_value_edge_positive_value() -> None:
    result = compute_value_edge(model_probability=0.55, decimal_odds=2.2)

    assert result["implied_probability"] == 0.4545
    assert result["edge"] == 0.0955
    assert result["edge_label"] == "Positive value"


def test_compute_value_edge_negative_value() -> None:
    result = compute_value_edge(model_probability=0.25, decimal_odds=3.0)

    assert result["edge_label"] == "Negative value"
