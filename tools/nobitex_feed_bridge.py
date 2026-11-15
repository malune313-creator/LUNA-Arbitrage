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
            # Centrifugo offset is not assumed to be a contiguous exchange sequence.
            sequence=None,
            source=update.source,
        )

    def bootstrap(self, rest_snapshot, first_publication, received_timestamp_ms):
        """Reconcile REST and first full WS publication, then establish trust."""
        if rest_snapshot.source != "rest":
            raise ValueError("bootstrap snapshot must originate from REST")
        if first_publication.source != "websocket":
            raise ValueError("bootstrap publication must originate from WebSocket")
        if rest_snapshot.symbol != self.symbol or first_publication.symbol != self.symbol:
            raise ValueError("Nobitex symbol mismatch during bootstrap")
        rest_payload = {
            "status": "ok",
            "lastUpdate": rest_snapshot.timestamp_ms,
            "bids": [list(level) for level in rest_snapshot.bids],
            "asks": [list(level) for level in rest_snapshot.asks],
        }
        stream_payload = {
            "status": "ok",
            "lastUpdate": first_publication.timestamp_ms,
            "bids": [list(level) for level in first_publication.bids],
            "asks": [list(level) for level in first_publication.asks],
        }
        continuity = validate_snapshot_stream_continuity(rest_payload, stream_payload)
        rest_book = self._canonical(rest_snapshot)
        self._snapshot = rest_book
        self.pipeline.install_snapshot(
            rest_book,
            received_timestamp_ms,
            reconciliation_passed=True,
        )
        if first_publication.timestamp_ms == rest_snapshot.timestamp_ms:
            if (first_publication.bids != rest_snapshot.bids
                    or first_publication.asks != rest_snapshot.asks):
                self.pipeline.begin_resync()
                raise OrderBookValidationError(
                    "same-timestamp REST and WebSocket books differ; reconciliation ambiguous"
                )
            return {"trusted": True, "first_publication_persisted": False,
                    "continuity": continuity}
        accepted = self.pipeline.accept_update(
            self._canonical(first_publication), received_timestamp_ms
        )
        return {"trusted": accepted, "first_publication_persisted": accepted,
                "continuity": continuity}

    def on_publication(self, update, received_timestamp_ms):
        if update.source != "websocket":
            raise ValueError("live publication must originate from WebSocket")
        if update.symbol != self.symbol:
            raise ValueError("Nobitex symbol mismatch")
        return self.pipeline.accept_update(
            self._canonical(update), received_timestamp_ms
        )

    def on_transport_lost(self, reason="websocket_disconnected"):
        if self.lifecycle.state not in (FeedState.STOPPED, FeedState.BLOCKED,
                                         FeedState.DEGRADED):
            self.lifecycle.degrade(reason)
        self.pipeline.invalidate_snapshot(reason)
        self._snapshot = None
