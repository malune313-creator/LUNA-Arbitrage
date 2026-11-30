from decimal import Decimal as D

import pytest

from luna.cycle_pricing import MarketSpec
from luna.discovery import DiscoveryConfig, discover
from luna.market_constraints import MarketConstraints
from luna.orderbook import BookStatus, Level, OrderBook

RULE = MarketConstraints(D("0.0001"), D("0.001"), D("0.001"), D("0.01"))

def markets():
    return {
        "BTCIRT": MarketSpec("BTCIRT", "BTC", "IRT", D("0")),
        "BTCUSDT": MarketSpec("BTCUSDT", "BTC", "USDT", D("0")),
        "USDTIRT": MarketSpec("USDTIRT", "USDT", "IRT", D("0")),
        "BTCBNB": MarketSpec("BTCBNB", "BTC", "BNB", D("0")),
        "BNBIRT": MarketSpec("BNBIRT", "BNB", "IRT", D("0")),
    }

def book(symbol, bid, ask, qty=D("100000"), received=1, status=BookStatus.VALID):
    return OrderBook(symbol, (Level(D(bid), qty),), (Level(D(ask), qty),), received, received, status)

def books(**overrides):
    base = {
        "BTCIRT": book("BTCIRT", "99", "100"),        # buy BTC with IRT at 100
        "BTCUSDT": book("BTCUSDT", "1.05", "1.06"),   # sell BTC for USDT at 1.05
        "USDTIRT": book("USDTIRT", "101", "102"),     # sell USDT for IRT at 101
        "BTCBNB": book("BTCBNB", "1", "1.01"),
        "BNBIRT": book("BNBIRT", "1", "1.01"),
    }
    base.update(overrides)
    return base

def constraints():
    return {s: RULE for s in markets()}

def test_profitable_triangle_is_discovered_and_selected():
    result = discover(markets(), books(), constraints())
    routes = {r.route_id: r for r in result.priced}
    selected = [c.route_id for c in result.selected]
    assert result.priced, "a profitable triangle must be priced"
    assert all(r.net_profit > 0 for r in result.priced)
    assert selected, "at least one profitable route must be selected"
    assert all(rid in routes for rid in selected)

def test_intermediate_market_is_not_rejected_by_anchor_policy():
    result = discover(markets(), books(), constraints())
    assert result.policy_rejected_markets == ()

def test_stale_book_rejects_dependent_routes():
    stale = books(USDTIRT=book("USDTIRT", "101", "102", received=1))
    result = discover(markets(), stale, constraints(), now_ms=1_000_000, max_book_age_ms=1_000)
    assert any(x.code == "STALE_ORDERBOOK" for x in result.rejections)
    assert all("USDTIRT" not in r.markets for r in result.priced)

def test_untrusted_book_status_rejects_route():
    bad = books(BTCUSDT=book("BTCUSDT", "1.05", "1.06", status=BookStatus.DESYNCHRONIZED))
    result = discover(markets(), bad, constraints())
    assert any(x.code == "MARKET_UNTRUSTED" for x in result.rejections)
    assert all("BTCUSDT" not in r.markets for r in result.priced)

def test_thin_depth_caps_capacity_and_rejects_large_amount():
    thin = books(BTCIRT=book("BTCIRT", "99", "100", qty=D("5")))
    config = DiscoveryConfig(capital_grid=(D("100"), D("1000")))
    result = discover(markets(), thin, constraints(), config)
    routes = [r for r in result.priced if "BTCIRT" in r.markets]
    assert routes, "small amount must still be feasible"
    assert all(r.capacity == D("100") for r in routes)

def test_unprofitable_market_yields_no_positive_route():
    flat = books(USDTIRT=book("USDTIRT", "99", "100"))
    result = discover(markets(), flat, constraints())
    triangle = "BTCIRT>BTCUSDT>USDTIRT"
    assert not any(r.route_id.startswith(triangle) for r in result.priced)
    assert any(x.code == "NEGATIVE_NET_PROFIT" for x in result.rejections)

def test_missing_constraints_fail_closed():
    partial = {s: RULE for s in markets() if s != "USDTIRT"}
    result = discover(markets(), books(), partial)
    assert all("USDTIRT" not in r.markets for r in result.priced)
    assert any(x.code == "INVALID_ROUTE" for x in result.rejections)

def test_discovery_is_deterministic_under_input_order():
    m = markets()
    reordered = dict(reversed(list(m.items())))
    a = discover(m, books(), constraints())
    b = discover(reordered, books(), constraints())
    assert a == b

def test_now_and_age_must_be_supplied_together():
    with pytest.raises(ValueError):
        discover(markets(), books(), constraints(), now_ms=1)

@pytest.mark.parametrize("kwargs", [
    {"min_legs": 2}, {"max_legs": 6}, {"min_legs": 5, "max_legs": 4},
    {"capital_grid": ()}, {"capital_grid": (D("0"),)}, {"capital_grid": (D("1"), D("1"))}, {"hubs": frozenset()},
    {"origins": frozenset()}, {"origins": frozenset({"BTC"})},
])
def test_config_validation(kwargs):
    with pytest.raises(ValueError):
        DiscoveryConfig(**kwargs)

def test_intermediate_pair_can_complete_a_four_leg_anchor_cycle():
    specs = {
        "BTCIRT": MarketSpec("BTCIRT", "BTC", "IRT", D("0")),
        "BTCETH": MarketSpec("BTCETH", "BTC", "ETH", D("0")),
        "ETHUSDT": MarketSpec("ETHUSDT", "ETH", "USDT", D("0")),
        "USDTIRT": MarketSpec("USDTIRT", "USDT", "IRT", D("0")),
    }

    def ob(symbol, bid, ask):
        return OrderBook(symbol, (Level(D(bid), D("1000")),), (Level(D(ask), D("1000")),), 1000, 1000)

    depth = {
        "BTCIRT": ob("BTCIRT", "99", "100"),
        "BTCETH": ob("BTCETH", "2", "2.1"),
        "ETHUSDT": ob("ETHUSDT", "1.1", "1.2"),
        "USDTIRT": ob("USDTIRT", "101", "102"),
    }
    rules = {symbol: RULE for symbol in specs}
    config = DiscoveryConfig(capital_grid=(D("100"),), origins=frozenset({"IRT"}))
    result = discover(specs, depth, rules, config)

    expected = ("IRT", "BTC", "ETH", "USDT", "IRT")
    assert result.policy_rejected_markets == ()
    assert result.cycles_considered >= 1
    assert any(route.assets == expected and route.net_profit > 0 for route in result.priced)
    assert all(route.origin == "IRT" for route in result.priced)


def test_user_usdt_btc_irt_eth_usdt_route_is_discovered():
    specs = {
        "BTCUSDT": MarketSpec("BTCUSDT", "BTC", "USDT", D("0")),
        "BTCIRT": MarketSpec("BTCIRT", "BTC", "IRT", D("0")),
        "ETHIRT": MarketSpec("ETHIRT", "ETH", "IRT", D("0")),
        "ETHUSDT": MarketSpec("ETHUSDT", "ETH", "USDT", D("0")),
    }

    def ob(symbol, bid, ask):
        return OrderBook(symbol, (Level(D(bid), D("1000")),), (Level(D(ask), D("1000")),), 1000, 1000)

    depth = {
        "BTCUSDT": ob("BTCUSDT", "999", "1000"),
        "BTCIRT": ob("BTCIRT", "100000", "100500"),
        "ETHIRT": ob("ETHIRT", "4900", "5000"),
        "ETHUSDT": ob("ETHUSDT", "51", "52"),
    }
    rules = {symbol: RULE for symbol in specs}
    config = DiscoveryConfig(capital_grid=(D("1000"),), origins=frozenset({"USDT"}))
    result = discover(specs, depth, rules, config)

    expected = ("USDT", "BTC", "IRT", "ETH", "USDT")
    assert any(route.assets == expected and route.net_profit > 0 for route in result.priced)
    assert all(route.origin == "USDT" for route in result.priced)


def test_only_hub_origins_are_selected():
    result = discover(markets(), books(), constraints())
    assert result.selected and all(c.origin in {"IRT", "USDT"} for c in result.selected_cycles)
