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

    def test_persists_separate_utc_and_monotonic_receive_times(self):
        with tempfile.TemporaryDirectory() as directory:
            store = SQLiteEventStore(Path(directory) / "events.sqlite3")
            book = OrderBook(
                "nobitex", "BTCIRT", 1000,
                (Level("100", "2"),), (Level("102", "3"),),
                source="rest",
            )
            self.assertTrue(persist_order_book(
                store, book, 1010, connection_epoch=1,
                received_monotonic_ns=987654321,
            ))
            payload = store.read_events("nobitex", "BTCIRT")[0]["payload"]
            self.assertEqual(payload["received_at_utc_ms"], 1010)
            self.assertEqual(payload["received_monotonic_ns"], 987654321)

    def test_invalid_monotonic_receive_time_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            store = SQLiteEventStore(Path(directory) / "events.sqlite3")
            book = OrderBook(
                "nobitex", "BTCIRT", 1000,
                (Level("100", "2"),), (Level("102", "3"),),
            )
            for invalid in (0, -1, True, 1.5, "10"):
                with self.subTest(value=invalid):
                    with self.assertRaises(ValueError):
                        persist_order_book(
                            store, book, 1010,
                            received_monotonic_ns=invalid,
                        )

    def test_duplicate_sequence_is_idempotent(self):
        with tempfile.TemporaryDirectory() as directory:
            store = SQLiteEventStore(Path(directory) / "events.sqlite3")
            book = OrderBook("venue", "X", 1000, (Level("10", "1"),),
                             (Level("11", "1"),), sequence=7)
            self.assertTrue(persist_order_book(store, book, 1001))
            self.assertFalse(persist_order_book(store, book, 1002))
            self.assertEqual(len(store.read_events("venue", "X")), 1)

    def test_same_sequence_in_new_connection_epoch_is_not_deduplicated(self):
        with tempfile.TemporaryDirectory() as directory:
            store = SQLiteEventStore(Path(directory) / "events.sqlite3")
            first = OrderBook("venue", "X", 1000, (Level("10", "1"),),
                              (Level("11", "1"),), sequence=7, source="websocket")
            second = OrderBook("venue", "X", 2000, (Level("10", "2"),),
                               (Level("11", "1"),), sequence=7, source="websocket")
            self.assertTrue(persist_order_book(store, first, 1001, connection_epoch=3))
            self.assertTrue(persist_order_book(store, second, 2001, connection_epoch=4))
            rows = store.read_events("venue", "X")
            self.assertEqual(len(rows), 2)
            self.assertEqual(
                [row["event_key"] for row in rows],
                [
                    "venue:X:orderbook:epoch:3:sequence:7",
                    "venue:X:orderbook:epoch:4:sequence:7",
                ],
            )
            self.assertEqual(rows[1]["payload"]["connection_epoch"], 4)

    def test_invalid_connection_epoch_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            store = SQLiteEventStore(Path(directory) / "events.sqlite3")
            book = OrderBook("venue", "X", 1000, (Level("10", "1"),),
                             (Level("11", "1"),), sequence=7)
            for invalid in (0, -1, True, 1.5, "2"):
                with self.subTest(connection_epoch=invalid):
                    with self.assertRaises(ValueError):
                        persist_order_book(store, book, 1001, connection_epoch=invalid)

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
