import unittest
from types import SimpleNamespace

from core_market_data.adapters import nobitex_update_to_order_book


class NobitexBridgeTests(unittest.TestCase):
    def test_maps_publication_to_canonical_orderbook(self):
        update = SimpleNamespace(
            venue="nobitex", symbol="BTCIRT", timestamp_ms=1000,
            bids=(("99", "1.2"),), asks=(("101", "2.3"),),
            stream_offset=77, source="websocket",
        )
        book = nobitex_update_to_order_book(update)
        self.assertEqual(book.venue, "nobitex")
        self.assertEqual(book.bids[0].price, "99")
        self.assertEqual(book.asks[0].quantity, "2.3")
        self.assertIsNone(book.sequence)
        self.assertEqual(book.transport_offset, 77)

    def test_rejects_other_venue(self):
        update = SimpleNamespace(venue="other")
        with self.assertRaises(ValueError):
            nobitex_update_to_order_book(update)


if __name__ == "__main__":
    unittest.main()
