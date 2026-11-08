from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from enum import StrEnum


def decimal_value(value: str | int | Decimal) -> Decimal:
    """Parse financial values without ever passing through binary float."""
    if isinstance(value, float):
        raise TypeError("float is forbidden for monetary market data")
    try:
        result = value if isinstance(value, Decimal) else Decimal(str(value))
    except (InvalidOperation, ValueError) as exc:
        raise ValueError(f"invalid decimal value: {value!r}") from exc
    if not result.is_finite():
        raise ValueError("financial values must be finite")
    return result


@dataclass(frozen=True, slots=True)
class BookLevel:
    price: Decimal
    quantity: Decimal

    @classmethod
    def from_values(cls, price: str | int | Decimal, quantity: str | int | Decimal) -> "BookLevel":
        return cls(decimal_value(price), decimal_value(quantity))


@dataclass(frozen=True, slots=True)
class OrderBook:
    venue: str
    native_symbol: str
    base_asset: str
    quote_asset: str
    bids: tuple[BookLevel, ...]
    asks: tuple[BookLevel, ...]
    received_at: datetime
    exchange_time: datetime | None = None
    sequence_id: str | int | None = None
    source_path: str = "REST_SNAPSHOT"
    schema_version: str = "1"

    def age_seconds(self, now: datetime | None = None) -> float:
        current = now or datetime.now(timezone.utc)
        received = self.received_at
        if received.tzinfo is None:
            raise ValueError("received_at must be timezone-aware")
        return max(0.0, (current - received).total_seconds())


class VenueStatus(StrEnum):
    DISABLED = "DISABLED"
    HEALTHY = "HEALTHY"
    DEGRADED = "DEGRADED"
    STALE = "STALE"
    DISCONNECTED = "DISCONNECTED"
    UNAVAILABLE = "UNAVAILABLE"


@dataclass(frozen=True, slots=True)
class VenueHealth:
    venue: str
    status: VenueStatus
    active_route: str | None
    last_success_at: datetime | None
    last_error: str | None = None
    consecutive_failures: int = 0
