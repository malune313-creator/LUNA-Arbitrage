"""Per-leg visible depth (gap D4). Pure and deterministic.

For each leg, compare the visible quantity on the side the leg consumes with the
base quantity the leg needs. A buy of base consumes asks; a sell of base consumes bids.
"""
from __future__ import annotations

from collections.abc import Mapping
from decimal import Decimal

from luna.cycle_pricing import CycleQuote, MarketSpec
from luna.orderbook import OrderBook

ZERO = Decimal("0")


def leg_depth_ratios(
    quote: CycleQuote,
    markets: Mapping[str, MarketSpec],
    books: Mapping[str, OrderBook],
) -> dict[str, Decimal]:
    """Map each market to visible depth / required base quantity for its leg."""
    ratios: dict[str, Decimal] = {}
    for leg in quote.legs:
        spec = markets[leg.market]
        book = books[leg.market]
        if spec.base_asset == leg.output_asset:
            side, required = book.asks, leg.gross_output
        elif spec.base_asset == leg.input_asset:
            side, required = book.bids, leg.input_amount
        else:
            raise ValueError(f"leg asset does not match market: {leg.market}")
        if required <= ZERO:
            raise ValueError(f"non-positive required base quantity: {leg.market}")
        visible = sum((level.quantity for level in side), ZERO)
        ratios[leg.market] = visible / required
    return ratios


def thin_legs(ratios: Mapping[str, Decimal], min_ratio: Decimal) -> tuple[str, ...]:
    """Markets whose visible depth is below `min_ratio` times the required base."""
    if not min_ratio.is_finite() or min_ratio <= ZERO:
        raise ValueError("min_ratio must be a positive finite Decimal")
    return tuple(sorted(m for m, r in ratios.items() if r < min_ratio))
