"""Versioned canonical market-data envelope preserving exchange provenance."""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from enum import Enum
from typing import Mapping

from luna.orderbook import BookStatus, Level, OrderBook


CANONICAL_SCHEMA_VERSION = "1.0"


class MarketStatus(str, Enum):
    ACTIVE = "ACTIVE"
    INACTIVE = "INACTIVE"
    UNKNOWN = "UNKNOWN"


class DataHealth(str, Enum):
    HEALTHY = "HEALTHY"
    DEGRADED = "DEGRADED"
    DOWN = "DOWN"


@dataclass(frozen=True, slots=True)
class CanonicalMarket:
    exchange: str
    symbol: str
    base_asset: str
    quote_asset: str
    quote_unit: str
    status: MarketStatus
    price_tick: Decimal | None
    quantity_step: Decimal | None
    min_quantity: Decimal | None
    min_notional: Decimal | None
    fee_rate: Decimal | None
    fee_asset: str | None
    fee_source: str | None
    fee_observed_ms: int | None
    fee_profile_id: str | None
    price_precision: Decimal | None
    amount_precision: Decimal | None
    source: str
    schema_version: str = CANONICAL_SCHEMA_VERSION

    @property
    def eligible(self) -> bool:
        return (
            self.status is MarketStatus.ACTIVE
            and all(v is not None for v in (
                self.price_tick, self.quantity_step, self.min_quantity,
                self.min_notional, self.fee_rate
            ))
            and self.fee_asset == "OUTPUT"
            and self.fee_observed_ms is not None and self.fee_observed_ms > 0
            and bool(self.fee_source and self.source)
        )


@dataclass(frozen=True, slots=True)
class CanonicalOrderBook:
    exchange: str
    symbol: str
    base_asset: str
    quote_asset: str
    quote_unit: str
    bids: tuple[Level, ...]
    asks: tuple[Level, ...]
    exchange_ts_ms: int
    received_ts_ms: int
    source: str
    snapshot_id: str
    integrity: str
    health: DataHealth
    schema_version: str = CANONICAL_SCHEMA_VERSION


def normalize_orderbook(book: OrderBook, market: CanonicalMarket, *, source: str) -> CanonicalOrderBook:
    """Normalize a validated venue book; never infer symbol assets or denomination units."""
    if book.symbol != market.symbol:
        raise ValueError("order-book and canonical market symbol mismatch")
    if not source.strip():
        raise ValueError("source provenance is required")
    if not book.bids or not book.asks or book.status is not BookStatus.VALID:
        raise ValueError("order book is not valid")
    if any(not x.price.is_finite() or not x.quantity.is_finite() for x in (*book.bids, *book.asks)):
        raise ValueError("non-finite order-book level")
    return CanonicalOrderBook(
        exchange=market.exchange, symbol=market.symbol,
        base_asset=market.base_asset, quote_asset=market.quote_asset,
        quote_unit=market.quote_unit, bids=book.bids, asks=book.asks,
        exchange_ts_ms=book.exchange_timestamp_ms,
        received_ts_ms=book.received_timestamp_ms,
        source=source, snapshot_id=f"{market.exchange}:{market.symbol}:{book.exchange_timestamp_ms}:{book.received_timestamp_ms}",
        integrity="VALID", health=DataHealth.HEALTHY,
    )


def to_internal_orderbook(book: CanonicalOrderBook) -> OrderBook:
    """Bridge canonical envelope into the existing Decimal pricing contract."""
    return OrderBook(
        symbol=book.symbol, bids=book.bids, asks=book.asks,
        exchange_timestamp_ms=book.exchange_ts_ms,
        received_timestamp_ms=book.received_ts_ms,
        status=BookStatus.VALID, exchange=book.exchange,
        base_asset=book.base_asset, quote_asset=book.quote_asset,
        quote_unit=book.quote_unit, source=book.source, snapshot_id=book.snapshot_id,
        schema_version=book.schema_version,
    )


def normalize_book_set(
    books: Mapping[str, OrderBook], markets: Mapping[str, CanonicalMarket], *, source: str
) -> dict[str, CanonicalOrderBook]:
    """Return only books with a matching, active canonical market; unknown mappings fail closed."""
    normalized: dict[str, CanonicalOrderBook] = {}
    for symbol, book in sorted(books.items()):
        market = markets.get(symbol)
        if market is None or not market.eligible:
            continue
        normalized[symbol] = normalize_orderbook(book, market, source=source)
    return normalized
