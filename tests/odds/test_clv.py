from src.odds.clv import clv_decimal, clv_log


def test_clv_positive() -> None:
    assert clv_decimal(2.20, 2.00) > 0
    assert clv_log(2.20, 2.00) > 0
