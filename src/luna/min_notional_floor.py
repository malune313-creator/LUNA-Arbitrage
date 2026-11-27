"""Minimum order value per quote asset.

Two official sources disagree:
- docs error table `SmallOrder` (docs-api _market_trade.md): 3,000,000 rial for rial markets, 11 USDT for USDT markets.
- live `/v2/options` `minOrders` (2026-11-23 and 2026-11-27): 500,000 rial and 0.5 USDT.

Decision 2026-11-27 (owner, based on the live /v2/options response): the live `minOrders` value is used.
The documented floors are kept below for reference and tests; they are no longer applied as a minimum.
The 2026-11-23 decision (stricter of the two) is superseded by this one.
"""
from __future__ import annotations

from decimal import Decimal

# Quote hub -> key of the public /v2/options minOrders map. The single source for this mapping.
MIN_ORDER_KEY_BY_QUOTE: dict[str, str] = {"IRT": "rls", "USDT": "usdt"}

DOCUMENTED_FLOOR_BY_QUOTE: dict[str, Decimal] = {
    "IRT": Decimal("3000000"),
    "USDT": Decimal("11"),
}


def quote_of(symbol: str) -> str | None:
    """Quote asset of a concatenated symbol such as BTCIRT or ETHUSDT. None when unrecognised."""
    for quote in MIN_ORDER_KEY_BY_QUOTE:
        if symbol.upper().endswith(quote):
            return quote
    return None


def min_notional_for(quote: str | None, live_value: Decimal | None) -> Decimal | None:
    """Live minOrders value for the quote (owner decision 2026-11-27). A missing value stays missing."""
    return live_value
