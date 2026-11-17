"""Trust-gated order-book pipeline shared by venue adapters.

The pipeline deliberately does not own network sockets or perform reconnects.
An adapter/runtime drives the lifecycle, installs a REST snapshot, and submits
canonical WebSocket books. Only reconciled, integrity-accepted updates are
persisted. All persisted sequenced updates are scoped to the active connection
epoch to prevent idempotency collisions after reconnect.
"""
from core_market_data.feed_lifecycle import FeedLifecycle, FeedState, InvalidFeedTransition
from core_market_data.ingestion import persist_order_book
from core_market_data.integrity import StreamIntegrityMonitor
from core_market_data.validation import validate_order_book


class FeedPipeline:
    """Enforce lifecycle, integrity, and epoch rules at the storage boundary."""

    def __init__(self, lifecycle: FeedLifecycle, store, integrity=None):
        if not isinstance(lifecycle, FeedLifecycle):
            raise TypeError("lifecycle must be a FeedLifecycle")
        if store is None or not callable(getattr(store, "append_event", None)):
            raise TypeError("store must provide append_event")
        self.lifecycle = lifecycle
        self.store = store
        self.integrity = integrity or StreamIntegrityMonitor()
        if not isinstance(self.integrity, StreamIntegrityMonitor):
            raise TypeError("integrity must be a StreamIntegrityMonitor")
        self._snapshot_timestamp_ms = None

    def install_snapshot(
        self, snapshot, received_timestamp_ms, reconciliation_passed,
        received_monotonic_ns=None, mark_trusted=True,
    ):
        """Validate and persist a REST baseline while SYNCING.

        When mark_trusted is true, reconciliation_passed must represent the
        complete venue-specific bootstrap and the trust gate opens immediately.
        When mark_trusted is false, the caller has validated the REST baseline
        only; buffered stream events must still be reconciled and
        finalize_bootstrap() must be called before LIVE_TRUSTED is allowed.
        """
        if self.lifecycle.state != FeedState.SYNCING:
            raise InvalidFeedTransition("snapshot can only be installed while SYNCING")
        if reconciliation_passed is not True:
            self.lifecycle.degrade("snapshot_reconciliation_not_confirmed")
            raise InvalidFeedTransition(
                "snapshot installation requires explicit successful reconciliation"
            )
        try:
            self._validate_identity(snapshot)
            validate_order_book(snapshot)
            result = self.integrity.observe(
                snapshot.timestamp_ms, received_timestamp_ms, snapshot.sequence
            )
            if not result.accepted:
                raise ValueError(f"snapshot failed integrity checks: {result.reason}")
            persisted = persist_order_book(
                self.store,
                snapshot,
                received_timestamp_ms,
                connection_epoch=self.lifecycle.connection_epoch,
                received_monotonic_ns=received_monotonic_ns,
            )
            if not persisted:
                raise ValueError("snapshot persistence/idempotency conflict")
            self._snapshot_timestamp_ms = snapshot.timestamp_ms
            if mark_trusted:
                self.lifecycle.mark_live_trusted(reconciliation_passed=True)
            return True
        except Exception as exc:
            if self.lifecycle.state == FeedState.SYNCING:
                self.lifecycle.degrade(f"snapshot_rejected:{type(exc).__name__}")
            raise

    def accept_bootstrap_update(
        self, book, received_timestamp_ms, received_monotonic_ns=None
    ):
        """Persist a reconciled buffered WS update while the feed is still SYNCING."""
        if self.lifecycle.state != FeedState.SYNCING:
            raise InvalidFeedTransition("bootstrap updates require SYNCING state")
        try:
            self._validate_identity(book)
            validate_order_book(book)
            if self._snapshot_timestamp_ms is None:
                raise ValueError("a REST baseline is required before bootstrap updates")
            if book.timestamp_ms < self._snapshot_timestamp_ms:
                raise ValueError("bootstrap update is older than installed snapshot")
            result = self.integrity.observe(
                book.timestamp_ms, received_timestamp_ms, book.sequence
            )
            if not result.accepted:
                raise ValueError(f"bootstrap update failed integrity checks: {result.reason}")
            persisted = persist_order_book(
                self.store,
                book,
                received_timestamp_ms,
                connection_epoch=self.lifecycle.connection_epoch,
                received_monotonic_ns=received_monotonic_ns,
            )
            if not persisted:
                raise ValueError("bootstrap update persistence/idempotency conflict")
            return True
        except Exception as exc:
            if self.lifecycle.state == FeedState.SYNCING:
                self.lifecycle.degrade(f"bootstrap_update_rejected:{type(exc).__name__}")
            raise

    def finalize_bootstrap(self):
        """Open LIVE_TRUSTED only after baseline and every buffered update reconcile."""
        if self.lifecycle.state != FeedState.SYNCING:
            raise InvalidFeedTransition("bootstrap can only finalize while SYNCING")
        if self._snapshot_timestamp_ms is None:
            raise InvalidFeedTransition("bootstrap requires a persisted REST baseline")
        return self.lifecycle.mark_live_trusted(reconciliation_passed=True)

    def accept_update(self, book, received_timestamp_ms, received_monotonic_ns=None):
        """Persist an integrity-accepted WebSocket book; degrade on any trust break."""
        if not self.lifecycle.may_publish_trusted:
            raise InvalidFeedTransition("feed is not LIVE_TRUSTED")
        try:
            self._validate_identity(book)
            validate_order_book(book)
            if self._snapshot_timestamp_ms is None:
                raise ValueError("a reconciled REST snapshot is required")
            if book.timestamp_ms < self._snapshot_timestamp_ms:
                raise ValueError("websocket update is older than installed snapshot")
            result = self.integrity.observe(
                book.timestamp_ms, received_timestamp_ms, book.sequence
            )
            if not result.accepted:
                self.lifecycle.degrade(f"stream_integrity:{result.reason}")
                return False
            persisted = persist_order_book(
                self.store,
                book,
                received_timestamp_ms,
                connection_epoch=self.lifecycle.connection_epoch,
                received_monotonic_ns=received_monotonic_ns,
            )
            if not persisted:
                self.lifecycle.degrade("storage_idempotency_conflict")
                return False
            return True
        except Exception as exc:
            if self.lifecycle.state == FeedState.LIVE_TRUSTED:
                self.lifecycle.degrade(f"pipeline_rejected:{type(exc).__name__}")
            raise

    def begin_resync(self):
        """Invalidate trust and clear stream continuity before a fresh snapshot."""
        if self.lifecycle.state == FeedState.LIVE_TRUSTED:
            self.lifecycle.degrade("resynchronization_required")
        if self.lifecycle.state != FeedState.DEGRADED:
            raise InvalidFeedTransition("resync can only begin from LIVE_TRUSTED or DEGRADED")
        self.lifecycle.begin_resync()
        self.integrity.reset()
        self._snapshot_timestamp_ms = None

    def invalidate_snapshot(self, reason="transport_lost"):
        """Revoke the installed baseline and reset continuity after feed loss.

        The caller must establish a new connection/subscription and install a
        newly reconciled snapshot before trusted publication can resume.
        """
        if not isinstance(reason, str) or not reason.strip():
            raise ValueError("reason must be a non-empty string")
        self.integrity.reset()
        self._snapshot_timestamp_ms = None
        return self._snapshot_timestamp_ms

    def snapshot_ready(self):
        """Move from RESYNCING to SYNCING; caller must install/reconcile a new snapshot."""
        return self.lifecycle.snapshot_ready()

    def _validate_identity(self, book):
        if book.venue.strip().lower() != self.lifecycle.venue:
            raise ValueError("book venue does not match feed lifecycle")
        if book.symbol.strip().upper() != self.lifecycle.symbol:
            raise ValueError("book symbol does not match feed lifecycle")
