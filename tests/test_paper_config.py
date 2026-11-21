from decimal import Decimal as D

from luna.paper_config import HUNT_CAPITAL, MIN_ENTRY, PAPER_START_IRT_RIAL, PAPER_START_USDT, TOMAN_PER_RIAL


def test_paper_start_balances_are_ten_million_toman_and_hundred_usdt():
    assert PAPER_START_IRT_RIAL * TOMAN_PER_RIAL == D("10000000")  # toman
    assert PAPER_START_USDT == D("100")


def test_hunt_capital_is_the_paper_balance_and_minimum_entry_is_below_it():
    assert HUNT_CAPITAL == {"IRT": PAPER_START_IRT_RIAL, "USDT": PAPER_START_USDT}
    assert MIN_ENTRY["IRT"] == D("1000000") and MIN_ENTRY["IRT"] * TOMAN_PER_RIAL == D("100000")
    assert all(MIN_ENTRY[k] <= HUNT_CAPITAL[k] for k in HUNT_CAPITAL)
