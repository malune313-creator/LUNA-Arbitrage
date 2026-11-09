"""Deterministic validation helpers for normalized order books."""
from decimal import Decimal, InvalidOperation


def _positive(value, field):
    try:
        number = Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError) as exc:
        raise ValueError(f"{field} must be a decimal number") from exc
    if not number.is_finite() or number <= 0:
        raise ValueError(f"{field} must be finite and positive")
    return number


def validate_order_book(book):
    if not book.venue or not book.symbol:
        raise ValueError("venue and symbol are required")
    if isinstance(book.timestamp_ms, bool) or not isinstance(book.timestamp_ms, int) or book.timestamp_ms <= 0:
        raise ValueError("timestamp_ms must be a positive integer")
    if book.sequence is not None and (
        isinstance(book.sequence, bool)
        or not isinstance(book.sequence, int)
        or book.sequence < 0
    ):
        raise ValueError("sequence must be a non-negative integer")
    if not book.bids or not book.asks:
        raise ValueError("both bids and asks must be non-empty")
    bids = [(_positive(x.price, "bid.price"), _positive(x.quantity, "bid.quantity")) for x in book.bids]
    asks = [(_positive(x.price, "ask.price"), _positive(x.quantity, "ask.quantity")) for x in book.asks]
    if any(bids[i][0] < bids[i + 1][0] for i in range(len(bids) - 1)):
        raise ValueError("bids must be sorted descending")
    if any(asks[i][0] > asks[i + 1][0] for i in range(len(asks) - 1)):
        raise ValueError("asks must be sorted ascending")
    if bids[0][0] >= asks[0][0]:
        raise ValueError("crossed or locked order book")
    return {"best_bid": str(bids[0][0]), "best_ask": str(asks[0][0]), "spread": str(asks[0][0] - bids[0][0])}
