"""Freshness-gated cycle pricing entry point."""
from __future__ import annotations
from decimal import Decimal
from typing import Mapping
from luna.cycle_pricing import CycleQuote, MarketSpec, price_cycle
from luna.cycles import ArbitrageCycle
from luna.market_data_validation import BookFreshnessPolicy, validate_book_freshness
from luna.orderbook import OrderBook

def price_cycle_with_freshness(cycle: ArbitrageCycle, initial_amount: Decimal, markets: Mapping[str, MarketSpec], books: Mapping[str, OrderBook], *, freshness_policy: BookFreshnessPolicy, now_ms: int, accounting_asset: str | None = None) -> CycleQuote:
    """Reject stale/unsynchronized cycle books before conversion pricing."""
    required = {edge.market for edge in cycle.edges}
    missing = sorted(required - books.keys())
    if missing:
        raise ValueError("missing order books for freshness validation: " + ", ".join(missing))
    cycle_books = {market: books[market] for market in sorted(required)}
    freshness = validate_book_freshness(cycle_books, freshness_policy, now_ms=now_ms)
    if not freshness.accepted:
        raise ValueError("cycle books failed freshness validation: " + ", ".join(freshness.reasons))
    return price_cycle(cycle, initial_amount, markets, cycle_books, accounting_asset=accounting_asset)
