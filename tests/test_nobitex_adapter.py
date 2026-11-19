import asyncio
import unittest
from types import SimpleNamespace

from nobitex_adapter import normalize_order_book, OrderBookUpdate, QueueOverflowError, _SubscriptionEvents, NobitexAdapter, WEBSOCKET_URL


class NobitexAdapterEndpointContractTests(unittest.TestCase):
    def test_production_websocket_hostname_matches_current_announcement(self):
        self.assertEqual(
            WEBSOCKET_URL,
            "wss://wss.nobitex.ir/connection/websocket",
        )


class NobitexAdapterNormalizationTests(unittest.TestCase):
    def setUp(self):
        self.payload = {
            "status": "ok",
            "lastUpdate": 1700000000123,
            "lastTradePrice": "100.5",
            "bids": [["100", "2.5"], ["99", "1"]],
            "asks": [["101", "3"], ["102", "1.25"]],
        }

    def test_rest_normalization(self):
        update = normalize_order_book(self.payload, "btCirt", "rest")
        self.assertIsInstance(update, OrderBookUpdate)
        self.assertEqual(update.venue, "nobitex")
        self.assertEqual(update.symbol, "BTCIRT")
        self.assertEqual(update.timestamp_ms, 1700000000123)
        self.assertEqual(update.source, "rest")
        self.assertEqual(update.bids[0], ("100", "2.5"))
        self.assertEqual(update.asks[0], ("101", "3"))
        self.assertEqual(update.last_trade_price, "100.5")
        self.assertIsNone(update.stream_offset)

    def test_websocket_offset_preserved(self):
        update = normalize_order_book(self.payload, "BTCIRT", "websocket", 12345)
        self.assertEqual(update.stream_offset, 12345)

    def test_invalid_payload_rejected(self):
        bad = dict(self.payload)
        bad["asks"] = []
        with self.assertRaises(ValueError):
            normalize_order_book(bad, "BTCIRT", "websocket")

class NobitexAdapterQueueTests(unittest.IsolatedAsyncioTestCase):
    async def test_publication_queue_is_bounded_and_overflow_is_explicit(self):
        payload = {
            "status": "ok",
            "lastUpdate": 1700000000123,
            "bids": [["100", "2"]],
            "asks": [["101", "3"]],
        }
        queue = asyncio.Queue(maxsize=1)
        errors = asyncio.Queue()
        events = _SubscriptionEvents("BTCIRT", queue, errors)
        publication = SimpleNamespace(data=payload, offset=1)
        await events.on_publication(SimpleNamespace(pub=publication))
        await events.on_publication(SimpleNamespace(pub=publication))
        self.assertEqual(queue.qsize(), 1)
        error = errors.get_nowait()
        self.assertIsInstance(error, QueueOverflowError)
        self.assertIn("resync required", str(error))

    async def test_adapter_rejects_invalid_queue_capacity(self):
        for invalid in (0, -1, True, 1.5):
            with self.subTest(invalid=invalid):
                with self.assertRaises(ValueError):
                    NobitexAdapter(queue_maxsize=invalid)

if __name__ == "__main__":
    unittest.main()
