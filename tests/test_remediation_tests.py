"""R-5: gaps the review found. Quarantine release, residual values, mid-apply atomicity, plan_best vs brute force."""
import random
from decimal import Decimal as D
from itertools import combinations

import pytest

from luna.data_quality import CrossRateMonitor, HISTORY_CAP
from luna.discovery import DiscoveryResult, PricedRoute, plan_best
from luna.market_constraints import MarketConstraints
from luna.paper_ledger import PaperLedger
from luna.selection import Candidate
from luna.stepped_pricing import price_cycle_stepped
from test_discovery import books, constraints, markets
from test_route_sizing import IRT_CYCLE


def _route(origin, amount, net, rid, mkts):
    return PricedRoute(rid, origin, (origin, "X", origin), 3, frozenset(mkts),
                       D(amount), D(amount) + D(net), D(net), D(amount) * D("2"))


def test_quarantine_is_released_after_recovery():
    mon = CrossRateMonitor()
    mon.history = {"BTC": [D("0.2")] * 3}
    assert mon.quarantined(D("0.05"), 3) == frozenset({"BTC"})
    mon.history["BTC"] += [D("0.001")] * 3
    assert mon.quarantined(D("0.05"), 3) == frozenset()


def test_quarantine_needs_consecutive_deviations_not_a_single_one():
    mon = CrossRateMonitor()
    mon.history = {"BTC": [D("0.2"), D("0.001"), D("0.2")]}
    assert mon.quarantined(D("0.05"), 3) == frozenset()


def test_residual_is_the_exact_unspent_quote_on_a_step_dust_leg():
    c = dict(constraints())
    c["BTCIRT"] = MarketConstraints(D("0.0001"), D("0.3"), D("0.001"), D("0.01"))
    quote = price_cycle_stepped(IRT_CYCLE, D("1000"), markets(), books(), c, accounting_asset="IRT")
    # Buy 10 BTC at 100 IRT; floor to the 0.3 step gives 9.9 BTC costing 990 IRT; 10 IRT is residual.
    assert quote.residuals["IRT"] == D("10")
    assert quote.quote.legs[0].gross_output == D("9.9")


def test_plan_apply_failure_midway_leaves_ledger_unchanged():
    led = PaperLedger.fresh()
    good = _route("IRT", "1000", "9", "IRT|good", ["A", "B"])
    bad = _route("IRT", "1000", "-1500", "IRT|bad", ["C", "D"])  # loss beyond the stake
    before = (led.balance("IRT"), led.realized("IRT"), len(led.trades))
    with pytest.raises(ValueError, match="below the stake"):
        led.apply_plan([good, bad], ts=1)
    assert (led.balance("IRT"), led.realized("IRT"), len(led.trades)) == before


def _key(routes):
    return (len({r.origin for r in routes}), len(routes), sum((r.net_profit / r.best_amount for r in routes), D("0")))


def _brute(routes, capital, slots):
    best = ()
    best_key = (D("0"), D("0"), D("0"))
    n = len(routes)
    for size in range(0, n + 1):
        for combo in combinations(routes, size):
            ok = True
            for origin in {r.origin for r in combo}:
                mine = [r for r in combo if r.origin == origin]
                if len(mine) > slots[origin] or sum(r.best_amount for r in mine) > capital[origin]:
                    ok = False
                    break
            if not ok:
                continue
            mk = [m for r in combo for m in r.markets]
            if len(mk) != len(set(mk)):
                continue
            k = _key(combo)
            if (D(k[0]), D(k[1]), k[2]) > best_key:
                best, best_key = combo, (D(k[0]), D(k[1]), k[2])
    return best_key


def _result(routes):
    ranked = tuple(Candidate(r.route_id, r.net_profit, r.capacity, r.hop_count, r.markets)
                   for r in sorted(routes, key=lambda r: -r.net_profit))
    return DiscoveryResult((), 0, tuple(routes), (), ranked, (), (), {})


@pytest.mark.parametrize("seed", range(40))
def test_plan_best_matches_brute_force_on_small_instances(seed):
    rng = random.Random(seed)
    symbols = [f"M{i}" for i in range(5)]
    routes = []
    for i in range(rng.randint(2, 6)):
        origin = rng.choice(["IRT", "USDT"])
        mkts = rng.sample(symbols, 2)
        amount = D(rng.randint(1, 20))
        net = D(rng.randint(1, 30)) / D(10)
        routes.append(_route(origin, str(amount), str(net), f"{origin}|r{i}", mkts))
    capital = {"IRT": D(rng.randint(5, 40)), "USDT": D(rng.randint(5, 40))}
    slots = {"IRT": rng.randint(1, 3), "USDT": rng.randint(1, 3)}
    plan = plan_best(_result(routes), capital, per_origin_slots=slots, pool=len(routes))
    got = _key(plan)
    want = _brute(routes, capital, slots)
    assert (D(got[0]), D(got[1]), got[2]) == want
