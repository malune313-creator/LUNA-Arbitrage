"""Deterministic ranking and non-overlapping selection of validated candidates.

Ranking is lexicographic (no opaque weights):
  1. net profit (desc)  2. executable capacity (desc)  3. hop count (asc)  4. route_id (asc)
Only candidates with strictly positive net profit enter ranking.

Selection is greedy over the ranking: a candidate is taken only if it shares no
market with an already-taken candidate. This covers shared order-book conflicts.
It does NOT cover capital conflicts across portfolios; that is the Portfolio Controller's job.
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True, slots=True)
class Candidate:
    route_id: str
    net_profit: Decimal
    capacity: Decimal
    hop_count: int
    markets: frozenset[str]

    def __post_init__(self) -> None:
        if not self.route_id:
            raise ValueError("route_id is required")
        if not self.net_profit.is_finite() or not self.capacity.is_finite():
            raise ValueError("net_profit and capacity must be finite")
        if self.capacity < 0:
            raise ValueError("capacity must be non-negative")
        if self.hop_count < 2:
            raise ValueError("a cycle has at least two legs")
        if not self.markets:
            raise ValueError("markets are required")


def rank(candidates: Iterable[Candidate]) -> tuple[Candidate, ...]:
    eligible = [c for c in candidates if c.net_profit > 0]
    return tuple(sorted(eligible, key=lambda c: (-c.net_profit, -c.capacity, c.hop_count, c.route_id)))


def select_non_overlapping(ranked: Iterable[Candidate]) -> tuple[Candidate, ...]:
    chosen: list[Candidate] = []
    used: set[str] = set()
    for candidate in ranked:
        if used.isdisjoint(candidate.markets):
            chosen.append(candidate)
            used |= candidate.markets
    return tuple(chosen)


def merge_by_return(
    ranked_by_origin: Mapping[str, Sequence[Candidate]],
    returns: Mapping[str, Decimal],
) -> tuple[Candidate, ...]:
    """Merge per-origin rankings into one order by unit-free return.

    Net profit is only comparable inside one accounting unit (rial for IRT origins,
    USDT for USDT origins), so each origin keeps its own net-profit order and the
    origins are interleaved by return (net profit / best amount, a ratio).
    Ties: origin name, then route_id. Deterministic.
    """
    heads = {origin: 0 for origin in ranked_by_origin}
    merged: list[Candidate] = []
    while True:
        chosen: tuple[tuple[Decimal, str, str], str] | None = None
        for origin in sorted(ranked_by_origin):
            index = heads[origin]
            candidates = ranked_by_origin[origin]
            if index >= len(candidates):
                continue
            candidate = candidates[index]
            key = (-returns[candidate.route_id], origin, candidate.route_id)
            if chosen is None or key < chosen[0]:
                chosen = (key, origin)
        if chosen is None:
            break
        origin = chosen[1]
        merged.append(ranked_by_origin[origin][heads[origin]])
        heads[origin] += 1
    return tuple(merged)
