"""Entry policy: minimum entry per trade, and one trade per origin running at the same time."""
from decimal import Decimal as D

from luna.discovery import DiscoveryConfig, DiscoveryResult, PricedRoute, discover, plan_concurrent
from luna.selection import Candidate
from test_route_sizing import _triangle_books
from test_discovery import constraints, markets


def test_every_priced_route_meets_the_minimum_entry():
    config = DiscoveryConfig(size_bounds={"IRT": (D("50"), D("10000")), "USDT": (D("0.2"), D("36.82"))})
    result = discover(markets(), _triangle_books(D("3")), constraints(), config)
    assert result.priced
    for r in result.priced:
        floor = D("50") if r.origin == "IRT" else D("0.2")
        assert r.best_amount >= floor


def test_one_irt_trade_and_one_usdt_trade_run_at_the_same_time():
    # The shared fixture's cycles all touch BTCIRT and USDTIRT, so disjoint IRT and USDT routes are
    # built directly here: the planner must pick one of each even though the IRT route ranks first.
    irt = PricedRoute("IRT|a", "IRT", ("IRT", "X", "IRT"), 3, frozenset({"XIRT", "XUSDT", "USDTIRT"}),
                      D("1000000"), D("1000100"), D("100"), D("5000000"))
    irt2 = PricedRoute("IRT|b", "IRT", ("IRT", "Y", "IRT"), 3, frozenset({"YIRT", "YUSDT2", "USDT2IRT"}),
                       D("900000"), D("900050"), D("50"), D("5000000"))
    usdt = PricedRoute("USDT|c", "USDT", ("USDT", "Z", "USDT"), 3, frozenset({"ZUSDT", "ZIRT", "IRTUSDT"}),
                       D("0.5"), D("0.5010"), D("0.001"), D("10"))
    ranked = (Candidate("IRT|a", D("100"), D("5000000"), 3, irt.markets),
              Candidate("IRT|b", D("50"), D("5000000"), 3, irt2.markets),
              Candidate("USDT|c", D("0.001"), D("10"), 3, usdt.markets))
    result = DiscoveryResult((), 3, (irt, irt2, usdt), (), ranked, (), (), {})
    plan = plan_concurrent(result, capital={"IRT": D("100000000"), "USDT": D("36.82")}, max_concurrent=2,
                           per_origin_slots={"IRT": 1, "USDT": 1})
    assert [r.route_id for r in plan] == ["IRT|a", "USDT|c"]


def test_best_plan_finds_one_irt_and_one_usdt_when_greedy_takes_the_blocker():
    # Greedy takes the top IRT route, which shares a market with the only USDT route.
    # The exact search over the top candidates must instead pick a disjoint IRT + USDT pair.
    from luna.discovery import plan_best
    top_irt = PricedRoute("IRT|top", "IRT", ("IRT", "X", "IRT"), 3, frozenset({"XIRT", "SHARED"}),
                          D("1000000"), D("1000100"), D("100"), D("5000000"))
    second_irt = PricedRoute("IRT|two", "IRT", ("IRT", "Y", "IRT"), 3, frozenset({"YIRT", "YUSDT"}),
                             D("1000000"), D("1000050"), D("50"), D("5000000"))
    usdt = PricedRoute("USDT|only", "USDT", ("USDT", "Z", "USDT"), 3, frozenset({"SHARED", "ZUSDT"}),
                       D("0.5"), D("0.5010"), D("0.001"), D("10"))
    ranked = (Candidate("IRT|top", D("100"), D("5000000"), 3, top_irt.markets),
              Candidate("IRT|two", D("50"), D("5000000"), 3, second_irt.markets),
              Candidate("USDT|only", D("0.001"), D("10"), 3, usdt.markets))
    result = DiscoveryResult((), 3, (top_irt, second_irt, usdt), (), ranked, (), (), {})
    greedy = plan_concurrent(result, capital={"IRT": D("100000000"), "USDT": D("36.82")}, max_concurrent=2,
                             per_origin_slots={"IRT": 1, "USDT": 1})
    assert [r.origin for r in greedy] == ["IRT"]
    best = plan_best(result, capital={"IRT": D("100000000"), "USDT": D("36.82")}, per_origin_slots={"IRT": 1, "USDT": 1})
    assert sorted(r.route_id for r in best) == ["IRT|two", "USDT|only"]
