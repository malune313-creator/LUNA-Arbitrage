"""Venue-rule-driven order-book continuity guard.

This module never guesses an exchange's sequence semantics and never merges
books from different venues. A venue adapter must supply the documented rule.
"""
from __future__ import annotations
from dataclasses import dataclass
from enum import Enum
from typing import Protocol

from .contracts import DataEnvelope, DataKind

class BookSyncState(str, Enum):
    AWAITING_SNAPSHOT = "AWAITING_SNAPSHOT"
    LIVE = "LIVE"
    INVALID = "INVALID"

class SequenceContinuityRule(Protocol):
    def is_contiguous(self, last_sequence: int, sequence: int,
                      previous_sequence: int | None) -> bool: ...

@dataclass(frozen=True, slots=True)
class BookSyncResult:
    accepted: bool
    state: BookSyncState
    last_sequence: int | None
    reason: str

class BookSyncGuard:
    """Validates snapshot bootstrap and deltas; it does not mutate a price book."""
    def __init__(self, exchange: str, symbol: str,
                 sequence_rule: SequenceContinuityRule, *, capability: str = "orderbook") -> None:
        if not exchange.strip() or not symbol.strip() or not capability.strip():
            raise ValueError("exchange, symbol and capability must be non-empty")
        self.exchange = exchange
        self.symbol = symbol
        self.capability = capability
        self._source_path: str | None = None
        self._rule = sequence_rule
        self._state = BookSyncState.AWAITING_SNAPSHOT
        self._last_sequence: int | None = None

    @property
    def state(self) -> BookSyncState:
        return self._state

    @property
    def last_sequence(self) -> int | None:
        return self._last_sequence

    def invalidate(self, reason: str) -> BookSyncResult:
        self._state = BookSyncState.INVALID
        self._last_sequence = None
        self._source_path = None
        return BookSyncResult(False, self._state, None, reason)

    def apply_snapshot(self, envelope: DataEnvelope) -> BookSyncResult:
        if (envelope.exchange != self.exchange or envelope.symbol != self.symbol
                or envelope.capability != self.capability):
            return self.invalidate("snapshot venue, symbol or capability mismatch")
        if envelope.kind != DataKind.SNAPSHOT or envelope.sequence is None:
            return self.invalidate("a sequenced snapshot is required")
        self._last_sequence = envelope.sequence
        self._source_path = envelope.source_path
        self._state = BookSyncState.LIVE
        return BookSyncResult(True, self._state, self._last_sequence, "snapshot accepted")

    def apply_update(self, envelope: DataEnvelope) -> BookSyncResult:
        if (envelope.exchange != self.exchange or envelope.symbol != self.symbol
                or envelope.capability != self.capability):
            return self.invalidate("update venue, symbol or capability mismatch")
        if envelope.kind != DataKind.UPDATE or envelope.sequence is None:
            return self.invalidate("a sequenced update is required")
        if self._state != BookSyncState.LIVE or self._last_sequence is None:
            return self.invalidate("update received without a valid snapshot")
        if envelope.source_path != self._source_path:
            return self.invalidate("source path changed; a fresh snapshot is required")
        if not self._rule.is_contiguous(self._last_sequence, envelope.sequence,
                                        envelope.previous_sequence):
            return self.invalidate("sequence discontinuity; fresh snapshot required")
        self._last_sequence = envelope.sequence
        return BookSyncResult(True, self._state, self._last_sequence, "update accepted")
