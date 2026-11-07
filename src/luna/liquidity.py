"""Deterministic per-market spread and visible-depth liquidity admission."""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Mapping

from luna.orderbook import OrderBook

@dataclass(frozen=True, slots=True)
class LiquidityPolicy:
    max_spread_bps: Decimal
    min_visible_base_quantity: Decimal

    def __post_init__(self) -> None:
        if not self.max_spread_bps.is_finite() or self.max_spread_bps < 0:
            raise ValueError("max_spread_bps must be finite and non-negative")
        if not self.min_visible_base_quantity.is_finite() or self.min_visible_base_quantity < 0:
            raise ValueError("min_visible_base_quantity must be finite and non-negative")

@dataclass(frozen=True, slots=True)
class MarketLiquidity:
    symbol: str
    spread_bps: Decimal
    visible_bid_base_quantity: Decimal
    visible_ask_base_quantity: Decimal

@dataclass(frozen=True, slots=True)
class LiquidityResult:
    accepted: bool
    reasons: tuple[str, ...]
    markets: tuple[MarketLiquidity, ...]

def validate_liquidity(books: Mapping[str, OrderBook], policy: LiquidityPolicy) -> LiquidityResult:
    """Check top-of-book spread and aggregate displayed base depth on both sides."""
    if not books:
        return LiquidityResult(False, ("no_order_books",), ())
    reasons: list[str] = []
    metrics: list[MarketLiquidity] = []
    for key, book in sorted(books.items()):
        midpoint = (book.best_bid + book.best_ask) / Decimal("2")
        spread_bps = (book.best_ask - book.best_bid) / midpoint * Decimal("10000")
        bid_depth = sum((level.quantity for level in book.bids), Decimal("0"))
        ask_depth = sum((level.quantity for level in book.asks), Decimal("0"))
        if spread_bps > policy.max_spread_bps:
            reasons.append(f"{key}:spread_limit_exceeded")
        if bid_depth < policy.min_visible_base_quantity:
            reasons.append(f"{key}:insufficient_visible_bid_depth")
        if ask_depth < policy.min_visible_base_quantity:
            reasons.append(f"{key}:insufficient_visible_ask_depth")
        metrics.append(MarketLiquidity(book.symbol, spread_bps, bid_depth, ask_depth))
    return LiquidityResult(not reasons, tuple(reasons), tuple(metrics))
