import asyncio
import unittest

from tools.nobitex_runtime_live_publication_soak import CountingPublicAdapter


class FakeDelegate:
    def __init__(self):
        self.rest_calls = 0

    def get_orderbook(self, symbol):
        self.rest_calls += 1
        if symbol == "FAIL":
            raise ConnectionError("simulated REST failure")
        return {"symbol": symbol}

    async def stream_orderbook(self, symbol, on_state=None):
        if on_state is not None:
            on_state("connected")
        yield {"symbol": symbol, "timestamp": 1}
        yield {"symbol": symbol, "timestamp": 2}


class CountingPublicAdapterTests(unittest.IsolatedAsyncioTestCase):
    async def test_stream_forwards_every_publication_unchanged(self):
        delegate = FakeDelegate()
        adapter = CountingPublicAdapter(delegate)
        received = [
            update async for update in adapter.stream_orderbook("BTCIRT")
        ]
        self.assertEqual(received, [
            {"symbol": "BTCIRT", "timestamp": 1},
            {"symbol": "BTCIRT", "timestamp": 2},
        ])
        self.assertEqual(adapter.stream_attempts, 1)
        self.assertEqual(adapter.forwarded_publications, 2)

    async def test_rest_success_and_failure_counters_are_truthful(self):
        adapter = CountingPublicAdapter(FakeDelegate())
        self.assertEqual(adapter.get_orderbook("BTCIRT"), {"symbol": "BTCIRT"})
        with self.assertRaisesRegex(ConnectionError, "simulated REST failure"):
            adapter.get_orderbook("FAIL")
        self.assertEqual(adapter.rest_calls, 2)
        self.assertEqual(adapter.rest_successes, 1)
        self.assertEqual(adapter.rest_failures, 1)

    async def test_stream_failure_is_not_swallowed_or_counted_as_publication(self):
        class FailingDelegate(FakeDelegate):
            async def stream_orderbook(self, symbol, on_state=None):
                yield {"symbol": symbol, "timestamp": 1}
                raise ConnectionError("stream lost")

        adapter = CountingPublicAdapter(FailingDelegate())
        stream = adapter.stream_orderbook("BTCIRT")
        self.assertEqual(await anext(stream), {"symbol": "BTCIRT", "timestamp": 1})
        with self.assertRaisesRegex(ConnectionError, "stream lost"):
            await anext(stream)
        self.assertEqual(adapter.forwarded_publications, 1)


if __name__ == "__main__":
    unittest.main()
