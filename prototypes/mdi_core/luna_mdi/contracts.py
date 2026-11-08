"""Contracts shared by MDI adapters and downstream validators."""
from __future__ import annotations
from dataclasses import dataclass
from enum import Enum
from math import isfinite
from typing import Any, AsyncIterator, Protocol

class DataKind(str, Enum):
    SNAPSHOT = "SNAPSHOT"
    UPDATE = "UPDATE"
    TRADE = "TRADE"
    TICKER = "TICKER"
    CANDLE = "CANDLE"

class FreshnessStatus(str, Enum):
    FRESH = "FRESH"
    STALE = "STALE"
    INVALID_TIME = "INVALID_TIME"

@dataclass(frozen=True, slots=True)
class DataEnvelope:
    exchange: str
    capability: str
    symbol: str
    source_path: str
    kind: DataKind
    received_monotonic: float
    payload: Any
    source_event_time_ms: int | None = None
    sequence: int | None = None
    previous_sequence: int | None = None

    def __post_init__(self) -> None:
        for name in ("exchange", "capability", "symbol", "source_path"):
            if not getattr(self, name).strip():
                raise ValueError(f"{name} must be non-empty")
        if not isfinite(self.received_monotonic) or self.received_monotonic < 0:
            raise ValueError("received_monotonic must be >= 0")
        if self.source_event_time_ms is not None and self.source_event_time_ms < 0:
            raise ValueError("source_event_time_ms must be >= 0")
        if self.sequence is not None and self.sequence < 0:
            raise ValueError("sequence must be >= 0")
        if self.previous_sequence is not None and self.previous_sequence < 0:
            raise ValueError("previous_sequence must be >= 0")

@dataclass(frozen=True, slots=True)
class FreshnessPolicy:
    max_age_seconds: float

    def __post_init__(self) -> None:
        if not isfinite(self.max_age_seconds) or self.max_age_seconds <= 0:
            raise ValueError("max_age_seconds must be > 0")

@dataclass(frozen=True, slots=True)
class FreshnessAssessment:
    status: FreshnessStatus
    age_seconds: float | None
    reason: str

def assess_freshness(envelope: DataEnvelope, *, now_monotonic: float,
                     policy: FreshnessPolicy) -> FreshnessAssessment:
    """Assess receive-age using one monotonic clock domain; never wall-clock time."""
    if not isfinite(now_monotonic) or now_monotonic < 0 or now_monotonic < envelope.received_monotonic:
        return FreshnessAssessment(FreshnessStatus.INVALID_TIME, None,
                                   "now precedes receive timestamp or is negative")
    age = now_monotonic - envelope.received_monotonic
    if age > policy.max_age_seconds:
        return FreshnessAssessment(FreshnessStatus.STALE, age, "receive age exceeds policy")
    return FreshnessAssessment(FreshnessStatus.FRESH, age, "within freshness policy")

class MarketDataAdapter(Protocol):
    """Transport adapter contract; implementations declare only verified capabilities."""
    exchange: str
    async def open(self) -> None: ...
    async def close(self) -> None: ...
    async def fetch_snapshot(self, capability: str, symbol: str) -> DataEnvelope: ...
    def stream(self, capability: str, symbol: str) -> AsyncIterator[DataEnvelope]: ...
