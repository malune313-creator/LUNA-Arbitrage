"""Opportunity hunter: best routes per snapshot, bounded per origin and by capital.

Pipeline: discovery over the configured origins -> cross-rate guard -> depth sizing within
[min_entry, capital] per origin -> concurrent plan with at most max_per_origin trades per origin.
Deterministic, paper-only. No profit claim: results are per snapshot.
"""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Mapping

from luna.cycle_pricing import MarketSpec
from luna.discovery import DiscoveryConfig, DiscoveryResult, PricedRoute, discover, plan_best
from luna.market_constraints import MarketConstraints
from luna.market_policy import DEFAULT_HUBS
from luna.orderbook import OrderBook


@dataclass(frozen=True, slots=True)
class HuntPlan:
    routes: tuple[PricedRoute, ...]
    diagnostics: Mapping[str, int]
    discovery: DiscoveryResult


def hunt_opportunities(
    markets: Mapping[str, MarketSpec],
    books: Mapping[str, OrderBook],
    constraints: Mapping[str, MarketConstraints],
    *,
    capital: Mapping[str, Decimal],
    min_entry: Mapping[str, Decimal],
    max_per_origin: int = 2,
    max_trade_by_origin: Mapping[str, Decimal] | None = None,
    max_cross_deviation: Decimal | None = Decimal("0.05"),
    max_spread: Decimal | None = None,
    sizing_points: int = 32,
    pool: int = 60,
    now_ms: int | None = None,
    max_book_age_ms: int | None = None,
    min_legs: int = 3,
) -> HuntPlan:
    if max_per_origin < 1:
        raise ValueError("max_per_origin must be at least 1")
    origins = frozenset(capital)
    if not origins or not origins <= DEFAULT_HUBS:
        raise ValueError("capital must name one or both of the hubs IRT and USDT")
    if set(min_entry) != set(capital):
        raise ValueError("min_entry and capital must name the same origins")
    trade_caps = capital if max_trade_by_origin is None else max_trade_by_origin
    if set(trade_caps) != set(capital):
        raise ValueError("trade caps and capital must name the same origins")
    size_bounds = {origin: (min_entry[origin], min(capital[origin], trade_caps[origin])) for origin in origins}
    for origin, (lo, hi) in size_bounds.items():
        if not (Decimal("0") < lo <= hi):
            raise ValueError(f"{origin}: require 0 < min_entry <= trade size ceiling")
    config = DiscoveryConfig(
        min_legs=min_legs,
        max_legs=5,
        allow_cross_pairs=True,
        origins=origins,
        size_bounds=size_bounds,
        sizing_points=sizing_points,
        max_cross_deviation=max_cross_deviation,
        max_spread=max_spread,
    )
    result = discover(markets, books, constraints, config, now_ms=now_ms, max_book_age_ms=max_book_age_ms)
    routes = plan_best(result, capital, per_origin_slots={o: max_per_origin for o in origins}, pool=pool)
    return HuntPlan(routes, dict(result.diagnostics), result)
