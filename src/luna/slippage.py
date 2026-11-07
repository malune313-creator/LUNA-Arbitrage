"""Depth-based slippage and market-impact estimation for Spot orders."""
from __future__ import annotations
from dataclasses import dataclass
from decimal import Decimal
from enum import Enum
from luna.orderbook import OrderBook

class ExecutionSide(str, Enum):
    BUY_BASE = "BUY_BASE"
    SELL_BASE = "SELL_BASE"

@dataclass(frozen=True, slots=True)
class SlippageEstimate:
    side: ExecutionSide
    base_quantity: Decimal
    vwap: Decimal
    reference_price: Decimal
    slippage_bps: Decimal
    levels_consumed: int

def estimate_slippage(book: OrderBook, side: ExecutionSide, base_quantity: Decimal) -> SlippageEstimate:
    """Estimate VWAP deviation from mid-price by consuming visible book depth."""
    if not base_quantity.is_finite() or base_quantity <= 0:
        raise ValueError("base_quantity must be finite and positive")
    levels = book.asks if side is ExecutionSide.BUY_BASE else book.bids
    remaining = base_quantity
    notional = Decimal("0")
    consumed = 0
    for level in levels:
        take = min(remaining, level.quantity)
        if take > 0:
            notional += take * level.price
            remaining -= take
            consumed += 1
        if remaining == 0:
            break
    if remaining > 0:
        raise ValueError("insufficient order-book depth for slippage estimate")
    vwap = notional / base_quantity
    midpoint = (book.best_bid + book.best_ask) / Decimal("2")
    impact = (vwap - midpoint) / midpoint if side is ExecutionSide.BUY_BASE else (midpoint - vwap) / midpoint
    return SlippageEstimate(side, base_quantity, vwap, midpoint, impact * Decimal("10000"), consumed)

@dataclass(frozen=True, slots=True)
class SlippagePolicy:
    max_slippage_bps: Decimal
    def __post_init__(self) -> None:
        if not self.max_slippage_bps.is_finite() or self.max_slippage_bps < 0:
            raise ValueError("max_slippage_bps must be finite and non-negative")

def validate_slippage(estimate: SlippageEstimate, policy: SlippagePolicy) -> None:
    if estimate.slippage_bps > policy.max_slippage_bps:
        raise ValueError("slippage limit exceeded")
