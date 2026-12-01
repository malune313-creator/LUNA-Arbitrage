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

def test_policy_rejects_intermediate_market_and_routes_avoid_it():
    result = discover(markets(), books(), constraints())
    assert result.policy_rejected_markets == ("BTCBNB",)  # BNBIRT is hub-quoted (IRT), so permitted
    for r in result.priced:
        assert "BTCBNB" not in r.markets and "BNBIRT" not in r.markets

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
    assert any(x.code == "MISSING_MARKET_RULES" and x.detail == "USDTIRT" for x in result.rejections)


def test_listed_cycle_stays_visible_when_a_book_is_missing():
    partial = books()
    del partial["USDTIRT"]
    result = discover(markets(), partial, constraints())
    restored = discover(markets(), books(), constraints())
    assert result.cycles_considered == restored.cycles_considered
    blocked = {r.route_id for r in result.rejections if r.code == "MISSING_ORDERBOOK" and r.detail == "USDTIRT"}
    assert blocked
    assert any(route.route_id in blocked for route in restored.priced)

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

def test_only_hub_origins_are_selected():
    result = discover(markets(), books(), constraints())
    assert result.selected and all(c.origin in {"IRT", "USDT"} for c in result.selected_cycles)
