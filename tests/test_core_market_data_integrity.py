import unittest

from core_market_data.integrity import StreamIntegrityMonitor


class StreamIntegrityMonitorTests(unittest.TestCase):
    def test_accepts_fresh_monotonic_event(self):
        monitor = StreamIntegrityMonitor(max_future_skew_ms=1000)
        result = monitor.observe(1000, 1100, 10)
        self.assertTrue(result.accepted)
        self.assertEqual(result.reason, "ok")

    def test_accepts_old_book_timestamp_when_market_is_quiet(self):
        monitor = StreamIntegrityMonitor()
        result = monitor.observe(1000, 160000, None)
        self.assertTrue(result.accepted)
        self.assertFalse(result.future_dated)

    def test_rejects_implausible_future_timestamp(self):
        monitor = StreamIntegrityMonitor(max_future_skew_ms=500)
        result = monitor.observe(1600, 1000, 1)
        self.assertFalse(result.accepted)
        self.assertTrue(result.future_dated)
        self.assertEqual(result.reason, "future_timestamp")

    def test_rejects_timestamp_regression(self):
        monitor = StreamIntegrityMonitor()
        monitor.observe(2000, 2001, 10)
        result = monitor.observe(1999, 2002, 11)
        self.assertFalse(result.accepted)
        self.assertTrue(result.timestamp_regression)

    def test_rejects_sequence_gap_by_default_without_advancing_state(self):
        monitor = StreamIntegrityMonitor()
        monitor.observe(1000, 1001, 10)
        result = monitor.observe(1001, 1002, 13)
        self.assertFalse(result.accepted)
        self.assertEqual(result.sequence_gap, 2)
        self.assertEqual(result.reason, "sequence_gap")
        self.assertEqual(monitor.last_sequence, 10)

    def test_sparse_sequence_can_be_reported_explicitly(self):
        monitor = StreamIntegrityMonitor(reject_sequence_gaps=False)
        monitor.observe(1000, 1001, 10)
        result = monitor.observe(1001, 1002, 13)
        self.assertTrue(result.accepted)
        self.assertEqual(result.sequence_gap, 2)
        self.assertEqual(result.reason, "sequence_gap")
        self.assertEqual(monitor.last_sequence, 13)

    def test_gap_policy_must_be_boolean(self):
        with self.assertRaises(ValueError):
            StreamIntegrityMonitor(reject_sequence_gaps="yes")

    def test_rejects_duplicate_and_sequence_regression(self):
        monitor = StreamIntegrityMonitor()
        monitor.observe(1000, 1001, 10)
        duplicate = monitor.observe(1000, 1002, 10)
        regression = monitor.observe(1001, 1003, 9)
        self.assertTrue(duplicate.duplicate)
        self.assertFalse(duplicate.accepted)
        self.assertTrue(regression.sequence_regression)
        self.assertFalse(regression.accepted)

    def test_same_sequence_with_newer_timestamp_is_still_duplicate(self):
        monitor = StreamIntegrityMonitor()
        monitor.observe(1000, 1001, 10)
        result = monitor.observe(1010, 1011, 10)
        self.assertTrue(result.duplicate)
        self.assertFalse(result.accepted)
        self.assertEqual(monitor.last_timestamp_ms, 1000)

    def test_requires_sequence_when_configured(self):
        monitor = StreamIntegrityMonitor(require_sequence=True)
        with self.assertRaises(ValueError):
            monitor.observe(1000, 1001)

    def test_reset_clears_state(self):
        monitor = StreamIntegrityMonitor()
        monitor.observe(1000, 1001, 5)
        monitor.reset()
        result = monitor.observe(900, 901, 1)
        self.assertTrue(result.accepted)


if __name__ == "__main__":
    unittest.main()
