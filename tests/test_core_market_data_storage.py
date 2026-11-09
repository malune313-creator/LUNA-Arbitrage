import tempfile
import unittest
from pathlib import Path

from core_market_data.storage import SQLiteEventStore


class SQLiteEventStoreTests(unittest.TestCase):
    def test_append_and_read_event(self):
        with tempfile.TemporaryDirectory() as directory:
            store = SQLiteEventStore(Path(directory) / "events.sqlite3")
            inserted = store.append_event(
                "orderbook", "nobitex", "BTCIRT", 1000, 1010,
                {"bid": "123.45", "quantity": "0.01"}, "nobitex:1",
            )
            self.assertTrue(inserted)
            rows = store.read_events("nobitex", "BTCIRT")
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]["payload"]["bid"], "123.45")

    def test_idempotency_key_prevents_duplicate(self):
        with tempfile.TemporaryDirectory() as directory:
            store = SQLiteEventStore(Path(directory) / "events.sqlite3")
            args = ("trade", "venue", "BTC/USDT", 1000, 1001, {"price": "10"}, "trade-1")
            self.assertTrue(store.append_event(*args))
            self.assertFalse(store.append_event(*args))
            self.assertEqual(len(store.read_events("venue", "BTC/USDT")), 1)

    def test_read_range_and_deterministic_order(self):
        with tempfile.TemporaryDirectory() as directory:
            store = SQLiteEventStore(Path(directory) / "events.sqlite3")
            store.append_event("trade", "v", "X", 2000, 2010, {"n": "2"}, "2")
            store.append_event("trade", "v", "X", 1000, 1010, {"n": "1"}, "1")
            rows = store.read_events("v", "X", 1000, 1500)
            self.assertEqual([row["payload"]["n"] for row in rows], ["1"])

    def test_reject_invalid_timestamp_and_non_json_payload(self):
        with tempfile.TemporaryDirectory() as directory:
            store = SQLiteEventStore(Path(directory) / "events.sqlite3")
            with self.assertRaises(ValueError):
                store.append_event("trade", "v", "X", 0, 1000, {})
            with self.assertRaises(ValueError):
                store.append_event("trade", "v", "X", 1000, 1000, {"bad": float("nan")})

    def test_in_memory_store_keeps_data_between_operations(self):
        store = SQLiteEventStore(":memory:")
        try:
            self.assertTrue(store.append_event(
                "ticker", "nobitex", "BTCIRT", 1000, 1001,
                {"last": "123"}, "ticker-1",
            ))
            rows = store.read_events("nobitex", "BTCIRT")
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]["payload"]["last"], "123")
        finally:
            store.close()

    def test_file_store_recovers_events_and_idempotency_after_reopen(self):
        with tempfile.TemporaryDirectory() as directory:
            database = Path(directory) / "events.sqlite3"
            args = ("trade", "bitpin", "BTC_IRT", 2000, 2010,
                    {"price": "123.4500", "quantity": "0.01"}, "bitpin:trade:9")
            first = SQLiteEventStore(database)
            self.assertTrue(first.append_event(*args))
            first.close()

            reopened = SQLiteEventStore(database)
            try:
                self.assertFalse(reopened.append_event(*args))
                rows = reopened.read_events("bitpin", "BTC_IRT")
                self.assertEqual(len(rows), 1)
                self.assertEqual(rows[0]["payload"]["price"], "123.4500")
                self.assertEqual(rows[0]["event_key"], "bitpin:trade:9")
            finally:
                reopened.close()

    def test_equal_event_timestamps_keep_insertion_order(self):
        with tempfile.TemporaryDirectory() as directory:
            store = SQLiteEventStore(Path(directory) / "events.sqlite3")
            store.append_event("trade", "v", "X", 1000, 1001, {"n": "first"}, "a")
            store.append_event("trade", "v", "X", 1000, 1002, {"n": "second"}, "b")
            rows = store.read_events("v", "X")
            self.assertEqual(
                [row["payload"]["n"] for row in rows], ["first", "second"]
            )


if __name__ == "__main__":
    unittest.main()
