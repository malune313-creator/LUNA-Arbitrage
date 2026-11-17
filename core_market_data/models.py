"""Canonical immutable market-data models; numeric values remain decimal strings."""
from dataclasses import dataclass
from typing import Optional, Tuple


@dataclass(frozen=True)
class Level:
    price: str
    quantity: str


@dataclass(frozen=True)
class OrderBook:
    venue: str
    symbol: str
    timestamp_ms: int
    bids: Tuple[Level, ...]
    asks: Tuple[Level, ...]
    sequence: Optional[int] = None
    source: str = "rest"
    transport_offset: Optional[int] = None


@dataclass(frozen=True)
class Trade:
    venue: str
    symbol: str
    trade_id: str
    timestamp_ms: int
    price: str
    quantity: str
    side: Optional[str] = None


@dataclass(frozen=True)
class Ticker:
    venue: str
    symbol: str
    timestamp_ms: int
    last: Optional[str] = None
    bid: Optional[str] = None
    ask: Optional[str] = None
    base_volume: Optional[str] = None
    quote_volume: Optional[str] = None
