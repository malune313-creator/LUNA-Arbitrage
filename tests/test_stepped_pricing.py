from decimal import Decimal as D
import pytest
from luna.cycle_pricing import MarketSpec
from luna.cycles import ArbitrageCycle, ConversionEdge
from luna.market_constraints import MarketConstraints
from luna.orderbook import Level, OrderBook
from luna.stepped_pricing import price_cycle_stepped

def fixture(usdt_bid=D("100.5"), fee=D("0.0005")):
    cycle = ArbitrageCycle((ConversionEdge("IRT", "BTC", "BTCIRT"), ConversionEdge("BTC", "USDT", "BTCUSDT"), ConversionEdge("USDT", "IRT", "USDTIRT")))
    markets = {"BTCIRT": MarketSpec("BTCIRT", "BTC", "IRT", fee), "BTCUSDT": MarketSpec("BTCUSDT", "BTC", "USDT", fee), "USDTIRT": MarketSpec("USDTIRT", "USDT", "IRT", fee)}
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
    assert res.quote.start_asset == "IRT"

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


def test_reference_cycle_deducts_fees_from_each_received_asset():
    _, _, books, rules = fixture()
    cycle = ArbitrageCycle((
        ConversionEdge("USDT", "BTC", "BTCUSDT"),
        ConversionEdge("BTC", "IRT", "BTCIRT"),
        ConversionEdge("IRT", "USDT", "USDTIRT"),
    ))
    markets = {
        "BTCUSDT": MarketSpec("BTCUSDT", "BTC", "USDT", D("0.0013")),
        "BTCIRT": MarketSpec("BTCIRT", "BTC", "IRT", D("0.0025")),
        "USDTIRT": MarketSpec("USDTIRT", "USDT", "IRT", D("0.0025")),
    }
    result = price_cycle_stepped(cycle, D("10"), markets, books, rules)
    buy_btc, sell_btc, buy_usdt = result.quote.legs
    assert (buy_btc.output_asset, sell_btc.output_asset, buy_usdt.output_asset) == ("BTC", "IRT", "USDT")
    for leg in result.quote.legs:
        assert leg.fee_amount == leg.gross_output * markets[leg.market].fee_rate
        assert leg.net_output == leg.gross_output - leg.fee_amount
    assert sell_btc.input_amount == D("9.976")
    assert result.residuals["BTC"] == buy_btc.net_output - sell_btc.input_amount == D("0.0000143")
    assert buy_usdt.input_amount == sell_btc.net_output
    assert result.quote.final_amount == buy_usdt.net_output
