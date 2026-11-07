from decimal import Decimal
import pytest
from luna.orderbook import Level, OrderBook
from luna.slippage import ExecutionSide, SlippagePolicy, estimate_slippage, validate_slippage

def book():
    return OrderBook("X", (Level(Decimal("99"), Decimal("2")), Level(Decimal("98"), Decimal("5"))), (Level(Decimal("101"), Decimal("2")), Level(Decimal("103"), Decimal("5"))), 1000, 1000)

def test_buy_slippage_consumes_asks_and_calculates_vwap():
    result = estimate_slippage(book(), ExecutionSide.BUY_BASE, Decimal("3"))
    assert result.vwap == Decimal("305") / Decimal("3")
    assert result.levels_consumed == 2
    assert result.slippage_bps > 0

def test_sell_slippage_consumes_bids():
    result = estimate_slippage(book(), ExecutionSide.SELL_BASE, Decimal("3"))
    assert result.vwap == Decimal("296") / Decimal("3")
    assert result.slippage_bps > 0

def test_rejects_insufficient_depth():
    with pytest.raises(ValueError, match="insufficient order-book depth"):
        estimate_slippage(book(), ExecutionSide.BUY_BASE, Decimal("100"))

def test_policy_rejects_excessive_slippage():
    estimate = estimate_slippage(book(), ExecutionSide.BUY_BASE, Decimal("3"))
    with pytest.raises(ValueError, match="slippage limit"):
        validate_slippage(estimate, SlippagePolicy(Decimal("1")))
