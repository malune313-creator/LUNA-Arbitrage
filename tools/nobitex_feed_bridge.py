"""Nobitex-to-core trust bridge for full public order-book publications.

Centrifugo offsets are retained by the transport adapter but are deliberately
not treated as contiguous sequence numbers until their contract is verified.
The first WebSocket full book is reconciled against the REST snapshot before
the canonical pipeline opens its trust gate.
"""
from core_market_data.feed_lifecycle import FeedLifecycle, FeedState
from core_market_data.feed_pipeline import FeedPipeline
from core_market_data.models import Level, OrderBook
from tools.nobitex_orderbook_integrity import (
    OrderBookValidationError,
    validate_snapshot_stream_continuity,
)


class NobitexFeedBridge:
    def __init__(self, store, symbol="BTCIRT", integrity=None):
        self.symbol = symbol.strip().upper()
        if not self.symbol:
            raise ValueError("symbol must be non-empty")
        self.lifecycle = FeedLifecycle("nobitex", self.symbol)
        self.pipeline = FeedPipeline(self.lifecycle, store, integrity=integrity)
        self._snapshot = None

    def on_transport_starting(self):
        """Begin a new connection epoch before opening the network stream."""
        if self.lifecycle.state in (FeedState.STOPPED, FeedState.DEGRADED):
            self.lifecycle.start()
        elif self.lifecycle.state != FeedState.CONNECTING:
            raise RuntimeError(
                f"cannot start transport while feed is {self.lifecycle.state.value}"
            )

    def on_transport_event(self, event):
        """Apply adapter-confirmed transport/subscription state transitions."""
        transitions = {
            "connected": self.lifecycle.on_connected,
            "subscribing": self.lifecycle.on_subscribing,
            "subscribed": self.lifecycle.on_subscribed,
        }
        try:
            transition = transitions[event]
        except KeyError:
            raise ValueError(f"unsupported Nobitex transport event: {event}") from None
        return transition()

    def on_transport_connected(self):
        """Compatibility helper for deterministic bridge tests and manual drivers."""
        self.on_transport_starting()
        self.on_transport_event("connected")
        self.on_transport_event("subscribing")
        self.on_transport_event("subscribed")

    @staticmethod
    def _canonical(update):
        return OrderBook(
            venue="nobitex",
            symbol=update.symbol,
            timestamp_ms=update.timestamp_ms,
            bids=tuple(Level(price, quantity) for price, quantity in update.bids),
            asks=tuple(Level(price, quantity) for price, quantity in update.asks),
            # Centrifugo offset is transport provenance, not an exchange sequence.
            sequence=None,
            source=update.source,
            transport_offset=update.stream_offset,
        )

    @staticmethod
    def _payload(update):
        return {
            "status": "ok",
            "lastUpdate": update.timestamp_ms,
            "bids": [list(level) for level in update.bids],
            "asks": [list(level) for level in update.asks],
        }

    @staticmethod
    def _same_book(left, right):
        return left.bids == right.bids and left.asks == right.asks

    def bootstrap_snapshots(self, snapshot_a, snapshot_b, received_timestamp_ms):
        """Install a post-subscription REST baseline after validating both snapshots."""
        if snapshot_a.source != "rest" or snapshot_b.source != "rest":
            raise ValueError("both bootstrap snapshots must originate from REST")
        if snapshot_a.symbol != self.symbol or snapshot_b.symbol != self.symbol:
            raise ValueError("Nobitex symbol mismatch during snapshot bootstrap")
        continuity = validate_snapshot_stream_continuity(
            self._payload(snapshot_a), self._payload(snapshot_b)
        )
        if (snapshot_a.timestamp_ms == snapshot_b.timestamp_ms
                and not self._same_book(snapshot_a, snapshot_b)):
            raise OrderBookValidationError(
                "equal-timestamp REST snapshots contain different books"
            )
        baseline = self._canonical(snapshot_b)
        self.pipeline.install_snapshot(
            baseline,
            received_timestamp_ms,
            reconciliation_passed=True,
        )
        self._snapshot = baseline
        return {
            "trusted": True,
            "baseline_timestamp_ms": baseline.timestamp_ms,
            "buffered_publications": 0,
            "continuity": continuity,
        }

    def reconcile_buffered_publication(self, update, received_timestamp_ms):
        """Apply a full-book WS publication without trusting offset as sequence."""
        if update.source != "websocket":
            raise ValueError("publication must originate from WebSocket")
        if update.symbol != self.symbol:
            raise ValueError("Nobitex symbol mismatch")
        if self._snapshot is None:
            raise RuntimeError("a reconciled REST snapshot is required")
        candidate = self._canonical(update)
        if candidate.timestamp_ms < self._snapshot.timestamp_ms:
            # Full-book publications older than the installed baseline cannot roll state back.
            return False
        if candidate.timestamp_ms == self._snapshot.timestamp_ms:
            if self._same_book(candidate, self._snapshot):
                return False
            if self.lifecycle.state == FeedState.LIVE_TRUSTED:
                self.pipeline.begin_resync()
            raise OrderBookValidationError(
                "same-timestamp WebSocket publication differs from current full book"
            )
        accepted = self.pipeline.accept_update(candidate, received_timestamp_ms)
        if accepted:
            self._snapshot = candidate
        return accepted

    def bootstrap(self, rest_snapshot, first_publication, received_timestamp_ms):
        """Reconcile REST and first full WS publication, then establish trust."""
        if rest_snapshot.source != "rest":
            raise ValueError("bootstrap snapshot must originate from REST")
        if first_publication.source != "websocket":
            raise ValueError("bootstrap publication must originate from WebSocket")
        if rest_snapshot.symbol != self.symbol or first_publication.symbol != self.symbol:
            raise ValueError("Nobitex symbol mismatch during bootstrap")
        continuity = validate_snapshot_stream_continuity(
            self._payload(rest_snapshot), self._payload(first_publication)
        )
        self.bootstrap_snapshots(rest_snapshot, rest_snapshot, received_timestamp_ms)
        accepted = self.reconcile_buffered_publication(
            first_publication, received_timestamp_ms
        )
        return {
            "trusted": self.lifecycle.may_publish_trusted,
            "first_publication_persisted": accepted,
            "continuity": continuity,
        }

    def on_publication(self, update, received_timestamp_ms):
        if update.source != "websocket":
            raise ValueError("live publication must originate from WebSocket")
        if update.symbol != self.symbol:
            raise ValueError("Nobitex symbol mismatch")
        return self.reconcile_buffered_publication(update, received_timestamp_ms)

    def on_transport_lost(self, reason="websocket_disconnected"):
        if self.lifecycle.state not in (FeedState.STOPPED, FeedState.BLOCKED,
                                         FeedState.DEGRADED):
            self.lifecycle.degrade(reason)
        self.pipeline.invalidate_snapshot(reason)
        self._snapshot = None
