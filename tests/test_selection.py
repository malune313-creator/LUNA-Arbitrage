from decimal import Decimal

import pytest

from luna.selection import Candidate, rank, select_non_overlapping

def c(route, profit, cap="100", hops=3, markets=("A", "B")):
    return Candidate(route, Decimal(profit), Decimal(cap), hops, frozenset(markets))

def test_rank_excludes_non_positive_profit():
    ranked = rank([c("r1", "0"), c("r2", "-1"), c("r3", "1")])
    assert [x.route_id for x in ranked] == ["r3"]

def test_rank_is_lexicographic_profit_capacity_hops_route():
    ranked = rank([
        c("b", "5", cap="10"),
        c("a", "5", cap="20"),
        c("z", "5", cap="20", hops=4),
        c("y", "5", cap="20", hops=3),
        c("x", "9", cap="1"),
    ])
    assert [x.route_id for x in ranked] == ["x", "a", "y", "z", "b"]

def test_ranking_is_deterministic_regardless_of_input_order():
    items = [c("a", "2"), c("b", "2"), c("c", "3")]
    assert rank(items) == rank(list(reversed(items)))

def test_non_overlapping_selection_skips_shared_markets():
    ranked = rank([c("r1", "3", markets=("A", "B")), c("r2", "2", markets=("B", "C")), c("r3", "1", markets=("D", "E"))])
    assert [x.route_id for x in select_non_overlapping(ranked)] == ["r1", "r3"]

def test_candidate_validation():
    with pytest.raises(ValueError):
        Candidate("", Decimal("1"), Decimal("1"), 3, frozenset({"A"}))
    with pytest.raises(ValueError):
        Candidate("r", Decimal("1"), Decimal("-1"), 3, frozenset({"A"}))
    with pytest.raises(ValueError):
        Candidate("r", Decimal("1"), Decimal("1"), 1, frozenset({"A"}))
    with pytest.raises(ValueError):
        Candidate("r", Decimal("NaN"), Decimal("1"), 3, frozenset({"A"}))
