"""Opportunity hunter: per-route cross-rate consistency guard, then depth sizing and concurrent plan.

Guard: each non-hub asset's implied IRT/USDT rate must agree with USDTIRT within max_cross_deviation.
Off by default (DiscoveryConfig.max_cross_deviation=None) so existing behaviour is unchanged.
"""
from decimal import Decimal as D

from luna import hunter
from luna.discovery import DiscoveryConfig, DiscoveryResult, PricedRoute, discover
from luna.selection import Candidate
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


def test_default_hunt_includes_three_leg_routes():
    symbols = {"BTCIRT", "BTCUSDT", "USDTIRT"}
    plan = hunt_opportunities(
        {symbol: spec for symbol, spec in markets().items() if symbol in symbols},
        _triangle_books(D("3")), constraints(),
        capital={"IRT": D("10000")}, min_entry={"IRT": D("1")}, max_cross_deviation=None,
    )
    assert plan.routes
    assert all(len(r.markets) == 3 for r in plan.routes)


def test_hunter_prioritizes_both_wallets_then_uses_remaining_budget(monkeypatch):
    def route(name, origin, market, stake, profit):
        amount = D(stake)
        net = D(profit)
        return PricedRoute(name, origin, (), 3, frozenset({market}), amount, amount + net, net, amount)

    priced = (
        route("irt-conflict", "IRT", "shared", "40", "10"),
        route("irt-first", "IRT", "irt-a", "40", "3"),
        route("irt-second", "IRT", "irt-b", "40", "2"),
        route("irt-third", "IRT", "irt-c", "40", "1"),
        route("usdt-first", "USDT", "shared", "5", "1"),
        route("usdt-second", "USDT", "usdt-b", "5", "20"),
    )
    ranked = tuple(Candidate(r.route_id, r.net_profit, r.capacity, r.hop_count, r.markets) for r in priced)

    def fake_discover(markets, books, constraints, config, **kwargs):
        assert config.size_bounds == {"IRT": (D("1"), D("40")), "USDT": (D("1"), D("5"))}
        return DiscoveryResult((), len(priced), priced, (), ranked, (), ())

    monkeypatch.setattr(hunter, "discover", fake_discover)

    def select(usdt_budget):
        return {r.route_id for r in hunt_opportunities(
            {}, {}, {}, capital={"IRT": D("120"), "USDT": D(usdt_budget)},
            min_entry={"IRT": D("1"), "USDT": D("1")},
            max_trade_by_origin={"IRT": D("40"), "USDT": D("5")},
        ).routes}

    assert select("5") == {"irt-conflict", "irt-first", "usdt-second"}
    assert select("10") == {"irt-first", "irt-second", "usdt-first", "usdt-second"}
