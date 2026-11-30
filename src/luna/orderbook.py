"""Immutable Decimal order-book models for public market data."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from enum import Enum
from typing import Iterable


class BookStatus(str, Enum):
    VALID = "VALID"
    STALE = "STALE"
    DESYNCHRONIZED = "DESYNCHRONIZED"
    INVALID = "INVALID"
    UNAVAILABLE = "UNAVAILABLE"


@dataclass(frozen=True, slots=True)
class Level:
    price: Decimal
    quantity: Decimal

    def __post_init__(self) -> None:
        if not self.price.is_finite() or self.price <= 0:
            raise ValueError("price must be finite and positive")
        if not self.quantity.is_finite() or self.quantity <= 0:
            raise ValueError("quantity must be finite and positive")


@dataclass(frozen=True, slots=True)
class OrderBook:
    symbol: str
    bids: tuple[Level, ...]
    asks: tuple[Level, ...]
    exchange_timestamp_ms: int
    received_timestamp_ms: int
    status: BookStatus = BookStatus.VALID
    exchange: str = "unknown"
    base_asset: str | None = None
    quote_asset: str | None = None
    quote_unit: str | None = None
    source: str = "UNKNOWN"
    snapshot_id: str | None = None
    schema_version: str = "1.0"

    def __post_init__(self) -> None:
        if not self.symbol:
            raise ValueError("symbol is required")
        if self.exchange_timestamp_ms <= 0 or self.received_timestamp_ms <= 0:
            raise ValueError("timestamps must be positive")
        if not self.bids or not self.asks:
            raise ValueError("both bids and asks are required")
        if any(a.price < b.price for a, b in zip(self.bids, self.bids[1:])):
            raise ValueError("bids must be sorted descending")
        if any(a.price > b.price for a, b in zip(self.asks, self.asks[1:])):
            raise ValueError("asks must be sorted ascending")
        if self.best_bid >= self.best_ask:
            raise ValueError("crossed or locked order book")

    @property
    def best_bid(self) -> Decimal:
        return self.bids[0].price

    @property
    def best_ask(self) -> Decimal:
        return self.asks[0].price


def parse_levels(raw: Iterable[Iterable[str]]) -> tuple[Level, ...]:
    """Parse exchange string pairs directly to Decimal, never through float."""
    levels: list[Level] = []
    for item in raw:
        pair = tuple(item)
        if len(pair) != 2:
            raise ValueError("each order-book level must contain price and quantity")
        levels.append(Level(Decimal(pair[0]), Decimal(pair[1])))
    return tuple(levels)


def parse_orderbook(payload: dict, symbol: str, received_timestamp_ms: int) -> OrderBook:
    if payload.get("status") != "ok":
        raise ValueError("exchange response status is not ok")
    return OrderBook(
        symbol=symbol,
        bids=parse_levels(payload["bids"]),
        asks=parse_levels(payload["asks"]),
        exchange_timestamp_ms=int(payload["lastUpdate"]),
        received_timestamp_ms=received_timestamp_ms,
    )


def books_from_all_payload(payload: dict, received_ms: int) -> dict[str, OrderBook]:
    """Parse a /v3/orderbook/all payload (symbol -> {bids, asks}) into VALID books.

    Entries with an empty side, a non-dict value, or an invalid book (crossed, zero, negative,
    non-numeric) are skipped, never guessed. Shared by the replay and the MVP feed.
    """
    from decimal import Decimal as _D

    books: dict[str, OrderBook] = {}
    for sym, value in payload.items():
        if (sym == "status" or not isinstance(value, dict) or not value.get("bids")
                or not value.get("asks") or value.get("lastUpdate") is None):
            continue
        try:
            exchange_ms = int(value["lastUpdate"])
            if exchange_ms <= 0:
                continue
            books[sym] = OrderBook(
                sym,
                tuple(Level(_D(a), _D(q)) for a, q in value["bids"]),
                tuple(Level(_D(a), _D(q)) for a, q in value["asks"]),
                exchange_ms, received_ms, BookStatus.VALID,
            )
        except (ValueError, TypeError, ArithmeticError):
            continue
    return books
