"""Strictest documented minimum order value per quote asset (fail closed).

Two official sources disagree:
- docs error table `SmallOrder` (docs-api _market_trade.md): 3,000,000 rial for rial markets, 11 USDT for USDT markets.
- live `/v2/options` `minOrders` (2026-11-23): 500,000 rial and 0.5 USDT.

Which value the exchange enforces is not established. Until it is, the larger documented value is used,
so a plan that passes here also passes the stricter rule.
"""
from __future__ import annotations

from decimal import Decimal

DOCUMENTED_FLOOR_BY_QUOTE: dict[str, Decimal] = {
    "IRT": Decimal("3000000"),
    "USDT": Decimal("11"),
}


def quote_of(symbol: str) -> str | None:
    """Quote asset of a concatenated symbol such as BTCIRT or ETHUSDT. None when unrecognised."""
    for quote in DOCUMENTED_FLOOR_BY_QUOTE:
        if symbol.upper().endswith(quote):
            return quote
    return None


def strict_min_notional(quote: str | None, live_value: Decimal | None) -> Decimal | None:
    """Larger of the live value and the documented floor. A missing live value stays missing."""
    if live_value is None or quote is None:
        return live_value
    floor = DOCUMENTED_FLOOR_BY_QUOTE.get(quote)
    if floor is None:
        return live_value
    return max(live_value, floor)
