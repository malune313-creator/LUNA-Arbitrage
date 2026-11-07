"""Deterministic freshness and cross-book timestamp-skew admission."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Mapping

from luna.orderbook import BookStatus, OrderBook


@dataclass(frozen=True, slots=True)
class BookFreshnessPolicy:
    """Explicit operator-supplied limits; no exchange-specific defaults."""
    max_received_age_ms: int
    max_exchange_age_ms: int
    max_cross_book_skew_ms: int

    def __post_init__(self) -> None:
        if min(self.max_received_age_ms, self.max_exchange_age_ms, self.max_cross_book_skew_ms) < 0:
            raise ValueError("freshness limits must be non-negative")


@dataclass(frozen=True, slots=True)
class FreshnessResult:
    accepted: bool
    reasons: tuple[str, ...]
    oldest_received_age_ms: int | None
    oldest_exchange_age_ms: int | None
    cross_book_skew_ms: int | None


def validate_book_freshness(books: Mapping[str, OrderBook], policy: BookFreshnessPolicy, *, now_ms: int) -> FreshnessResult:
    """Validate books against an injected clock; deterministic and replayable."""
    if now_ms <= 0:
        raise ValueError("now_ms must be positive")
    if not books:
        return FreshnessResult(False, ("no_order_books",), None, None, None)
    reasons: list[str] = []
    received_ages: list[int] = []
    exchange_ages: list[int] = []
    timestamps: list[int] = []
    for key, book in sorted(books.items()):
        if book.status is not BookStatus.VALID:
            reasons.append(f"{key}:book_status_{book.status.value.lower()}")
        received_age = now_ms - book.received_timestamp_ms
        exchange_age = now_ms - book.exchange_timestamp_ms
        if received_age < 0:
            reasons.append(f"{key}:received_timestamp_in_future")
        elif received_age > policy.max_received_age_ms:
            reasons.append(f"{key}:received_book_stale")
        if exchange_age < 0:
            reasons.append(f"{key}:exchange_timestamp_in_future")
        elif exchange_age > policy.max_exchange_age_ms:
            reasons.append(f"{key}:exchange_book_stale")
        received_ages.append(received_age)
        exchange_ages.append(exchange_age)
        timestamps.append(book.exchange_timestamp_ms)
    skew = max(timestamps) - min(timestamps)
    if skew > policy.max_cross_book_skew_ms:
        reasons.append("cross_book_timestamp_skew_exceeded")
    return FreshnessResult(not reasons, tuple(reasons), max(received_ages), max(exchange_ages), skew)
