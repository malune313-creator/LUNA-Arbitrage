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
    # Geometric grid in Decimal, clamped to the bounds (float rounding used to overshoot hi, R-4).
    grid = sorted({min(max(lo * (hi / lo) ** (Decimal(i) / Decimal(points - 1)), lo), hi)
                   for i in range(points)} | {lo, hi})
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


# Cap on the spread-derived widening of the deviation tolerance (R-4 follow-up). Without a cap,
# 20% spreads widen the 5% guard to ~35%, which could pass a large real dislocation.
MAX_SPREAD_BAND = Decimal("0.05")


def relative_spread(book: OrderBook) -> Decimal | None:
    """(best ask - best bid) / mid. None when either side is empty."""
    mid = _mid(book)
    if mid is None or mid <= 0:
        return None
    return (book.asks[0].price - book.bids[0].price) / mid


def cross_rate_check(
    cycle: ArbitrageCycle,
    markets: Mapping[str, MarketSpec],
    books: Mapping[str, OrderBook],
    max_deviation: Decimal | None,
    *,
    max_spread: Decimal | None = None,
) -> str | None:
    """Route-level consistency guard (fail closed, no history needed).

    For each non-hub asset in the cycle, the implied IRT/USDT rate (X/IRT mid over X/USDT mid)
    must agree with the USDTIRT mid within a tolerance (skipped when max_deviation is None).

    The tolerance is max_deviation widened by the half-spreads of the three mids used: a mid
    taken across a wide spread can be off by about half the spread, so a deviation inside that
    band is not evidence of inconsistency. Deviations beyond the band are rejected.

    max_spread (opt-in hard gate, off by default) additionally rejects any route whose mid
    books have a relative spread above it. It removes many valid wide-spread altcoin routes,
    so it is not used by the hunter by default.
    Returns a reason code or None.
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
    ref_spread = relative_spread(ref_book)
    if ref_spread is None:
        return "CROSS_RATE_UNCONFIRMED:USDTIRT"
    if max_spread is not None and ref_spread > max_spread:
        return "CROSS_RATE_WIDE_SPREAD:USDTIRT"
    for asset in sorted(pairs):
        legs = pairs[asset]
        if set(legs) != {"IRT", "USDT"}:
            return f"CROSS_RATE_UNCONFIRMED:{asset}"
        irt_sym, usdt_sym = legs["IRT"], legs["USDT"]
        irt = _mid(books[irt_sym]) if irt_sym in books else None
        usdt = _mid(books[usdt_sym]) if usdt_sym in books else None
        irt_spread = relative_spread(books[irt_sym]) if irt is not None else None
        usdt_spread = relative_spread(books[usdt_sym]) if usdt is not None else None
        if irt is None or usdt is None or usdt <= 0 or irt_spread is None or usdt_spread is None:
            return f"CROSS_RATE_UNCONFIRMED:{asset}"
        for sym, spread in ((irt_sym, irt_spread), (usdt_sym, usdt_spread)):
            if max_spread is not None and spread > max_spread:
                return f"CROSS_RATE_WIDE_SPREAD:{sym}"
        if max_deviation is not None:
            band = min((irt_spread + usdt_spread + ref_spread) / Decimal(2), MAX_SPREAD_BAND)
            deviation = abs((irt / usdt) / ref - ONE)
            if deviation > max_deviation + band:
                return f"CROSS_RATE_INCONSISTENT:{asset}"
    return None
