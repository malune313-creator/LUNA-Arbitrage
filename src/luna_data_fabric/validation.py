from __future__ import annotations

from datetime import datetime, timezone

from .models import OrderBook


class BookValidationError(ValueError):
    pass


def validate_orderbook(
    book: OrderBook,
    *,
    max_age_seconds: float,
    now: datetime | None = None,
    require_both_sides: bool = True,
) -> None:
    if not book.venue or not book.native_symbol or not book.base_asset or not book.quote_asset:
        raise BookValidationError("market identity is incomplete")
    if book.received_at.tzinfo is None:
        raise BookValidationError("received_at must be timezone-aware")
    if require_both_sides and (not book.bids or not book.asks):
        raise BookValidationError("full order book requires bid and ask sides")
    if book.age_seconds(now or datetime.now(timezone.utc)) > max_age_seconds:
        raise BookValidationError("order book is stale")

    for side_name, levels in (("bids", book.bids), ("asks", book.asks)):
        previous = None
        for level in levels:
            if level.price <= 0 or level.quantity <= 0:
                raise BookValidationError(f"{side_name} prices and quantities must be positive")
            if previous is not None:
                if side_name == "bids" and level.price > previous:
                    raise BookValidationError("bids must be sorted descending")
                if side_name == "asks" and level.price < previous:
                    raise BookValidationError("asks must be sorted ascending")
            previous = level.price

    if book.bids and book.asks and book.bids[0].price >= book.asks[0].price:
        raise BookValidationError("crossed or locked order book")
