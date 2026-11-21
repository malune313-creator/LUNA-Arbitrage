"""Depth-sized entry: find the amount a cycle can pass on the visible order book.

Deterministic and paper-only. Pricing is the existing depth-aware stepped pricer, so
legs are floored to quantity steps and residuals are never profit.

- capacity: the largest amount that is depth-feasible (bisection between the largest
  feasible grid point and the next grid point). Depth only worsens prices as size grows,
  so feasibility is monotone above the grid's feasible region.
- best_amount: the amount with the highest net profit among grid points and capacity.
"""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Mapping

from luna.cycle_pricing import CycleQuote, MarketSpec
from luna.cycles import ArbitrageCycle
from luna.market_constraints import MarketConstraints
from luna.orderbook import OrderBook
from luna.stepped_pricing import price_cycle_stepped

ZERO = Decimal("0")
ONE = Decimal("1")


@dataclass(frozen=True, slots=True)
class SizedRoute:
    best_amount: Decimal
    net_profit: Decimal
    capacity: Decimal
    quote: CycleQuote


def _quote(cycle, amount, markets, books, constraints) -> CycleQuote | None:
    try:
        return price_cycle_stepped(cycle, amount, markets, books, constraints, accounting_asset=cycle.origin).quote
    except ValueError:
        return None


def top_of_book_product(cycle: ArbitrageCycle, markets: Mapping[str, MarketSpec], books: Mapping[str, OrderBook]) -> Decimal | None:
    """Best-price product after fees. Depth, steps and minimums only worsen it, so a value
    at or below 1 proves that no size can be profitable (lossless pre-filter)."""
    product = ONE
    for edge in cycle.edges:
        market = markets.get(edge.market)
        book = books.get(edge.market)
        if market is None or book is None or not book.asks or not book.bids:
            return None
        if edge.source_asset == market.quote_asset and edge.target_asset == market.base_asset:
            rate = ONE / book.asks[0].price
        elif edge.source_asset == market.base_asset and edge.target_asset == market.quote_asset:
            rate = book.bids[0].price
        else:
            return None
        product *= rate * (ONE - market.fee_rate)
    return product


def size_route(
    cycle: ArbitrageCycle,
    lo: Decimal,
    hi: Decimal,
    markets: Mapping[str, MarketSpec],
    books: Mapping[str, OrderBook],
    constraints: Mapping[str, MarketConstraints],
    *,
    points: int = 32,
    bisections: int = 40,
) -> SizedRoute | None:
    if not (lo.is_finite() and hi.is_finite() and ZERO < lo <= hi):
        raise ValueError("size bounds must be finite with 0 < lo <= hi")
    if points < 2:
        raise ValueError("points must be at least 2")
    ratio = float(hi / lo) ** (1.0 / (points - 1))
    grid = sorted({lo * Decimal(repr(ratio ** i)) for i in range(points)} | {lo, hi})
    feasible = []
    for amount in grid:
        quote = _quote(cycle, amount, markets, books, constraints)
        if quote is not None:
            feasible.append((amount, quote))
    if not feasible:
        return None
    best_amount, best_quote = max(feasible, key=lambda t: (t[1].net_profit, -t[0]))
    top = max(amount for amount, _ in feasible)
    capacity = top
    index = grid.index(top)
    if index + 1 < len(grid):
        ok, bad = top, grid[index + 1]
        for _ in range(bisections):
            mid = (ok + bad) / 2
            if _quote(cycle, mid, markets, books, constraints) is not None:
                ok = mid
            else:
                bad = mid
        capacity = ok
        at_capacity = _quote(cycle, capacity, markets, books, constraints)
        if at_capacity is not None and at_capacity.net_profit > best_quote.net_profit:
            best_amount, best_quote = capacity, at_capacity
    if best_quote.net_profit <= ZERO:
        return None
    return SizedRoute(best_amount, best_quote.net_profit, capacity, best_quote)


HUB_ASSETS = ("IRT", "USDT")


def _mid(book: OrderBook) -> Decimal | None:
    if not book.bids or not book.asks:
        return None
    return (book.bids[0].price + book.asks[0].price) / Decimal(2)


def cross_rate_check(
    cycle: ArbitrageCycle,
    markets: Mapping[str, MarketSpec],
    books: Mapping[str, OrderBook],
    max_deviation: Decimal,
) -> str | None:
    """Route-level consistency guard (fail closed, no history needed).

    For each non-hub asset in the cycle, the implied IRT/USDT rate (X/IRT mid over X/USDT mid)
    must agree with the USDTIRT mid within max_deviation. Returns a reason code or None.
    """
    pairs: dict[str, dict[str, str]] = {}
    for edge in cycle.edges:
        spec = markets.get(edge.market)
        if spec is None:
            return f"CROSS_RATE_UNCONFIRMED:{edge.market}"
        if spec.base_asset not in HUB_ASSETS and spec.quote_asset in HUB_ASSETS:
            pairs.setdefault(spec.base_asset, {})[spec.quote_asset] = spec.symbol
    ref_book = books.get("USDTIRT")
    ref = _mid(ref_book) if ref_book is not None else None
    if ref is None or ref <= 0:
        return "CROSS_RATE_UNCONFIRMED:USDTIRT"
    for asset in sorted(pairs):
        legs = pairs[asset]
        if set(legs) != {"IRT", "USDT"}:
            return f"CROSS_RATE_UNCONFIRMED:{asset}"
        irt = _mid(books[legs["IRT"]]) if legs["IRT"] in books else None
        usdt = _mid(books[legs["USDT"]]) if legs["USDT"] in books else None
        if irt is None or usdt is None or usdt <= 0:
            return f"CROSS_RATE_UNCONFIRMED:{asset}"
        deviation = abs((irt / usdt) / ref - ONE)
        if deviation > max_deviation:
            return f"CROSS_RATE_INCONSISTENT:{asset}"
    return None
