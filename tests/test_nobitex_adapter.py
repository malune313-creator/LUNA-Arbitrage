import unittest

from nobitex_adapter import normalize_order_book, OrderBookUpdate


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


if __name__ == "__main__":
    unittest.main()
