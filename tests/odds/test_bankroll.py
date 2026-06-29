from src.odds.bankroll import kelly_fractional_stake


def test_kelly_positive_when_ev_positive() -> None:
    stake = kelly_fractional_stake(
        model_prob=0.55,
        decimal_odds=2.10,
        bankroll=100.0,
        kelly_fraction=0.25,
        max_stake_pct=0.01,
    )

    assert stake > 0


def test_kelly_zero_when_ev_negative() -> None:
    stake = kelly_fractional_stake(
        model_prob=0.40,
        decimal_odds=2.10,
        bankroll=100.0,
        kelly_fraction=0.25,
        max_stake_pct=0.01,
    )

    assert stake == 0


def test_kelly_cap() -> None:
    stake = kelly_fractional_stake(
        model_prob=0.90,
        decimal_odds=3.00,
        bankroll=100.0,
        kelly_fraction=1.0,
        max_stake_pct=0.01,
    )

    assert stake == 1.0
