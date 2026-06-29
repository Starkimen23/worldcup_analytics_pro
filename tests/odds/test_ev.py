from src.odds.ev import expected_value, settle_profit, should_bet


def test_ev() -> None:
    assert round(expected_value(0.55, 2.10), 3) == 0.155


def test_should_bet_filters() -> None:
    assert should_bet(
        ev=0.10,
        edge_prob=0.03,
        odds=2.0,
        ev_threshold=0.03,
        edge_threshold=0.02,
        min_odds=1.6,
        max_odds=5.0,
    )
    assert not should_bet(
        ev=0.10,
        edge_prob=0.01,
        odds=2.0,
        ev_threshold=0.03,
        edge_threshold=0.02,
        min_odds=1.6,
        max_odds=5.0,
    )


def test_settlement_profit() -> None:
    assert settle_profit(1.0, 2.25, True) == 1.25
    assert settle_profit(1.0, 2.25, False) == -1.0
