#!/usr/bin/env python3
"""Ten-minute sustained live-publication soak for Nobitex public market data.

Unlike the publication-suppressed diagnostic, this probe forwards every validated
WebSocket full-book update into the runtime. REST anti-entropy is compared against
the evolving WebSocket book. It is a bounded live integration test, not a production
availability SLO or a quiet-market certification.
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

SOAK_SECONDS = 600
ANTI_ENTROPY_INTERVAL_SECONDS = 60
MIN_ANTI_ENTROPY_SUCCESSES = 8
BOOTSTRAP_DEADLINE_SECONDS = 90
SYMBOL = "BTCIRT"


def emit(stage, **fields):
    print(json.dumps({
        "time_utc": datetime.now(timezone.utc).isoformat(),
        "stage": stage,
        **fields,
    }, ensure_ascii=False, default=str), flush=True)


def exception_chain(error):
    chain = []
    seen = set()
    current = error
    while current is not None and id(current) not in seen:
        seen.add(id(current))
        chain.append(f"{type(current).__name__}: {current}")
        current = current.__cause__ or current.__context__
    return chain


class CountingPublicAdapter:
    """Transparent metrics wrapper; never suppresses or mutates market data."""

    def __init__(self, delegate):
        self.delegate = delegate
        self.rest_calls = 0
        self.rest_successes = 0
        self.rest_failures = 0
        self.stream_attempts = 0
        self.forwarded_publications = 0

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
        emit("LIVE_WEBSOCKET_STREAM_STARTED", attempt=self.stream_attempts, symbol=symbol)
        async for update in self.delegate.stream_orderbook(symbol, on_state=on_state):
            self.forwarded_publications += 1
            if self.forwarded_publications == 1:
                emit("FIRST_LIVE_PUBLICATION_FORWARDED", symbol=symbol)
            yield update


async def run_soak():
    with tempfile.TemporaryDirectory(prefix="luna-nobitex-live-soak-") as tmp:
        store = SQLiteEventStore(f"{tmp}/events.sqlite3")
        adapter = CountingPublicAdapter(NobitexAdapter(timeout_seconds=25))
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
        task = asyncio.create_task(runtime.run(), name="nobitex-live-publication-soak")
        try:
            bootstrap_deadline = time.monotonic() + BOOTSTRAP_DEADLINE_SECONDS
            while time.monotonic() < bootstrap_deadline:
                if task.done():
                    try:
                        await task
                    except Exception as exc:
                        emit("RUNTIME_STOPPED_BEFORE_BOOTSTRAP", exception_chain=exception_chain(exc))
                        raise
                    raise RuntimeError("runtime exited before initial LIVE_TRUSTED bootstrap")
                if runtime.bridge.lifecycle.state == FeedState.LIVE_TRUSTED:
                    break
                await asyncio.sleep(0.1)
            else:
                raise TimeoutError("initial LIVE_TRUSTED bootstrap deadline exceeded")

            start = time.monotonic()
            emit(
                "SUSTAINED_LIVE_PUBLICATION_SOAK_STARTED",
                symbol=SYMBOL,
                duration_seconds=SOAK_SECONDS,
                anti_entropy_interval_seconds=ANTI_ENTROPY_INTERVAL_SECONDS,
                connection_epoch=runtime.bridge.lifecycle.connection_epoch,
                mode="public_read_only",
                publication_policy="forward_all_validated_websocket_updates",
            )
            while time.monotonic() - start < SOAK_SECONDS:
                if task.done():
                    try:
                        await task
                    except Exception as exc:
                        emit("RUNTIME_STOPPED_DURING_SOAK", exception_chain=exception_chain(exc))
                        raise
                    raise RuntimeError("runtime exited during sustained live-publication soak")
                if runtime.bridge.lifecycle.state != FeedState.LIVE_TRUSTED:
                    raise RuntimeError(
                        "feed left LIVE_TRUSTED during soak: "
                        f"{runtime.bridge.lifecycle.state.value}"
                    )
                await asyncio.sleep(1)

            elapsed = time.monotonic() - start
            # Exactly two successful REST reads establish the bootstrap snapshots.
            anti_entropy_successes = max(0, adapter.rest_successes - 2)
            rows = store.read_events("nobitex", SYMBOL)
            result = {
                "symbol": SYMBOL,
                "elapsed_seconds": round(elapsed, 2),
                "state": runtime.bridge.lifecycle.state.value,
                "connection_epoch": runtime.bridge.lifecycle.connection_epoch,
                "stream_attempts": adapter.stream_attempts,
                "forwarded_publications": adapter.forwarded_publications,
                "rest_calls": adapter.rest_calls,
                "rest_successes": adapter.rest_successes,
                "rest_failures": adapter.rest_failures,
                "anti_entropy_successes": anti_entropy_successes,
                "persisted_events": len(rows),
                "runtime_task_alive": not task.done(),
            }
            emit("SUSTAINED_LIVE_PUBLICATION_SOAK_RESULT", **result)

            if elapsed < SOAK_SECONDS:
                raise RuntimeError("soak ended before the required duration")
            if runtime.bridge.lifecycle.state != FeedState.LIVE_TRUSTED:
                raise RuntimeError("feed did not remain LIVE_TRUSTED")
            if adapter.stream_attempts != 1:
                raise RuntimeError("WebSocket stream reconnected during the soak")
            if adapter.forwarded_publications < 1:
                raise RuntimeError("no live WebSocket book publication was forwarded")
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
                raise RuntimeError("no canonical event was persisted")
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
        "NOBITEX_SUSTAINED_LIVE_PUBLICATION_SOAK_START",
        venue="nobitex",
        symbol=SYMBOL,
        mode="public_read_only",
        duration_seconds=SOAK_SECONDS,
        anti_entropy_interval_seconds=ANTI_ENTROPY_INTERVAL_SECONDS,
        min_anti_entropy_successes=MIN_ANTI_ENTROPY_SUCCESSES,
        note="All validated WebSocket book publications are forwarded; this is not a production SLO",
    )
    try:
        code = asyncio.run(run_soak())
    except Exception as exc:
        emit(
            "NOBITEX_SUSTAINED_LIVE_PUBLICATION_SOAK_FAILED",
            error=repr(exc),
            exception_chain=exception_chain(exc),
        )
        return 2
    emit("NOBITEX_SUSTAINED_LIVE_PUBLICATION_SOAK_EXIT", success=(code == 0), exit_code=code)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
