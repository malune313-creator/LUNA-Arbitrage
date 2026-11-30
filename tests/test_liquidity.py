from decimal import Decimal
from luna.liquidity import LiquidityPolicy, validate_liquidity
from luna.orderbook import Level, OrderBook

def book(symbol, bid="99", ask="101", qty="5"):
    return OrderBook(symbol, (Level(Decimal(bid), Decimal(qty)),), (Level(Decimal(ask), Decimal(qty)),), 1000, 1000)

def test_liquidity_accepts_spread_and_depth_within_policy():
    result = validate_liquidity({"X": book("X")}, LiquidityPolicy(Decimal("250"), Decimal("5")))
    assert result.accepted
    assert result.markets[0].visible_bid_base_quantity == Decimal("5")

def test_liquidity_rejects_wide_spread():
    result = validate_liquidity({"X": book("X", "90", "110")}, LiquidityPolicy(Decimal("500"), Decimal("1")))
    assert "X:spread_limit_exceeded" in result.reasons

def test_liquidity_rejects_insufficient_side_depth():
    result = validate_liquidity({"X": book("X", qty="0.5")}, LiquidityPolicy(Decimal("250"), Decimal("1")))
    assert "X:insufficient_visible_bid_depth" in result.reasons
    assert "X:insufficient_visible_ask_depth" in result.reasons

def test_empty_books_rejected():
    assert not validate_liquidity({}, LiquidityPolicy(Decimal("100"), Decimal("1"))).accepted
