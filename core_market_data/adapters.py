"""Venue-neutral bridges from adapter events into canonical domain models."""
from core_market_data.models import Level, OrderBook


def nobitex_update_to_order_book(update):
    """Convert a validated Nobitex OrderBookUpdate to the canonical model."""
    if getattr(update, "venue", None) != "nobitex":
        raise ValueError("expected a Nobitex update")
    return OrderBook(
        venue="nobitex",
        symbol=update.symbol,
        timestamp_ms=update.timestamp_ms,
        bids=tuple(Level(str(price), str(quantity)) for price, quantity in update.bids),
        asks=tuple(Level(str(price), str(quantity)) for price, quantity in update.asks),
        sequence=None,
        source=update.source,
        transport_offset=update.stream_offset,
    )
