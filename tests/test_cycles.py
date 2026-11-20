from itertools import islice

import pytest

from luna.cycles import ArbitrageCycle, ConversionEdge, find_cycles


def edge(a, b, market=None):
    return ConversionEdge(a, b, market or f"{a}-{b}")


def test_finds_triangle_and_deterministic_order():
    edges = [edge("IRR", "BTC"), edge("BTC", "USDT"), edge("USDT", "IRR")]
    forward = find_cycles(edges)
    reverse_input = find_cycles(reversed(edges))
    # One loop, three origin-anchored candidates (IRR, BTC, USDT).
    assert len(forward) == 3
    assert forward == reverse_input
    assert {c.origin for c in forward} == {"IRR", "BTC", "USDT"}


def test_irr_origin_and_usdt_origin_are_distinct_candidates():
    # The four-leg example from the master prompt: IRR -> BTC -> USDT -> DOGE -> IRR.
    edges = [
        edge("IRR", "BTC"), edge("BTC", "USDT"),
        edge("USDT", "DOGE"), edge("DOGE", "IRR"),
    ]
    origins = {c.origin: c for c in find_cycles(edges)}
    assert "IRR" in origins and "USDT" in origins
    assert origins["IRR"].assets == ("IRR", "BTC", "USDT", "DOGE", "IRR")
    assert origins["IRR"].route_id != origins["USDT"].route_id


def test_finds_three_four_and_five_leg_cycles():
    edges = [
        edge("A", "B"), edge("B", "C"), edge("C", "A"),
        edge("C", "D"), edge("D", "A"),
        edge("D", "E"), edge("E", "A"),
    ]
    cycles = find_cycles(edges)
    assert {len(c.edges) for c in cycles} == {3, 4, 5}


def test_six_leg_cycle_is_not_discovered():
    edges = [edge(str(i), str(i + 1)) for i in range(5)] + [edge("5", "0")]
    assert find_cycles(edges) == ()


def test_rejects_invalid_limits():
    with pytest.raises(ValueError):
        find_cycles([], max_legs=6)
    with pytest.raises(ValueError):
        find_cycles([], min_legs=2)


def test_cycle_rejects_repeated_intermediate_asset():
    with pytest.raises(ValueError):
        ArbitrageCycle((edge("A", "B"), edge("B", "C"), edge("C", "B"), edge("B", "A")))


def test_both_directions_are_found_when_edges_exist():
    edges = [
        edge("A", "B"), edge("B", "C"), edge("C", "A"),
        edge("A", "C"), edge("C", "B"), edge("B", "A"),
    ]
    cycles = find_cycles(edges)
    # Same loops, one candidate per origin: 2 loops x 3 anchors = 6 routes.
    assert len(cycles) == 6
    assert {c.origin for c in cycles} == {"A", "B", "C"}
