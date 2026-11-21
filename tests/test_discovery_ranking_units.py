"""Cross-currency ranking (option A) and origin-restricted enumeration (option B).

Red tests first: they encode the approved behaviour before the implementation.
"""
from decimal import Decimal as D

from luna.cycles import ConversionEdge, find_cycles
from luna.selection import Candidate, merge_by_return, rank


def _c(route_id, net, capacity, hops, markets):
    return Candidate(route_id, D(net), D(capacity), hops, frozenset(markets))


def test_rial_profit_does_not_outrank_usdt_profit_by_raw_number():
    # Option A: 1,500,000 rial (IRT origin, return 1.5%) vs 5 USDT (USDT origin, return ~13.6%).
    irt = _c("IRT|r", "1500000", "100000000", 3, {"A", "B", "C"})
    usdt = _c("USDT|r", "5", "36.82", 3, {"D", "E", "F"})
    per_origin = {"IRT": rank([irt]), "USDT": rank([usdt])}
    returns = {"IRT|r": D("1500000") / D("100000000"), "USDT|r": D("5") / D("36.82")}
    merged = merge_by_return(per_origin, returns)
    assert [c.route_id for c in merged] == ["USDT|r", "IRT|r"]


def test_within_origin_order_stays_net_profit_then_capacity():
    hi = _c("IRT|hi", "900", "100", 3, {"A"})
    lo = _c("IRT|lo", "500", "100", 3, {"B"})
    per_origin = {"IRT": rank([lo, hi])}
    returns = {"IRT|hi": D("0.5"), "IRT|lo": D("0.9")}  # lo has higher return, must not jump ahead
    merged = merge_by_return(per_origin, returns)
    assert [c.route_id for c in merged] == ["IRT|hi", "IRT|lo"]


def test_origin_restricted_enumeration_matches_filtered_full_enumeration():
    e = lambda s, t, m: ConversionEdge(s, t, m)
    edges = [
        e("IRT", "JUP", "JUPIRT"), e("JUP", "USDT", "JUPUSDT"), e("USDT", "IRT", "USDTIRT"),
        e("USDT", "PROVE", "PROVEUSDT"), e("PROVE", "IRT", "PROVEIRT"),
        e("JUP", "PROVE", "JUPPROVE"), e("PROVE", "JUP", "JUPPROVE"),
        e("IRT", "PROVE", "PROVEIRT"), e("USDT", "JUP", "JUPUSDT"),
        e("JUP", "IRT", "JUPIRT"), e("PROVE", "USDT", "PROVEUSDT"),
    ]
    origins = frozenset({"IRT", "USDT"})
    full = find_cycles(edges, min_legs=3, max_legs=4)
    expected = tuple(c for c in full if c.origin in origins)
    restricted = find_cycles(edges, min_legs=3, max_legs=4, starts=origins)
    assert restricted == expected
    assert len(expected) > 0
