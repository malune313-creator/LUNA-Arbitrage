from decimal import Decimal as D
import pytest
from luna.cycle_pricing import MarketSpec
from luna.cycles import ArbitrageCycle, ConversionEdge
from luna.market_constraints import MarketConstraints
from luna.orderbook import Level, OrderBook
from luna.stepped_pricing import price_cycle_stepped

def fixture(usdt_bid=D("100.5"), fee=D("0.0005")):
    cycle = ArbitrageCycle((ConversionEdge("IRR", "BTC", "BTCIRT"), ConversionEdge("BTC", "USDT", "BTCUSDT"), ConversionEdge("USDT", "IRR", "USDTIRT")))
    markets = {"BTCIRT": MarketSpec("BTCIRT", "BTC", "IRR", fee), "BTCUSDT": MarketSpec("BTCUSDT", "BTC", "USDT", fee), "USDTIRT": MarketSpec("USDTIRT", "USDT", "IRR", fee)}
    books = {
        "BTCIRT": OrderBook("BTCIRT", (Level(D("99.7777"), D("50")),), (Level(D("100.1234"), D("50")),), 9900, 9900),
        "BTCUSDT": OrderBook("BTCUSDT", (Level(D("1.0007"), D("50")),), (Level(D("1.0011"), D("50")),), 9900, 9900),
        "USDTIRT": OrderBook("USDTIRT", (Level(usdt_bid, D("1000")),), (Level(usdt_bid + D("0.1"), D("1000")),), 9900, 9900),
    }
    rule = MarketConstraints(D("0.0001"), D("0.001"), D("0.001"), D("0.01"))
    return cycle, markets, books, {m: rule for m in markets}

def test_realistic_prices_are_priced_with_step_alignment():
    cycle, markets, books, rules = fixture()
    res = price_cycle_stepped(cycle, D("1000"), markets, books, rules)
    for leg in res.quote.legs:
        if leg.input_asset == "BTC" or leg.market == "BTCUSDT":
            assert leg.input_amount == leg.input_amount.quantize(D("0.001"))
    assert res.quote.start_asset == "IRR"

def test_profitable_cycle_reports_positive_net_and_residuals_are_separate():
    cycle, markets, books, rules = fixture()
    res = price_cycle_stepped(cycle, D("1000"), markets, books, rules)
    assert res.quote.net_profit > 0
    assert res.quote.final_amount == D("1000") + res.quote.net_profit
    assert all(v >= 0 for v in res.residuals.values())

def test_unprofitable_cycle_has_non_positive_profit():
    cycle, markets, books, rules = fixture(usdt_bid=D("95"))
    res = price_cycle_stepped(cycle, D("1000"), markets, books, rules)
    assert res.quote.net_profit < 0

def test_origin_mismatch_is_rejected():
    cycle, markets, books, rules = fixture()
    with pytest.raises(ValueError, match="must equal"):
        price_cycle_stepped(cycle, D("1000"), markets, books, rules, accounting_asset="USDT")

def test_insufficient_depth_is_rejected():
    cycle, markets, books, rules = fixture()
    books["BTCIRT"] = OrderBook("BTCIRT", (Level(D("99.7777"), D("0.1")),), (Level(D("100.1234"), D("0.1")),), 9900, 9900)
    with pytest.raises(ValueError, match="depth"):
        price_cycle_stepped(cycle, D("1000"), markets, books, rules)

def test_below_minimum_quantity_is_rejected():
    cycle, markets, books, rules = fixture()
    rules["BTCIRT"] = MarketConstraints(D("0.0001"), D("0.001"), D("50"), D("0.01"))
    with pytest.raises(ValueError, match="minimum"):
        price_cycle_stepped(cycle, D("1000"), markets, books, rules)

def test_missing_constraints_are_rejected():
    cycle, markets, books, rules = fixture()
    del rules["USDTIRT"]
    with pytest.raises(ValueError, match="missing market metadata"):
        price_cycle_stepped(cycle, D("1000"), markets, books, rules)
