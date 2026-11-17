#!/usr/bin/env python3
"""Bounded live read-only Nobitex runtime recovery probe.

A wrapper injects one stream-boundary ConnectionError after the first real
WebSocket publication. This validates the complete runtime/bridge/pipeline
re-bootstrap against live public data; it does NOT simulate a TCP socket reset.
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
PUBLICATION_TIMEOUT_SECONDS = 90
RECOVERY_DEADLINE_SECONDS = 150


def emit(stage, **fields):
    print(json.dumps({
        "time_utc": datetime.now(timezone.utc).isoformat(),
        "stage": stage,
        **fields,
    }, ensure_ascii=False, default=str), flush=True)


class OneShotBoundaryFaultAdapter:
    """Delegate to the real adapter and inject exactly one post-publication error."""

    def __init__(self, delegate):
        self.delegate = delegate
        self.stream_attempts = 0
        self.injected = False

    def get_orderbook(self, symbol):
        return self.delegate.get_orderbook(symbol)

    async def stream_orderbook(self, symbol, on_state=None):
        self.stream_attempts += 1
        attempt = self.stream_attempts
        emit("LIVE_STREAM_ATTEMPT", attempt=attempt, symbol=symbol)
        async for update in self.delegate.stream_orderbook(symbol, on_state=on_state):
            yield update
            if attempt == 1 and not self.injected:
                self.injected = True
                emit(
                    "CONTROLLED_STREAM_BOUNDARY_FAILURE_INJECTED",
                    after_real_publication=True,
                    fault="ConnectionError",
                    note="Adapter-boundary fault; underlying TCP connection is not forcibly reset",
                )
                raise ConnectionError("controlled one-shot stream-boundary interruption")


async def run_probe():
    with tempfile.TemporaryDirectory(prefix="luna-nobitex-runtime-") as tmp:
        store = SQLiteEventStore(f"{tmp}/events.sqlite3")
        adapter = OneShotBoundaryFaultAdapter(NobitexAdapter(timeout_seconds=25))
        runtime = NobitexFeedRuntime(
            adapter=adapter,
            store=store,
            symbol=SYMBOL,
            max_reconnects=1,
            base_backoff_seconds=0.5,
            max_backoff_seconds=0.5,
            publication_timeout_seconds=PUBLICATION_TIMEOUT_SECONDS,
        )
        # Public venue timestamps may lag the local receive clock. Keep a
        # bounded but practical freshness window; stale feeds still fail closed.
        runtime.bridge.pipeline.integrity = StreamIntegrityMonitor(max_future_skew_ms=180_000)

        task = asyncio.create_task(runtime.run(), name="nobitex-live-runtime")
        deadline = time.monotonic() + RECOVERY_DEADLINE_SECONDS
        trusted_epoch = None
        try:
            while time.monotonic() < deadline:
                lifecycle = runtime.bridge.lifecycle
                if (
                    adapter.injected
                    and adapter.stream_attempts >= 2
                    and lifecycle.state == FeedState.LIVE_TRUSTED
                    and lifecycle.connection_epoch == 2
                ):
                    trusted_epoch = lifecycle.connection_epoch
                    rows = store.read_events("nobitex", SYMBOL)
                    emit(
                        "LIVE_RUNTIME_RECOVERED_TRUSTED",
                        connection_epoch=trusted_epoch,
                        stream_attempts=adapter.stream_attempts,
                        reconnects_used=runtime.reconnects_used,
                        persisted_events=len(rows),
                        state=lifecycle.state.value,
                    )
                    if not rows:
                        raise RuntimeError("trusted runtime produced no persisted market-data events")
                    return 0
                if task.done():
                    try:
                        await task
                    except Exception as exc:
                        emit("RUNTIME_STOPPED_BEFORE_RECOVERY", error=repr(exc))
                        return 3
                await asyncio.sleep(0.2)

            emit(
                "LIVE_RUNTIME_RECOVERY_TIMEOUT",
                stream_attempts=adapter.stream_attempts,
                injected=adapter.injected,
                state=runtime.bridge.lifecycle.state.value,
                connection_epoch=runtime.bridge.lifecycle.connection_epoch,
            )
            return 4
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
        "LIVE_RUNTIME_RECOVERY_PROBE_START",
        venue="nobitex",
        symbol=SYMBOL,
        mode="public_read_only",
        max_reconnects=1,
        publication_timeout_seconds=PUBLICATION_TIMEOUT_SECONDS,
        recovery_deadline_seconds=RECOVERY_DEADLINE_SECONDS,
    )
    try:
        code = asyncio.run(run_probe())
    except Exception as exc:
        emit("LIVE_RUNTIME_RECOVERY_PROBE_FAILED", error=repr(exc))
        return 2
    emit("LIVE_RUNTIME_RECOVERY_PROBE_RESULT", success=(code == 0), exit_code=code)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
