from decimal import Decimal as D

import pytest

from luna.break_even import break_even_fee, net_profit_at_fee
from luna.cycles import ArbitrageCycle, ConversionEdge
from luna.cycle_pricing import MarketSpec
from luna.market_constraints import MarketConstraints
from luna.orderbook import Level, OrderBook

RULE = MarketConstraints(D("0.0001"), D("0.001"), D("0.001"), D("0.01"))

def triangle(sell_bid="1.05", buy_ask="100", usdt_bid="101"):
    cycle = ArbitrageCycle((
        ConversionEdge("IRT", "BTC", "BTCIRT"),
        ConversionEdge("BTC", "USDT", "BTCUSDT"),
        ConversionEdge("USDT", "IRT", "USDTIRT"),
    ))
    markets = {
        "BTCIRT": MarketSpec("BTCIRT", "BTC", "IRT", D("0")),
        "BTCUSDT": MarketSpec("BTCUSDT", "BTC", "USDT", D("0")),
        "USDTIRT": MarketSpec("USDTIRT", "USDT", "IRT", D("0")),
    }
    big = D("100000")
    books = {
        "BTCIRT": OrderBook("BTCIRT", (Level(D("99"), big),), (Level(D(buy_ask), big),), 1, 1),
        "BTCUSDT": OrderBook("BTCUSDT", (Level(D(sell_bid), big),), (Level(D("1.06"), big),), 1, 1),
        "USDTIRT": OrderBook("USDTIRT", (Level(D(usdt_bid), big),), (Level(D(usdt_bid) + D("1"), big),), 1, 1),
    }
    return cycle, markets, books, {m: RULE for m in markets}

def test_break_even_matches_closed_form_for_three_legs():
    cycle, markets, books, rules = triangle()
    amount = D("10000")
    gross_final = amount + net_profit_at_fee(cycle, amount, markets, books, rules, D("0"))
    # Each leg's output is charged, so final = gross * (1 - f)^3 ; break-even when final = amount.
    expected = 1 - (amount / gross_final) ** (D("1") / D("3"))
    got = break_even_fee(cycle, amount, markets, books, rules)
    assert abs(got - expected) < D("0.0005")

def test_net_profit_is_zero_at_break_even_and_negative_above():
    cycle, markets, books, rules = triangle()
    amount = D("10000")
    f = break_even_fee(cycle, amount, markets, books, rules)
    assert net_profit_at_fee(cycle, amount, markets, books, rules, f) >= 0
    assert net_profit_at_fee(cycle, amount, markets, books, rules, f + D("0.001")) < 0

def test_unprofitable_cycle_has_zero_break_even():
    cycle, markets, books, rules = triangle(usdt_bid="95")  # 100 BTC -> 105 USDT -> 9975 IRT < 10000
    assert break_even_fee(cycle, D("10000"), markets, books, rules) == 0

def test_profitable_up_to_cap_returns_cap():
    cycle, markets, books, rules = triangle(usdt_bid="500")
    assert break_even_fee(cycle, D("10000"), markets, books, rules, upper=D("0.1")) == D("0.1")

@pytest.mark.parametrize("kwargs", [{"upper": D("0")}, {"upper": D("1")}, {"iterations": 0}])
def test_invalid_arguments_rejected(kwargs):
    cycle, markets, books, rules = triangle()
    with pytest.raises(ValueError):
        break_even_fee(cycle, D("10000"), markets, books, rules, **kwargs)

def test_fee_rate_bounds():
    cycle, markets, books, rules = triangle()
    with pytest.raises(ValueError):
        net_profit_at_fee(cycle, D("10000"), markets, books, rules, D("1"))
