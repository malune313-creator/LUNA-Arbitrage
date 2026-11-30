"""Opportunity hunter: per-route cross-rate consistency guard, then depth sizing and concurrent plan.

Guard: each non-hub asset's implied IRT/USDT rate must agree with USDTIRT within max_cross_deviation.
Off by default (DiscoveryConfig.max_cross_deviation=None) so existing behaviour is unchanged.
"""
from decimal import Decimal as D

from luna.discovery import DiscoveryConfig, discover
from luna.hunter import hunt_opportunities
from test_route_sizing import _triangle_books
from test_discovery import constraints, markets


def test_guard_rejects_route_with_inconsistent_cross_rate_when_enabled():
    # The shared fixture's BTC cross-rate is about 7% off USDTIRT: a 5% guard must reject it.
    config = DiscoveryConfig(size_bounds={"IRT": (D("1"), D("10000"))}, max_cross_deviation=D("0.05"))
    result = discover(markets(), _triangle_books(D("3")), constraints(), config)
    assert not [r for r in result.priced if "BTCIRT" in r.markets]
    assert any(x.code == "CROSS_RATE_INCONSISTENT" for x in result.rejections)


def test_guard_is_off_by_default():
    config = DiscoveryConfig(size_bounds={"IRT": (D("1"), D("10000"))})
    result = discover(markets(), _triangle_books(D("3")), constraints(), config)
    assert any("BTCIRT" in r.markets for r in result.priced)


def test_hunter_caps_three_per_origin_and_respects_minimum_entry():
    plan = hunt_opportunities(
        markets(), _triangle_books(D("3")), constraints(),
        min_legs=3,  # gate fixture is a triangle; the leg policy is tested separately
        capital={"IRT": D("10000"), "USDT": D("36.82")},
        min_entry={"IRT": D("1"), "USDT": D("0.001")},
        max_per_origin=3,
        max_cross_deviation=None,
    )
    per = {}
    for r in plan.routes:
        per[r.origin] = per.get(r.origin, 0) + 1
        assert r.best_amount >= (D("1") if r.origin == "IRT" else D("0.001"))
    assert all(v <= 3 for v in per.values())
    assert plan.routes, "fixture must yield at least one route, else the loop above proves nothing"


def test_default_hunt_excludes_three_leg_routes():
    symbols = {"BTCIRT", "BTCUSDT", "USDTIRT"}
    plan = hunt_opportunities(
        {symbol: spec for symbol, spec in markets().items() if symbol in symbols},
        _triangle_books(D("3")), constraints(),
        capital={"IRT": D("10000")}, min_entry={"IRT": D("1")}, max_cross_deviation=None,
    )
    assert not plan.routes
    assert all(len(r.markets) == 4 for r in plan.routes)
