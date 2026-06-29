from src.odds.implied_probabilities import implied_probabilities, overround


def test_implied_probabilities() -> None:
    home, draw, away = implied_probabilities((2.0, 3.0, 4.0))

    assert home == 0.5
    assert round(draw, 4) == 0.3333
    assert away == 0.25


def test_overround() -> None:
    assert round(overround((2.0, 3.0, 4.0)), 6) == round(0.5 + 1 / 3 + 0.25, 6)
