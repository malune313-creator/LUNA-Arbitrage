"""Periodic REST anti-entropy for the trusted Nobitex full order book."""
import asyncio
import time
from urllib.error import HTTPError, URLError


def _retryable_snapshot_error(error):
    if isinstance(error, HTTPError):
        return error.code in (408, 429) or 500 <= error.code <= 599
    return isinstance(error, (asyncio.TimeoutError, TimeoutError, ConnectionError, OSError, URLError))


class NobitexAntiEntropy:
    """Compare periodic REST snapshots without using them as a socket heartbeat."""

    def __init__(
        self, adapter, bridge, interval_seconds=60.0, clock_ms=None,
        clock_monotonic_ns=None,
    ):
        if isinstance(interval_seconds, bool) or not isinstance(interval_seconds, (int, float)) or interval_seconds <= 0:
            raise ValueError("anti-entropy interval must be positive")
        self.adapter = adapter
        self.bridge = bridge
        self.interval_seconds = float(interval_seconds)
        self.clock_ms = clock_ms
        self.clock_monotonic_ns = clock_monotonic_ns or time.monotonic_ns
        self.last_result = None
        self.consecutive_transport_failures = 0

    async def run(self, stop_event, on_integrity_failure, sleep=asyncio.sleep):
        """Run until stopped or a book-integrity mismatch revokes trust.

        Transient REST transport failures are recorded and retried next interval;
        they do not by themselves declare the WebSocket dead or revoke a valid book.
        """
        while not stop_event.is_set():
            try:
                await sleep(self.interval_seconds)
            except asyncio.CancelledError:
                raise
            if stop_event.is_set():
                return
            try:
                snapshot = await asyncio.to_thread(
                    self.adapter.get_orderbook, self.bridge.symbol
                )
            except Exception as exc:
                if _retryable_snapshot_error(exc):
                    self.consecutive_transport_failures += 1
                    continue
                on_integrity_failure(exc)
                return
            try:
                received_ms = (
                    self.clock_ms()
                    if self.clock_ms is not None
                    else time.time_ns() // 1_000_000
                )
                self.last_result = self.bridge.reconcile_anti_entropy(
                    snapshot, received_ms, self.clock_monotonic_ns()
                )
                self.consecutive_transport_failures = 0
            except Exception as exc:
                on_integrity_failure(exc)
                return
