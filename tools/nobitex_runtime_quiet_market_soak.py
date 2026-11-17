#!/usr/bin/env python3
"""Ten-minute public Nobitex publication-suppressed live soak.

The real WebSocket connection and SDK heartbeat remain active, but all order-book
publications are intentionally consumed and withheld from the runtime after
bootstrap. Periodic REST anti-entropy must keep the canonical book consistent.
This is NOT proof that the exchange itself was quiet during the interval.
"""
import asyncio
import json
import tempfile
import time
from datetime import datetime, timezone

from core_market_data.feed_lifecycle import FeedState
from core_market_data.integrity import StreamIntegrityMonitor
from core_market_data.storage import SQLiteEventStore
from tools.nobitex_adapter import NobitexAdapter
from tools.nobitex_feed_runtime import NobitexFeedRuntime

SYMBOL = "BTCIRT"
SOAK_SECONDS = 600
ANTI_ENTROPY_INTERVAL_SECONDS = 60
MIN_ANTI_ENTROPY_SUCCESSES = 8
BOOTSTRAP_DEADLINE_SECONDS = 90


def emit(stage, **fields):
    print(json.dumps({
        "time_utc": datetime.now(timezone.utc).isoformat(),
        "stage": stage,
        **fields,
    }, ensure_ascii=False, default=str), flush=True)


class PublicationSuppressionAdapter:
    """Keep the real socket/SDK stream alive while withholding every publication."""

    def __init__(self, delegate):
        self.delegate = delegate
        self.rest_calls = 0
        self.rest_successes = 0
        self.rest_failures = 0
        self.stream_attempts = 0
        self.suppressed_publications = 0

    def get_orderbook(self, symbol):
        self.rest_calls += 1
        try:
            snapshot = self.delegate.get_orderbook(symbol)
        except Exception:
            self.rest_failures += 1
            raise
        self.rest_successes += 1
        return snapshot

    async def stream_orderbook(self, symbol, on_state=None):
        self.stream_attempts += 1
        emit("SOAK_WEBSOCKET_STREAM_STARTED", attempt=self.stream_attempts, symbol=symbol)
        async for update in self.delegate.stream_orderbook(symbol, on_state=on_state):
            self.suppressed_publications += 1
            if self.suppressed_publications == 1:
                emit("FIRST_PUBLICATION_SUPPRESSED", symbol=symbol)
            # Deliberately do not yield: the runtime receives no WS book updates.
            # SDK ping/pong and transport supervision continue inside the client.
        if False:
            # Keep this method an async generator while forwarding no updates.
            yield None


async def run_soak():
    with tempfile.TemporaryDirectory(prefix="luna-nobitex-quiet-soak-") as tmp:
        store = SQLiteEventStore(f"{tmp}/events.sqlite3")
        adapter = PublicationSuppressionAdapter(NobitexAdapter(timeout_seconds=25))
        runtime = NobitexFeedRuntime(
            adapter=adapter,
            store=store,
            symbol=SYMBOL,
            max_reconnects=0,
            subscription_timeout_seconds=20,
            anti_entropy_interval_seconds=ANTI_ENTROPY_INTERVAL_SECONDS,
        )
        runtime.bridge.pipeline.integrity = StreamIntegrityMonitor(
            max_future_skew_ms=180_000
        )
        task = asyncio.create_task(runtime.run(), name="nobitex-publication-suppressed-soak")
        try:
            bootstrap_deadline = time.monotonic() + BOOTSTRAP_DEADLINE_SECONDS
            while time.monotonic() < bootstrap_deadline:
                if task.done():
                    await task
                    raise RuntimeError("runtime stopped before initial LIVE_TRUSTED bootstrap")
                if runtime.bridge.lifecycle.state == FeedState.LIVE_TRUSTED:
                    break
                await asyncio.sleep(0.1)
            else:
                raise TimeoutError("initial LIVE_TRUSTED bootstrap deadline exceeded")

            start = time.monotonic()
            emit(
                "PUBLICATION_SUPPRESSED_SOAK_STARTED",
                duration_seconds=SOAK_SECONDS,
                anti_entropy_interval_seconds=ANTI_ENTROPY_INTERVAL_SECONDS,
                connection_epoch=runtime.bridge.lifecycle.connection_epoch,
            )
            while time.monotonic() - start < SOAK_SECONDS:
                if task.done():
                    await task
                    raise RuntimeError("runtime stopped during publication-suppressed soak")
                if runtime.bridge.lifecycle.state != FeedState.LIVE_TRUSTED:
                    raise RuntimeError(
                        f"feed left LIVE_TRUSTED during soak: "
                        f"{runtime.bridge.lifecycle.state.value}"
                    )
                await asyncio.sleep(1)

            elapsed = time.monotonic() - start
            anti_entropy_successes = max(0, adapter.rest_successes - 2)
            rows = store.read_events("nobitex", SYMBOL)
            result = {
                "elapsed_seconds": round(elapsed, 2),
                "state": runtime.bridge.lifecycle.state.value,
                "connection_epoch": runtime.bridge.lifecycle.connection_epoch,
                "stream_attempts": adapter.stream_attempts,
                "rest_calls": adapter.rest_calls,
                "rest_successes": adapter.rest_successes,
                "rest_failures": adapter.rest_failures,
                "anti_entropy_successes": anti_entropy_successes,
                "suppressed_publications": adapter.suppressed_publications,
                "forwarded_publications": 0,
                "persisted_events": len(rows),
                "runtime_task_alive": not task.done(),
            }
            emit("PUBLICATION_SUPPRESSED_SOAK_RESULT", **result)
            if elapsed < SOAK_SECONDS:
                raise RuntimeError("soak ended before the required duration")
            if runtime.bridge.lifecycle.state != FeedState.LIVE_TRUSTED:
                raise RuntimeError("feed did not remain LIVE_TRUSTED")
            if adapter.stream_attempts != 1:
                raise RuntimeError("WebSocket stream reconnected during the soak")
            if anti_entropy_successes < MIN_ANTI_ENTROPY_SUCCESSES:
                raise RuntimeError(
                    f"expected at least {MIN_ANTI_ENTROPY_SUCCESSES} successful "
                    f"anti-entropy checks, got {anti_entropy_successes}"
                )
            if adapter.rest_failures:
                raise RuntimeError(
                    f"REST snapshot transport failures occurred: {adapter.rest_failures}"
                )
            if not rows:
                raise RuntimeError("no canonical baseline event was persisted")
            if task.done():
                raise RuntimeError("runtime task is not alive at soak completion")
            return 0
        finally:
            if not task.done():
                task.cancel()
            try:
                await task
            except (asyncio.CancelledError, Exception):
                pass
            store.close()


def main():
    emit(
        "NOBITEX_PUBLICATION_SUPPRESSED_SOAK_START",
        venue="nobitex",
        symbol=SYMBOL,
        mode="public_read_only",
        duration_seconds=SOAK_SECONDS,
        anti_entropy_interval_seconds=ANTI_ENTROPY_INTERVAL_SECONDS,
        min_anti_entropy_successes=MIN_ANTI_ENTROPY_SUCCESSES,
        note="WS publications are intentionally suppressed locally; this is not an exchange-quietness claim",
    )
    try:
        code = asyncio.run(run_soak())
    except Exception as exc:
        emit("NOBITEX_PUBLICATION_SUPPRESSED_SOAK_FAILED", error=repr(exc))
        return 2
    emit("NOBITEX_PUBLICATION_SUPPRESSED_SOAK_EXIT", success=(code == 0), exit_code=code)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
