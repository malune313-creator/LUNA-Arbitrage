"""Deterministic per-feed lifecycle gate for public market-data connections.

This module does not own sockets or perform venue-specific recovery. It prevents
an adapter from labelling a feed trusted before subscription, snapshot sync, and
venue-specific reconciliation have completed.
"""
from dataclasses import dataclass
from enum import Enum
from typing import Optional


class FeedState(str, Enum):
    STOPPED = "STOPPED"
    CONNECTING = "CONNECTING"
    CONNECTED = "CONNECTED"
    SUBSCRIBING = "SUBSCRIBING"
    SYNCING = "SYNCING"
    LIVE_TRUSTED = "LIVE_TRUSTED"
    DEGRADED = "DEGRADED"
    RESYNCING = "RESYNCING"
    BLOCKED = "BLOCKED"


@dataclass(frozen=True)
class FeedTransition:
    venue: str
    symbol: str
    previous: FeedState
    current: FeedState
    connection_epoch: int
    reason: str


class InvalidFeedTransition(RuntimeError):
    pass


class FeedLifecycle:
    """State and connection-epoch tracker for exactly one venue/symbol feed."""

    _ALLOWED = {
        FeedState.STOPPED: {FeedState.CONNECTING, FeedState.BLOCKED},
        FeedState.CONNECTING: {FeedState.CONNECTED, FeedState.DEGRADED,
                               FeedState.BLOCKED, FeedState.STOPPED},
        FeedState.CONNECTED: {FeedState.SUBSCRIBING, FeedState.DEGRADED,
                              FeedState.BLOCKED, FeedState.STOPPED},
        FeedState.SUBSCRIBING: {FeedState.SYNCING, FeedState.DEGRADED,
                                FeedState.BLOCKED, FeedState.STOPPED},
        FeedState.SYNCING: {FeedState.LIVE_TRUSTED, FeedState.DEGRADED,
                            FeedState.BLOCKED, FeedState.STOPPED},
        FeedState.LIVE_TRUSTED: {FeedState.DEGRADED, FeedState.STOPPED},
        FeedState.DEGRADED: {FeedState.RESYNCING, FeedState.CONNECTING,
                             FeedState.BLOCKED, FeedState.STOPPED},
        FeedState.RESYNCING: {FeedState.SYNCING, FeedState.DEGRADED,
                              FeedState.BLOCKED, FeedState.STOPPED},
        FeedState.BLOCKED: {FeedState.STOPPED},
    }

    def __init__(self, venue: str, symbol: str):
        if not isinstance(venue, str) or not venue.strip():
            raise ValueError("venue must be a non-empty string")
        if not isinstance(symbol, str) or not symbol.strip():
            raise ValueError("symbol must be a non-empty string")
        self.venue = venue.strip().lower()
        self.symbol = symbol.strip().upper()
        self.state = FeedState.STOPPED
        self.connection_epoch = 0
        self.last_reason: Optional[str] = None

    def transition(self, target: FeedState, reason: str) -> FeedTransition:
        if not isinstance(target, FeedState):
            raise ValueError("target must be a FeedState")
        if not isinstance(reason, str) or not reason.strip():
            raise ValueError("reason must be a non-empty string")
        if target not in self._ALLOWED[self.state]:
            raise InvalidFeedTransition(
                f"invalid feed transition: {self.state.value} -> {target.value}"
            )
        previous = self.state
        if target == FeedState.CONNECTING:
            self.connection_epoch += 1
        self.state = target
        self.last_reason = reason.strip()
        return FeedTransition(
            venue=self.venue, symbol=self.symbol, previous=previous,
            current=target, connection_epoch=self.connection_epoch,
            reason=self.last_reason,
        )

    def start(self):
        return self.transition(FeedState.CONNECTING, "operator_start")

    def on_connected(self):
        return self.transition(FeedState.CONNECTED, "transport_connected")

    def on_subscribing(self):
        return self.transition(FeedState.SUBSCRIBING, "subscription_started")

    def on_subscribed(self):
        return self.transition(FeedState.SYNCING, "subscription_confirmed_awaiting_sync")

    def mark_live_trusted(self, reconciliation_passed: bool):
        if reconciliation_passed is not True:
            raise InvalidFeedTransition(
                "LIVE_TRUSTED requires an explicit successful reconciliation result"
            )
        return self.transition(FeedState.LIVE_TRUSTED, "snapshot_stream_reconciled")

    def degrade(self, reason: str):
        return self.transition(FeedState.DEGRADED, reason)

    def begin_resync(self):
        return self.transition(FeedState.RESYNCING, "recovery_started")

    def snapshot_ready(self):
        return self.transition(FeedState.SYNCING, "fresh_snapshot_installed")

    def block(self, reason: str):
        return self.transition(FeedState.BLOCKED, reason)

    def stop(self):
        return self.transition(FeedState.STOPPED, "operator_stop")

    @property
    def may_publish_trusted(self) -> bool:
        return self.state == FeedState.LIVE_TRUSTED
