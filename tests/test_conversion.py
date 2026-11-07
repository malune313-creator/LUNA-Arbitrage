from decimal import Decimal

import pytest

from luna.conversion import buy_base_with_quote, sell_base_for_quote
from luna.orderbook import Level, OrderBook


def make_book():
    return OrderBook(
        symbol="BTCIRT",
        bids=(Level(Decimal("99"), Decimal("1")), Level(Decimal("98"), Decimal("2"))),
        asks=(Level(Decimal("100"), Decimal("1")), Level(Decimal("101"), Decimal("2"))),
        exchange_timestamp_ms=1000,
        received_timestamp_ms=1001,
    )


def test_buy_base_consumes_best_asks_first():
    result = buy_base_with_quote(make_book(), Decimal("150"))
    assert result.gross_output == Decimal("1.495049504950495049504950495")
    assert result.fully_executable
    assert result.levels_consumed == 2
    assert result.unspent_input == 0


def test_buy_base_reports_insufficient_depth():
    result = buy_base_with_quote(make_book(), Decimal("1000"))
    assert not result.fully_executable
    assert result.unspent_input > 0


def test_sell_base_consumes_best_bids_first():
    result = sell_base_for_quote(make_book(), Decimal("2"))
    assert result.gross_output == Decimal("197")
    assert result.fully_executable
    assert result.levels_consumed == 2


def test_invalid_amount_rejected():
    with pytest.raises(ValueError):
        buy_base_with_quote(make_book(), Decimal("0"))


def test_crossed_book_rejected():
    with pytest.raises(ValueError):
        OrderBook(
            symbol="BAD",
            bids=(Level(Decimal("101"), Decimal("1")),),
            asks=(Level(Decimal("100"), Decimal("1")),),
            exchange_timestamp_ms=1000,
            received_timestamp_ms=1000,
        )
