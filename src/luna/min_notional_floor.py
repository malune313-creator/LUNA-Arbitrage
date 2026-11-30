"""Minimum order value per quote asset.

Owner decision DECISION-6 (2026-11-28): the minimum order value is the live `/v2/options` `minOrders`:
500,000 rial (50,000 toman, 1 toman = 10 rial) and 0.5 USDT. The earlier documented `SmallOrder` floor
(3,000,000 rial, 11 USDT) and the 2026-11-23 "stricter of the two" rule are no longer used anywhere.
"""
from __future__ import annotations

from decimal import Decimal

# Quote hub -> key of the public /v2/options minOrders map. The single source for this mapping.
MIN_ORDER_KEY_BY_QUOTE: dict[str, str] = {"IRT": "rls", "USDT": "usdt"}

def quote_of(symbol: str) -> str | None:
    """Quote asset of a concatenated symbol such as BTCIRT or ETHUSDT. None when unrecognised."""
    for quote in MIN_ORDER_KEY_BY_QUOTE:
        if symbol.upper().endswith(quote):
            return quote
    return None


def min_notional_for(quote: str | None, live_value: Decimal | None) -> Decimal | None:
    """Live minOrders value for the quote (owner decision 2026-11-27). A missing value stays missing."""
    return live_value
