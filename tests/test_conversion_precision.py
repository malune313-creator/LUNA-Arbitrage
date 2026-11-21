"""Decimal precision in buy-side conversion: a fully affordable amount must be fully executable."""
from decimal import Decimal as D

import pytest

from luna.conversion import buy_base_with_quote
from luna.orderbook import Level, OrderBook


def _book(price, qty):
    return OrderBook("USDTIRT", (Level(D("2717000"), D("1")),), (Level(D(price), D(qty)),), 1, 1)


@pytest.mark.parametrize("amount", ["100000", "300000", "500000", "516000", "123456.789"])
def test_affordable_amount_on_partial_level_is_fully_executable_with_zero_residue(amount):
    result = buy_base_with_quote(_book("2717070", "0.19"), D(amount))
    assert result.fully_executable
    assert result.unspent_input == 0


def test_amount_beyond_visible_depth_is_not_fully_executable():
    result = buy_base_with_quote(_book("2717070", "0.19"), D("600000"))
    assert not result.fully_executable
    assert result.unspent_input > 0
