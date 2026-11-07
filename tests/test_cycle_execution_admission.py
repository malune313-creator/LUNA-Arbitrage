from decimal import Decimal
import pytest
from luna.cycle_execution_admission import evaluate_cycle_for_paper_execution
from luna.cycle_pricing import MarketSpec
from luna.cycles import ArbitrageCycle, ConversionEdge
from luna.liquidity import LiquidityPolicy
from luna.market_constraints import MarketConstraints
from luna.market_data_validation import BookFreshnessPolicy
from luna.orderbook import Level, OrderBook
from luna.slippage import SlippagePolicy

def setup():
    cycle = ArbitrageCycle((ConversionEdge("IRR", "BTC", "BTCIRT"), ConversionEdge("BTC", "USDT", "BTCUSDT"), ConversionEdge("USDT", "IRR", "USDTIRT")))
    markets = {"BTCIRT": MarketSpec("BTCIRT", "BTC", "IRR", Decimal("0")), "BTCUSDT": MarketSpec("BTCUSDT", "BTC", "USDT", Decimal("0")), "USDTIRT": MarketSpec("USDTIRT", "USDT", "IRR", Decimal("0"))}
    books = {name: OrderBook(name, (Level(Decimal("9"), Decimal("100")),), (Level(Decimal("10"), Decimal("100")),), 9900, 9900) for name in markets}
    rules = {name: MarketConstraints(Decimal("0.01"), Decimal("0.001"), Decimal("0.001"), Decimal("0.01")) for name in markets}
    return cycle, markets, books, rules

def policies(limit="2000"):
    return {"freshness_policy": BookFreshnessPolicy(500, 1000, 100), "liquidity_policy": LiquidityPolicy(Decimal("3000"), Decimal("0.001")), "slippage_policy": SlippagePolicy(Decimal(limit)), "now_ms": 10000}

def test_paper_admission_accepts_cycle_within_slippage_policy():
    cycle, markets, books, rules = setup()
    result = evaluate_cycle_for_paper_execution(cycle, Decimal("10"), markets, books, rules, **policies())
    assert len(result.legs) == 3

def test_paper_admission_rejects_excessive_leg_slippage():
    cycle, markets, books, rules = setup()
    books["BTCIRT"] = OrderBook("BTCIRT", (Level(Decimal("9"), Decimal("100")),), (Level(Decimal("12"), Decimal("100")),), 9900, 9900)
    with pytest.raises(ValueError, match="slippage limit exceeded"):
        evaluate_cycle_for_paper_execution(cycle, Decimal("12"), markets, books, rules, **policies("1"))
