"""Combined freshness, liquidity and executable cycle pricing gate."""
from __future__ import annotations
from decimal import Decimal
from typing import Mapping
from luna.cycle_pricing import CycleQuote, MarketSpec, price_cycle
from luna.cycles import ArbitrageCycle
from luna.liquidity import LiquidityPolicy, validate_liquidity
from luna.market_data_validation import BookFreshnessPolicy, validate_book_freshness
from luna.orderbook import OrderBook

def evaluate_cycle(cycle: ArbitrageCycle, initial_amount: Decimal, markets: Mapping[str, MarketSpec], books: Mapping[str, OrderBook], *, freshness_policy: BookFreshnessPolicy, liquidity_policy: LiquidityPolicy, now_ms: int, accounting_asset: str | None = None) -> CycleQuote:
    """Admit only fresh, sufficiently liquid books, then depth-price the cycle."""
    required = {edge.market for edge in cycle.edges}
    missing = sorted(required - books.keys())
    if missing:
        raise ValueError("missing cycle order books: " + ", ".join(missing))
    cycle_books = {market: books[market] for market in sorted(required)}
    freshness = validate_book_freshness(cycle_books, freshness_policy, now_ms=now_ms)
    if not freshness.accepted:
        raise ValueError("freshness gate rejected cycle: " + ", ".join(freshness.reasons))
    liquidity = validate_liquidity(cycle_books, liquidity_policy)
    if not liquidity.accepted:
        raise ValueError("liquidity gate rejected cycle: " + ", ".join(liquidity.reasons))
    return price_cycle(cycle, initial_amount, markets, cycle_books, accounting_asset=accounting_asset)
