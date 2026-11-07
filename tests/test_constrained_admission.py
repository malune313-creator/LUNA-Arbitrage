from decimal import Decimal
import pytest
from luna.constrained_admission import evaluate_cycle_with_constraints
from luna.cycle_pricing import MarketSpec
from luna.cycles import ArbitrageCycle, ConversionEdge
from luna.liquidity import LiquidityPolicy
from luna.market_constraints import MarketConstraints
from luna.market_data_validation import BookFreshnessPolicy
from luna.orderbook import Level, OrderBook

def setup():
    cycle = ArbitrageCycle((ConversionEdge("IRR", "BTC", "BTCIRT"), ConversionEdge("BTC", "USDT", "BTCUSDT"), ConversionEdge("USDT", "IRR", "USDTIRT")))
    markets = {"BTCIRT": MarketSpec("BTCIRT", "BTC", "IRR", Decimal("0")), "BTCUSDT": MarketSpec("BTCUSDT", "BTC", "USDT", Decimal("0")), "USDTIRT": MarketSpec("USDTIRT", "USDT", "IRR", Decimal("0"))}
    books = {name: OrderBook(name, (Level(Decimal("9"), Decimal("100")),), (Level(Decimal("10"), Decimal("100")),), 9900, 9900) for name in markets}
    rules = {name: MarketConstraints(Decimal("0.01"), Decimal("0.001"), Decimal("0.001"), Decimal("0.01")) for name in markets}
    return cycle, markets, books, rules

def args():
    return {"freshness_policy": BookFreshnessPolicy(500, 1000, 100), "liquidity_policy": LiquidityPolicy(Decimal("1100"), Decimal("0.001")), "now_ms": 10000}

def test_constraints_gate_accepts_explicit_valid_market_rules():
    cycle, markets, books, rules = setup()
    result = evaluate_cycle_with_constraints(cycle, Decimal("10"), markets, books, rules, **args())
    assert len(result.legs) == 3

def test_constraints_gate_rejects_missing_market_metadata():
    cycle, markets, books, rules = setup()
    del rules["BTCUSDT"]
    with pytest.raises(ValueError, match="missing market constraints"):
        evaluate_cycle_with_constraints(cycle, Decimal("10"), markets, books, rules, **args())

def test_constraints_gate_rejects_minimum_notional():
    cycle, markets, books, rules = setup()
    rules["BTCIRT"] = MarketConstraints(Decimal("0.01"), Decimal("0.001"), Decimal("0.001"), Decimal("1000"))
    with pytest.raises(ValueError, match="notional below"):
        evaluate_cycle_with_constraints(cycle, Decimal("10"), markets, books, rules, **args())

def test_constraints_gate_rejects_quantity_step_mismatch():
    cycle, markets, books, rules = setup()
    rules["BTCIRT"] = MarketConstraints(Decimal("0.01"), Decimal("0.1"), Decimal("0.001"), Decimal("0.01"))
    with pytest.raises(ValueError, match="quantity step"):
        evaluate_cycle_with_constraints(cycle, Decimal("10"), markets, books, rules, **args())
