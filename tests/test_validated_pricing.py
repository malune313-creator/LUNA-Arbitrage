from decimal import Decimal
import pytest
from luna.cycle_pricing import MarketSpec
from luna.cycles import ArbitrageCycle, ConversionEdge
from luna.market_data_validation import BookFreshnessPolicy
from luna.orderbook import Level, OrderBook
from luna.validated_pricing import price_cycle_with_freshness

def make_book(symbol, timestamp):
    return OrderBook(symbol, (Level(Decimal("9"), Decimal("100")),), (Level(Decimal("10"), Decimal("100")),), timestamp, timestamp)

def setup():
    cycle = ArbitrageCycle((ConversionEdge("IRR", "BTC", "BTCIRT"), ConversionEdge("BTC", "USDT", "BTCUSDT"), ConversionEdge("USDT", "IRR", "USDTIRT")))
    markets = {"BTCIRT": MarketSpec("BTCIRT", "BTC", "IRR", Decimal("0.001")), "BTCUSDT": MarketSpec("BTCUSDT", "BTC", "USDT", Decimal("0.001")), "USDTIRT": MarketSpec("USDTIRT", "USDT", "IRR", Decimal("0.001"))}
    return cycle, markets, {name: make_book(name, 9900) for name in markets}

def policy():
    return BookFreshnessPolicy(500, 1000, 100)

def test_validated_pricing_accepts_fresh_cycle_books():
    cycle, markets, books = setup()
    result = price_cycle_with_freshness(cycle, Decimal("10"), markets, books, freshness_policy=policy(), now_ms=10000)
    assert len(result.legs) == 3

def test_validated_pricing_rejects_stale_books_before_pricing():
    cycle, markets, books = setup()
    with pytest.raises(ValueError, match="freshness validation"):
        price_cycle_with_freshness(cycle, Decimal("10"), markets, books, freshness_policy=policy(), now_ms=20000)

def test_validated_pricing_rejects_cross_book_skew():
    cycle, markets, books = setup()
    books["USDTIRT"] = make_book("USDTIRT", 9700)
    with pytest.raises(ValueError, match="cross_book_timestamp_skew_exceeded"):
        price_cycle_with_freshness(cycle, Decimal("10"), markets, books, freshness_policy=policy(), now_ms=10000)

def test_validated_pricing_rejects_missing_book_before_pricing():
    cycle, markets, books = setup()
    del books["BTCUSDT"]
    with pytest.raises(ValueError, match="missing order books"):
        price_cycle_with_freshness(cycle, Decimal("10"), markets, books, freshness_policy=policy(), now_ms=10000)
