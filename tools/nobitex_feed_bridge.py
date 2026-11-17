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
        self._bootstrap_baseline_timestamp_ms = None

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

    def bootstrap_snapshots(
        self, snapshot_a, snapshot_b, received_timestamp_ms,
        received_monotonic_ns=None, buffered_publications=(),
        pre_finalize_check=None,
    ):
        """Persist baseline, reconcile buffered publications, then open trust gate."""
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
        self._bootstrap_baseline_timestamp_ms = None
        self.pipeline.install_snapshot(
            baseline,
            received_timestamp_ms,
            reconciliation_passed=True,
            received_monotonic_ns=received_monotonic_ns,
            mark_trusted=False,
        )
        self._snapshot = baseline
        self._bootstrap_baseline_timestamp_ms = baseline.timestamp_ms
        accepted_buffered = 0
        try:
            for buffered_item in buffered_publications:
                if (
                    isinstance(buffered_item, tuple)
                    and len(buffered_item) == 3
                ):
                    update, event_received_ms, event_monotonic_ns = buffered_item
                else:
                    update = buffered_item
                    event_received_ms = received_timestamp_ms
                    event_monotonic_ns = received_monotonic_ns
                if self.reconcile_buffered_publication(
                    update,
                    event_received_ms,
                    allow_older=True,
                    received_monotonic_ns=event_monotonic_ns,
                ):
                    accepted_buffered += 1
            if pre_finalize_check is not None:
                pre_finalize_check()
            self.pipeline.finalize_bootstrap()
            self._bootstrap_baseline_timestamp_ms = None
        except Exception:
            self._snapshot = None
            self._bootstrap_baseline_timestamp_ms = None
            if self.lifecycle.state == FeedState.SYNCING:
                self.lifecycle.degrade("bootstrap_reconciliation_failed")
            raise
        return {
            "trusted": True,
            "baseline_timestamp_ms": baseline.timestamp_ms,
            "buffered_publications": accepted_buffered,
            "continuity": continuity,
        }

    def reconcile_buffered_publication(
        self, update, received_timestamp_ms, allow_older=False,
        received_monotonic_ns=None,
    ):
        """Apply a full-book WS publication without trusting offset as sequence."""
        if update.source != "websocket":
            raise ValueError("publication must originate from WebSocket")
        if update.symbol != self.symbol:
            raise ValueError("Nobitex symbol mismatch")
        if self._snapshot is None:
            raise RuntimeError("a reconciled REST snapshot is required")
        candidate = self._canonical(update)
        if candidate.timestamp_ms < self._snapshot.timestamp_ms:
            if (
                allow_older
                and self._bootstrap_baseline_timestamp_ms is not None
                and candidate.timestamp_ms < self._bootstrap_baseline_timestamp_ms
            ):
                # A publication known to predate Snapshot B cannot roll the baseline back.
                return False
            if self.lifecycle.state == FeedState.SYNCING:
                self.lifecycle.degrade("bootstrap_publication_timestamp_regression")
            elif self.lifecycle.state == FeedState.LIVE_TRUSTED:
                self.pipeline.begin_resync()
            self._snapshot = None
            raise OrderBookValidationError(
                "older WebSocket publication arrived after trusted baseline"
            )
        if candidate.timestamp_ms == self._snapshot.timestamp_ms:
            if self._same_book(candidate, self._snapshot):
                return False
            if self.lifecycle.state == FeedState.SYNCING:
                self.lifecycle.degrade("bootstrap_equal_timestamp_conflict")
            elif self.lifecycle.state == FeedState.LIVE_TRUSTED:
                self.pipeline.begin_resync()
            self._snapshot = None
            raise OrderBookValidationError(
                "same-timestamp WebSocket publication differs from current full book"
            )

        if self.lifecycle.state == FeedState.SYNCING:
            accepted = self.pipeline.accept_bootstrap_update(
                candidate, received_timestamp_ms, received_monotonic_ns
            )
        elif self.lifecycle.state == FeedState.LIVE_TRUSTED:
            accepted = self.pipeline.accept_update(
                candidate, received_timestamp_ms, received_monotonic_ns
            )
        else:
            raise RuntimeError(
                f"cannot reconcile publication while feed is {self.lifecycle.state.value}"
            )
        if accepted:
            self._snapshot = candidate
        return accepted

    def reconcile_anti_entropy(
        self, rest_snapshot, received_timestamp_ms, received_monotonic_ns=None
    ):
        """Compare a periodic REST snapshot with the latest trusted full book.

        Older REST observations never roll the book backward. Equal-time content
        conflicts and newer divergent books revoke trust and require a new epoch.
        A newer REST timestamp with identical content is safely persisted as a
        verified state observation.
        """
        if rest_snapshot.source != "rest":
            raise ValueError("anti-entropy snapshot must originate from REST")
        if rest_snapshot.symbol != self.symbol:
            raise ValueError("Nobitex symbol mismatch during anti-entropy")
        if self.lifecycle.state != FeedState.LIVE_TRUSTED or self._snapshot is None:
            raise RuntimeError("anti-entropy requires a trusted installed snapshot")

        candidate = self._canonical(rest_snapshot)
        current = self._snapshot
        if candidate.timestamp_ms < current.timestamp_ms:
            return "stale_rest"
        if candidate.timestamp_ms == current.timestamp_ms:
            if self._same_book(candidate, current):
                return "consistent"
            self.pipeline.begin_resync()
            self._snapshot = None
            raise OrderBookValidationError(
                "anti-entropy found different books with equal timestamps"
            )
        if not self._same_book(candidate, current):
            self.pipeline.begin_resync()
            self._snapshot = None
            raise OrderBookValidationError(
                "anti-entropy found a newer REST book missing from WebSocket state"
            )

        accepted = self.pipeline.accept_update(
            candidate, received_timestamp_ms, received_monotonic_ns
        )
        if not accepted:
            self._snapshot = None
            raise OrderBookValidationError(
                "anti-entropy REST observation failed pipeline integrity"
            )
        self._snapshot = candidate
        return "advanced_same_book"

    def bootstrap(
        self, rest_snapshot, first_publication, received_timestamp_ms,
        received_monotonic_ns=None,
    ):
        """Compatibility helper that reconciles the first publication before trust."""
        if rest_snapshot.source != "rest":
            raise ValueError("bootstrap snapshot must originate from REST")
        if first_publication.source != "websocket":
            raise ValueError("bootstrap publication must originate from WebSocket")
        if rest_snapshot.symbol != self.symbol or first_publication.symbol != self.symbol:
            raise ValueError("Nobitex symbol mismatch during bootstrap")
        result = self.bootstrap_snapshots(
            rest_snapshot,
            rest_snapshot,
            received_timestamp_ms,
            received_monotonic_ns=received_monotonic_ns,
            buffered_publications=(first_publication,),
        )
        return {
            "trusted": result["trusted"],
            "first_publication_persisted": result["buffered_publications"] > 0,
            "continuity": result["continuity"],
        }

    def on_publication(self, update, received_timestamp_ms, received_monotonic_ns=None):
        if update.source != "websocket":
            raise ValueError("live publication must originate from WebSocket")
        if update.symbol != self.symbol:
            raise ValueError("Nobitex symbol mismatch")
        return self.reconcile_buffered_publication(
            update, received_timestamp_ms,
            received_monotonic_ns=received_monotonic_ns,
        )

    def on_transport_lost(self, reason="websocket_disconnected"):
        if self.lifecycle.state not in (FeedState.STOPPED, FeedState.BLOCKED,
                                         FeedState.DEGRADED):
            self.lifecycle.degrade(reason)
        self.pipeline.invalidate_snapshot(reason)
        self._snapshot = None
        self._bootstrap_baseline_timestamp_ms = None
