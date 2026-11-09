import tempfile
import unittest
from pathlib import Path

from core_market_data.models import Level, OrderBook
from core_market_data.storage import SQLiteEventStore
from core_market_data.ingestion import persist_order_book


class OrderBookIngestionTests(unittest.TestCase):
    def test_validated_snapshot_is_persisted(self):
        with tempfile.TemporaryDirectory() as directory:
            store = SQLiteEventStore(Path(directory) / "events.sqlite3")
            book = OrderBook(
                "nobitex", "BTCIRT", 1000,
                (Level("100", "2"),), (Level("102", "3"),),
                sequence=55, source="websocket",
            )
            self.assertTrue(persist_order_book(store, book, 1010))
            row = store.read_events("nobitex", "BTCIRT")[0]
            self.assertEqual(row["event_type"], "orderbook")
            self.assertEqual(row["payload"]["bids"][0]["price"], "100")
            self.assertEqual(row["event_key"], "nobitex:BTCIRT:orderbook:55")

    def test_duplicate_sequence_is_idempotent(self):
        with tempfile.TemporaryDirectory() as directory:
            store = SQLiteEventStore(Path(directory) / "events.sqlite3")
            book = OrderBook("venue", "X", 1000, (Level("10", "1"),),
                             (Level("11", "1"),), sequence=7)
            self.assertTrue(persist_order_book(store, book, 1001))
            self.assertFalse(persist_order_book(store, book, 1002))
            self.assertEqual(len(store.read_events("venue", "X")), 1)

    def test_invalid_book_is_not_persisted(self):
        with tempfile.TemporaryDirectory() as directory:
            store = SQLiteEventStore(Path(directory) / "events.sqlite3")
            book = OrderBook("venue", "X", 1000, (Level("12", "1"),),
                             (Level("11", "1"),))
            with self.assertRaises(ValueError):
                persist_order_book(store, book, 1001)
            self.assertEqual(store.read_events("venue", "X"), [])


if __name__ == "__main__":
    unittest.main()
