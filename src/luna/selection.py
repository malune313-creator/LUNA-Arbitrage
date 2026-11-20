"""Deterministic ranking and non-overlapping selection of validated candidates.

Ranking is lexicographic (no opaque weights):
  1. net profit (desc)  2. executable capacity (desc)  3. hop count (asc)  4. route_id (asc)
Only candidates with strictly positive net profit enter ranking.

Selection is greedy over the ranking: a candidate is taken only if it shares no
market with an already-taken candidate. This covers shared order-book conflicts.
It does NOT cover capital conflicts across portfolios; that is the Portfolio Controller's job.
"""
from __future__ import annotations

from collections.abc import Iterable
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
