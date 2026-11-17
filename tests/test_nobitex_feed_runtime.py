import asyncio
import contextlib
import unittest
from dataclasses import dataclass

from core_market_data.feed_lifecycle import FeedState
from core_market_data.integrity import StreamIntegrityMonitor
from tools.nobitex_feed_runtime import NobitexFeedRuntime, NobitexRuntimeError
from tools.nobitex_adapter import QueueOverflowError


@dataclass(frozen=True)
class Update:
    venue: str
    symbol: str
    timestamp_ms: int
    bids: tuple
    asks: tuple
    last_trade_price: object
    source: str
    stream_offset: object = None


def book(ts, source):
    return Update(
        "nobitex", "BTCIRT", ts,
        (("100", "2"), ("99", "1")),
        (("101", "3"), ("102", "1")),
        None, source, None,
    )


class MemoryStore:
    def __init__(self):
        self.events = []

    def append_event(self, **event):
        self.events.append(event)
        return True


class FakeAdapter:
    def __init__(self, streams, snapshots=None, block_after=()):
        self.streams = list(streams)
        self.snapshots = list(snapshots or [book(1000, "rest")] * len(streams))
        self.block_after = set(block_after)
        self.end_events = [asyncio.Event() for _ in streams]
        self.calls = 0
        self.rest_calls = 0

    def get_orderbook(self, symbol):
        index = min(self.rest_calls, len(self.snapshots) - 1)
        self.rest_calls += 1
        return self.snapshots[index]

    async def stream_orderbook(self, symbol, on_state=None):
        index = self.calls
        self.calls += 1
        if on_state is not None:
            on_state("connected")
            on_state("subscribing")
            on_state("subscribed")
        for item in self.streams[index]:
            if isinstance(item, Exception):
                raise item
            yield item
        if index in self.block_after:
            await self.end_events[index].wait()


async def wait_until(predicate, timeout=2.0):
    loop = asyncio.get_running_loop()
    deadline = loop.time() + timeout
    while not predicate():
        if loop.time() >= deadline:
            raise TimeoutError("test condition was not reached")
        await asyncio.sleep(0.001)


class NobitexRuntimeTests(unittest.IsolatedAsyncioTestCase):
    async def _run_until_recovered_then_end(self, adapter, runtime, store):
        task = asyncio.create_task(runtime.run())
        await wait_until(
            lambda: runtime.bridge.lifecycle.state == FeedState.LIVE_TRUSTED
            and len(store.events) >= 3
            and adapter.calls >= 2
        )
        adapter.end_events[1].set()
        with self.assertRaises(NobitexRuntimeError):
            await task

    async def test_reconnects_after_stream_failure_and_reconciles_new_snapshot(self):
        adapter = FakeAdapter(
            streams=[
                [book(1010, "websocket"), ConnectionError("socket dropped")],
                [book(2010, "websocket"), book(2020, "websocket")],
            ],
            snapshots=[book(1000, "rest"), book(2000, "rest")],
            block_after={1},
        )
        store = MemoryStore()
        delays = []
        runtime = NobitexFeedRuntime(
            adapter, store, max_reconnects=1,
            subscription_timeout_seconds=1,
            clock_ms=lambda: 3000,
            sleep=lambda delay: delays.append(delay) or asyncio.sleep(0),
        )
        runtime.bridge.pipeline.integrity = StreamIntegrityMonitor(max_future_skew_ms=10000)
        await self._run_until_recovered_then_end(adapter, runtime, store)
        self.assertEqual(adapter.calls, 2)
        self.assertEqual(runtime.bridge.lifecycle.connection_epoch, 2)
        self.assertEqual(runtime.bridge.lifecycle.state, FeedState.DEGRADED)
        self.assertEqual(delays, [0.5])
        self.assertEqual(len(store.events), 3)
        self.assertEqual(store.events[0]["event_timestamp_ms"], 2000)

    async def test_sdk_internal_reconnect_forces_fresh_snapshot_and_new_epoch(self):
        adapter = FakeAdapter(
            streams=[
                [book(1010, "websocket"),
                 ConnectionError("Centrifuge transport entered automatic reconnect")],
                [book(2010, "websocket"), book(2020, "websocket")],
            ],
            snapshots=[book(1000, "rest"), book(2000, "rest")],
            block_after={1},
        )
        store = MemoryStore()
        runtime = NobitexFeedRuntime(
            adapter, store, max_reconnects=1,
            subscription_timeout_seconds=1,
            clock_ms=lambda: 3000,
            sleep=lambda delay: asyncio.sleep(0),
        )
        runtime.bridge.pipeline.integrity = StreamIntegrityMonitor(max_future_skew_ms=10000)
        await self._run_until_recovered_then_end(adapter, runtime, store)
        self.assertEqual(adapter.calls, 2)
        self.assertEqual(runtime.bridge.lifecycle.connection_epoch, 2)
        self.assertEqual(runtime.reconnects_used, 1)
        self.assertEqual(len(store.events), 3)

    async def test_exhausted_reconnect_budget_stops_cleanly(self):
        adapter = FakeAdapter(
            streams=[[]],
            snapshots=[book(1000, "rest")],
        )
        runtime = NobitexFeedRuntime(
            adapter, MemoryStore(), max_reconnects=0,
            subscription_timeout_seconds=1,
        )
        with self.assertRaisesRegex(NobitexRuntimeError, "0 reconnect attempts"):
            await runtime.run()

    async def test_permanent_schema_error_is_not_retried(self):
        adapter = FakeAdapter(
            streams=[[ValueError("malformed order book")], [book(2010, "websocket")]],
            snapshots=[book(1000, "rest"), book(2000, "rest")],
        )
        runtime = NobitexFeedRuntime(
            adapter, MemoryStore(), max_reconnects=3,
            subscription_timeout_seconds=1,
        )
        with self.assertRaisesRegex(NobitexRuntimeError, "non-retryable"):
            await runtime.run()
        self.assertEqual(adapter.calls, 1)
        self.assertEqual(runtime.reconnects_used, 0)
        self.assertEqual(runtime.bridge.lifecycle.state, FeedState.DEGRADED)

    async def test_invalid_reconnect_configuration_rejected(self):
        with self.assertRaises(ValueError):
            NobitexFeedRuntime(FakeAdapter([[]]), MemoryStore(), max_reconnects=-1)

    async def test_queue_overflow_forces_new_epoch_and_fresh_snapshot(self):
        adapter = FakeAdapter(
            streams=[
                [book(1010, "websocket"), QueueOverflowError("queue overflow; resync required")],
                [book(2010, "websocket"), book(2020, "websocket")],
            ],
            snapshots=[book(1000, "rest"), book(2000, "rest")],
            block_after={1},
        )
        store = MemoryStore()
        runtime = NobitexFeedRuntime(
            adapter, store, max_reconnects=1,
            subscription_timeout_seconds=1,
            clock_ms=lambda: 3000,
            sleep=lambda delay: asyncio.sleep(0),
        )
        runtime.bridge.pipeline.integrity = StreamIntegrityMonitor(max_future_skew_ms=10000)
        await self._run_until_recovered_then_end(adapter, runtime, store)
        self.assertEqual(adapter.calls, 2)
        self.assertEqual(runtime.bridge.lifecycle.connection_epoch, 2)
        self.assertEqual(runtime.reconnects_used, 1)
        self.assertEqual(len(store.events), 3)
        self.assertEqual(runtime.bridge.lifecycle.state, FeedState.DEGRADED)

    async def test_anti_entropy_mismatch_revokes_trust_without_publication(self):
        divergent = Update(
            "nobitex", "BTCIRT", 1020,
            (("100", "9"), ("99", "1")),
            (("101", "3"), ("102", "1")),
            None, "rest", None,
        )
        adapter = FakeAdapter(
            streams=[[]],
            snapshots=[book(1000, "rest"), book(1010, "rest"), divergent],
            block_after={0},
        )
        store = MemoryStore()
        runtime = NobitexFeedRuntime(
            adapter, store, max_reconnects=0,
            subscription_timeout_seconds=1,
            anti_entropy_interval_seconds=0.01,
        )
        with self.assertRaises(NobitexRuntimeError):
            await runtime.run()
        self.assertEqual(adapter.rest_calls, 3)
        self.assertEqual(runtime.bridge.lifecycle.state, FeedState.DEGRADED)
        self.assertEqual(len(store.events), 1)
        self.assertEqual(store.events[0]["event_timestamp_ms"], 1010)

    async def test_quiet_market_remains_trusted_without_publications(self):
        adapter = FakeAdapter(
            streams=[[]],
            snapshots=[book(1000, "rest"), book(2000, "rest")],
            block_after={0},
        )
        store = MemoryStore()
        runtime = NobitexFeedRuntime(
            adapter, store, max_reconnects=2,
            subscription_timeout_seconds=1,
            anti_entropy_interval_seconds=0.01,
            clock_ms=lambda: 2000,
            clock_monotonic_ns=lambda: 987654321,
        )
        task = asyncio.create_task(runtime.run())
        try:
            await wait_until(
                lambda: runtime.bridge.lifecycle.state == FeedState.LIVE_TRUSTED
                and len(store.events) == 1
            )
            await asyncio.sleep(0.05)
            self.assertEqual(runtime.bridge.lifecycle.state, FeedState.LIVE_TRUSTED)
            self.assertEqual(runtime.reconnects_used, 0)
            self.assertEqual(adapter.calls, 1)
            self.assertEqual(store.events[0]["event_timestamp_ms"], 2000)
            self.assertEqual(store.events[0]["payload"]["received_at_utc_ms"], 2000)
            self.assertEqual(store.events[0]["payload"]["received_monotonic_ns"], 987654321)
        finally:
            task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await task


if __name__ == "__main__":
    unittest.main()
