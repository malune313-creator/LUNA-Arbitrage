"""Depth-sized entry: each route is sized to what the order book can pass, within a capital cap.
Concurrency planner: at most K non-overlapping routes, each origin within its own capital.
"""
from decimal import Decimal as D

import pytest

from luna.discovery import DiscoveryConfig, discover, plan_concurrent
from luna.route_sizing import size_route
from luna.cycles import ArbitrageCycle, ConversionEdge
from luna.stepped_pricing import price_cycle_stepped
from test_discovery import RULE, constraints, markets, book


def _triangle_books(qty):
    return {
        "BTCIRT": book("BTCIRT", "99", "100", qty=qty),
        "BTCUSDT": book("BTCUSDT", "1.05", "1.06", qty=qty),
        "USDTIRT": book("USDTIRT", "101", "102", qty=qty),
        "BTCBNB": book("BTCBNB", "1", "1.01", qty=qty),
        "BNBIRT": book("BNBIRT", "1", "1.01", qty=qty),
    }


IRT_CYCLE = ArbitrageCycle((
    ConversionEdge("IRT", "BTC", "BTCIRT"),
    ConversionEdge("BTC", "USDT", "BTCUSDT"),
    ConversionEdge("USDT", "IRT", "USDTIRT"),
))


def test_size_route_capacity_is_the_depth_limit():
    # Binding leg is USDT: 3 USDT sold at 101 needs ~2.857 BTC bought at 100 IRT, i.e. ~286 IRT.
    sized = size_route(IRT_CYCLE, D("1"), D("10000"), markets(), _triangle_books(D("3")), constraints())
    assert sized is not None
    assert D("280") <= sized.capacity <= D("290")
    assert sized.best_amount <= sized.capacity
    assert sized.net_profit > 0


def test_size_route_rejects_capacity_beyond_depth():
    sized = size_route(IRT_CYCLE, D("1"), D("10000"), markets(), _triangle_books(D("3")), constraints())
    with pytest.raises(ValueError, match="insufficient"):
        price_cycle_stepped(IRT_CYCLE, sized.capacity * D("1.05"), markets(), _triangle_books(D("3")), constraints(), accounting_asset="IRT")


def test_size_route_returns_none_when_no_size_is_profitable():
    flat = {
        "BTCIRT": book("BTCIRT", "99", "100", qty=D("3")),      # buy BTC at 100 IRT
        "BTCUSDT": book("BTCUSDT", "0.99", "1", qty=D("3")),    # sell BTC at 0.99 USDT
        "USDTIRT": book("USDTIRT", "100", "101", qty=D("3")),   # sell USDT at 100 IRT: 0.99 round trip
        "BTCBNB": book("BTCBNB", "1", "1.01", qty=D("3")),
        "BNBIRT": book("BNBIRT", "1", "1.01", qty=D("3")),
    }
    assert size_route(IRT_CYCLE, D("1"), D("10000"), markets(), flat, constraints()) is None


def test_discovery_with_size_bounds_reports_depth_capacity_not_grid():
    config = DiscoveryConfig(size_bounds={"IRT": (D("1"), D("10000"))})
    result = discover(markets(), _triangle_books(D("3")), constraints(), config)
    irt = [r for r in result.priced if r.origin == "IRT" and r.markets == frozenset({"BTCIRT", "BTCUSDT", "USDTIRT"})]
    assert irt, "a sized IRT-origin triangle must be priced"
    for r in irt:
        assert D("280") <= r.capacity <= D("290")
        assert r.best_amount <= r.capacity


def test_plan_concurrent_caps_count_and_respects_origin_capital():
    config = DiscoveryConfig(size_bounds={"IRT": (D("1"), D("10000"))})
    result = discover(markets(), _triangle_books(D("3")), constraints(), config)
    plan = plan_concurrent(result, capital={"IRT": D("1000")}, max_concurrent=1)
    assert len(plan) <= 1
    total = sum(r.best_amount for r in plan)
    assert total <= D("1000")
