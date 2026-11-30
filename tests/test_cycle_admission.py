from decimal import Decimal
import pytest
from luna.cycle_pricing import MarketSpec
from luna.cycles import ArbitrageCycle, ConversionEdge
from luna.liquidity import LiquidityPolicy
from luna.market_data_validation import BookFreshnessPolicy
from luna.orderbook import Level, OrderBook
from luna.cycle_admission import evaluate_cycle

def setup():
    cycle = ArbitrageCycle((ConversionEdge("IRT", "BTC", "BTCIRT"), ConversionEdge("BTC", "USDT", "BTCUSDT"), ConversionEdge("USDT", "IRT", "USDTIRT")))
    markets = {"BTCIRT": MarketSpec("BTCIRT", "BTC", "IRT", Decimal("0.001")), "BTCUSDT": MarketSpec("BTCUSDT", "BTC", "USDT", Decimal("0.001")), "USDTIRT": MarketSpec("USDTIRT", "USDT", "IRT", Decimal("0.001"))}
    books = {name: OrderBook(name, (Level(Decimal("9"), Decimal("100")),), (Level(Decimal("10"), Decimal("100")),), 9900, 9900) for name in markets}
    return cycle, markets, books

def test_admission_runs_both_gates_before_pricing():
    cycle, markets, books = setup()
    quote = evaluate_cycle(cycle, Decimal("10"), markets, books, freshness_policy=BookFreshnessPolicy(500, 1000, 100), liquidity_policy=LiquidityPolicy(Decimal("1100"), Decimal("50")), now_ms=10000)
    assert len(quote.legs) == 3

def test_admission_rejects_liquidity_before_pricing():
    cycle, markets, books = setup()
    books["BTCIRT"] = OrderBook("BTCIRT", (Level(Decimal("1"), Decimal("1")),), (Level(Decimal("10"), Decimal("1")),), 9900, 9900)
    with pytest.raises(ValueError, match="liquidity gate rejected"):
        evaluate_cycle(cycle, Decimal("10"), markets, books, freshness_policy=BookFreshnessPolicy(500, 1000, 100), liquidity_policy=LiquidityPolicy(Decimal("100"), Decimal("10")), now_ms=10000)
