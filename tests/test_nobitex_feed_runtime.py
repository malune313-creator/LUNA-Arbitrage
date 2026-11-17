import asyncio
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
    def __init__(self, streams, snapshots=None):
        self.streams = list(streams)
        self.snapshots = list(snapshots or [book(1000, "rest")] * len(streams))
        self.calls = 0

    def get_orderbook(self, symbol):
        index = min(self.calls, len(self.snapshots) - 1)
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


class NobitexRuntimeTests(unittest.IsolatedAsyncioTestCase):
    async def test_reconnects_after_stream_failure_and_reconciles_new_snapshot(self):
        adapter = FakeAdapter(
            streams=[
                [book(1010, "websocket"), ConnectionError("socket dropped")],
                [book(2010, "websocket"), book(2020, "websocket")],
            ],
            snapshots=[book(1000, "rest"), book(2000, "rest")],
        )
        store = MemoryStore()
        delays = []
        runtime = NobitexFeedRuntime(
            adapter, store, max_reconnects=1,
            publication_timeout_seconds=1,
            clock_ms=lambda: 3000,
            sleep=lambda delay: delays.append(delay) or asyncio.sleep(0),
            # Keep the test's integrity freshness window deterministic.
        )
        runtime.bridge.pipeline.integrity = StreamIntegrityMonitor(max_age_ms=10000)
        with self.assertRaises(NobitexRuntimeError):
            await runtime.run()
        self.assertEqual(adapter.calls, 2)
        self.assertEqual(runtime.bridge.lifecycle.connection_epoch, 2)
        self.assertEqual(runtime.bridge.lifecycle.state, FeedState.DEGRADED)
        self.assertEqual(delays, [0.5])
        self.assertEqual(len(store.events), 3)

    async def test_sdk_internal_reconnect_forces_fresh_snapshot_and_new_epoch(self):
        adapter = FakeAdapter(
            streams=[
                [book(1010, "websocket"),
                 ConnectionError("Centrifuge transport entered automatic reconnect")],
                [book(2010, "websocket"), book(2020, "websocket")],
            ],
            snapshots=[book(1000, "rest"), book(2000, "rest")],
        )
        store = MemoryStore()
        runtime = NobitexFeedRuntime(
            adapter, store, max_reconnects=1,
            publication_timeout_seconds=1,
            clock_ms=lambda: 3000,
            sleep=lambda delay: asyncio.sleep(0),
        )
        runtime.bridge.pipeline.integrity = StreamIntegrityMonitor(max_age_ms=10000)
        with self.assertRaises(NobitexRuntimeError):
            await runtime.run()
        self.assertEqual(adapter.calls, 2)
        self.assertEqual(runtime.bridge.lifecycle.connection_epoch, 2)
        self.assertEqual(runtime.reconnects_used, 1)
        self.assertEqual(len(store.events), 3)
        self.assertEqual(runtime.bridge.lifecycle.state, FeedState.DEGRADED)

    async def test_exhausted_reconnect_budget_stops_cleanly(self):
        adapter = FakeAdapter(
            streams=[[ConnectionError("connect failed")]],
            snapshots=[book(1000, "rest")],
        )
        runtime = NobitexFeedRuntime(
            adapter, MemoryStore(), max_reconnects=0,
            publication_timeout_seconds=1,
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
            publication_timeout_seconds=1,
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
        )
        store = MemoryStore()
        runtime = NobitexFeedRuntime(
            adapter, store, max_reconnects=1,
            publication_timeout_seconds=1,
            clock_ms=lambda: 3000,
            sleep=lambda delay: asyncio.sleep(0),
        )
        runtime.bridge.pipeline.integrity = StreamIntegrityMonitor(max_age_ms=10000)
        with self.assertRaises(NobitexRuntimeError):
            await runtime.run()
        self.assertEqual(adapter.calls, 2)
        self.assertEqual(runtime.bridge.lifecycle.connection_epoch, 2)
        self.assertEqual(runtime.reconnects_used, 1)
        # One update was persisted before the overflow was observed; after a fresh
        # snapshot, both publications in the new epoch are valid and persisted.
        self.assertEqual(len(store.events), 3)
        self.assertEqual(runtime.bridge.lifecycle.state, FeedState.DEGRADED)

if __name__ == "__main__":
    unittest.main()
