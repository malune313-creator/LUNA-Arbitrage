"""Validated ingestion boundary between venue adapters and durable storage."""
from core_market_data.validation import validate_order_book


def persist_order_book(
    store, book, received_timestamp_ms, connection_epoch=None,
    received_monotonic_ns=None,
):
    """Validate and persist one canonical order-book snapshot.

    connection_epoch scopes venue sequence numbers to one transport session.
    It is optional for backward compatibility, but adapters that provide native
    sequence numbers should always pass the active epoch to prevent collisions
    after reconnects. A missing epoch retains the legacy idempotency key.
    """
    validate_order_book(book)
    if isinstance(received_timestamp_ms, bool) or not isinstance(received_timestamp_ms, int) or received_timestamp_ms <= 0:
        raise ValueError("received_timestamp_ms must be a positive integer")
    if connection_epoch is not None and (
        isinstance(connection_epoch, bool)
        or not isinstance(connection_epoch, int)
        or connection_epoch < 1
    ):
        raise ValueError("connection_epoch must be a positive integer when provided")

    if received_monotonic_ns is not None and (
        isinstance(received_monotonic_ns, bool)
        or not isinstance(received_monotonic_ns, int)
        or received_monotonic_ns <= 0
    ):
        raise ValueError("received_monotonic_ns must be a positive integer when provided")

    payload = {
        "venue": book.venue,
        "symbol": book.symbol,
        "timestamp_ms": book.timestamp_ms,
        "received_at_utc_ms": received_timestamp_ms,
        "received_monotonic_ns": received_monotonic_ns,
        "sequence": book.sequence,
        "transport_offset": book.transport_offset,
        "connection_epoch": connection_epoch,
        "source": book.source,
        "bids": [{"price": level.price, "quantity": level.quantity} for level in book.bids],
        "asks": [{"price": level.price, "quantity": level.quantity} for level in book.asks],
    }
    event_key = None
    if book.sequence is not None:
        if isinstance(book.sequence, bool) or not isinstance(book.sequence, int) or book.sequence < 0:
            raise ValueError("sequence must be a non-negative integer")
        if connection_epoch is None:
            event_key = f"{book.venue}:{book.symbol}:orderbook:{book.sequence}"
        else:
            event_key = (
                f"{book.venue}:{book.symbol}:orderbook:"
                f"epoch:{connection_epoch}:sequence:{book.sequence}"
            )

    return store.append_event(
        event_type="orderbook",
        venue=book.venue,
        symbol=book.symbol,
        event_timestamp_ms=book.timestamp_ms,
        received_timestamp_ms=received_timestamp_ms,
        payload=payload,
        event_key=event_key,
    )
