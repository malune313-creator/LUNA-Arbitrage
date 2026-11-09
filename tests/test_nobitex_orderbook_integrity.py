import unittest

from nobitex_orderbook_integrity import (
    OrderBookValidationError,
    validate_order_book,
    validate_snapshot_stream_continuity,
)


def book(last_update=1000, bids=None, asks=None):
    return {
        "status": "ok",
        "lastUpdate": last_update,
        "bids": bids if bids is not None else [["100", "2"], ["99", "1"]],
        "asks": asks if asks is not None else [["101", "3"], ["102", "1"]],
    }


class OrderBookValidationTests(unittest.TestCase):
    def test_valid_book(self):
        result = validate_order_book(book())
        self.assertEqual(result["last_update"], 1000)
        self.assertEqual(result["best_bid"], "100")
        self.assertEqual(result["best_ask"], "101")
        self.assertEqual(result["bid_levels"], 2)

    def test_rejects_empty_side(self):
        with self.assertRaises(OrderBookValidationError):
            validate_order_book(book(bids=[]))

    def test_rejects_non_positive_quantity(self):
        with self.assertRaises(OrderBookValidationError):
            validate_order_book(book(bids=[["100", "0"]]))

    def test_rejects_unsorted_bids(self):
        with self.assertRaises(OrderBookValidationError):
            validate_order_book(book(bids=[["99", "1"], ["100", "2"]]))

    def test_rejects_unsorted_asks(self):
        with self.assertRaises(OrderBookValidationError):
            validate_order_book(book(asks=[["102", "1"], ["101", "3"]]))

    def test_rejects_crossed_book(self):
        with self.assertRaises(OrderBookValidationError):
            validate_order_book(book(asks=[["100", "1"]]))

    def test_rejects_bad_timestamp(self):
        with self.assertRaises(OrderBookValidationError):
            validate_order_book(book(last_update="not-a-time"))

    def test_accepts_non_regressing_ws_publication(self):
        result = validate_snapshot_stream_continuity(book(1000), book(1005))
        self.assertEqual(result["timestamp_gap_ms"], 5)
        self.assertEqual(result["continuity"], "timestamp_non_regression")

    def test_rejects_older_ws_publication(self):
        with self.assertRaisesRegex(OrderBookValidationError, "older than REST"):
            validate_snapshot_stream_continuity(book(1005), book(1000))


if __name__ == "__main__":
    unittest.main()
