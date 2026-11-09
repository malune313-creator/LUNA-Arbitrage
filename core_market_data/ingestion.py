"""Validated ingestion boundary between venue adapters and durable storage."""
from core_market_data.validation import validate_order_book


def persist_order_book(store, book, received_timestamp_ms):
    """Validate and persist one canonical order-book snapshot.

    Returns False for a duplicate idempotency key; raises ValueError for invalid
    input. Source adapter payloads must be normalized before reaching this layer.
    """
    validate_order_book(book)
    if isinstance(received_timestamp_ms, bool) or not isinstance(received_timestamp_ms, int) or received_timestamp_ms <= 0:
        raise ValueError("received_timestamp_ms must be a positive integer")

    payload = {
        "venue": book.venue,
        "symbol": book.symbol,
        "timestamp_ms": book.timestamp_ms,
        "sequence": book.sequence,
        "source": book.source,
        "bids": [{"price": level.price, "quantity": level.quantity} for level in book.bids],
        "asks": [{"price": level.price, "quantity": level.quantity} for level in book.asks],
    }
    event_key = None
    if book.sequence is not None:
        if isinstance(book.sequence, bool) or not isinstance(book.sequence, int) or book.sequence < 0:
            raise ValueError("sequence must be a non-negative integer")
        event_key = f"{book.venue}:{book.symbol}:orderbook:{book.sequence}"

    return store.append_event(
        event_type="orderbook",
        venue=book.venue,
        symbol=book.symbol,
        event_timestamp_ms=book.timestamp_ms,
        received_timestamp_ms=received_timestamp_ms,
        payload=payload,
        event_key=event_key,
    )
