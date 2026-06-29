from src.odds.no_vig import multiplicative_no_vig, power_no_vig, shin_no_vig


def test_no_vig_sum() -> None:
    odds = (2.0, 3.4, 4.2)

    for result in (
        multiplicative_no_vig(odds),
        shin_no_vig(odds),
        power_no_vig(odds),
    ):
        assert abs(sum(result.probabilities) - 1.0) <= 1e-8
        assert all(probability >= 0 for probability in result.probabilities)


def test_invalid_odds_raise() -> None:
    try:
        multiplicative_no_vig((1.0, 3.0, 4.0))
    except ValueError as error:
        assert "greater than 1.0" in str(error)
    else:
        raise AssertionError("Expected invalid odds to raise ValueError")
