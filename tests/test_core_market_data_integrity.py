import unittest

from core_market_data.integrity import StreamIntegrityMonitor


class StreamIntegrityMonitorTests(unittest.TestCase):
    def test_accepts_fresh_monotonic_event(self):
        monitor = StreamIntegrityMonitor(max_age_ms=1000)
        result = monitor.observe(1000, 1100, 10)
        self.assertTrue(result.accepted)
        self.assertEqual(result.reason, "ok")

    def test_rejects_stale_event(self):
        monitor = StreamIntegrityMonitor(max_age_ms=500)
        result = monitor.observe(1000, 1600, 1)
        self.assertFalse(result.accepted)
        self.assertTrue(result.stale)

    def test_rejects_timestamp_regression(self):
        monitor = StreamIntegrityMonitor()
        monitor.observe(2000, 2001, 10)
        result = monitor.observe(1999, 2002, 11)
        self.assertFalse(result.accepted)
        self.assertTrue(result.timestamp_regression)

    def test_detects_sequence_gap_without_silent_acceptance_claim(self):
        monitor = StreamIntegrityMonitor()
        monitor.observe(1000, 1001, 10)
        result = monitor.observe(1001, 1002, 13)
        self.assertTrue(result.accepted)
        self.assertEqual(result.sequence_gap, 2)
        self.assertEqual(result.reason, "sequence_gap")

    def test_rejects_duplicate_and_sequence_regression(self):
        monitor = StreamIntegrityMonitor()
        monitor.observe(1000, 1001, 10)
        duplicate = monitor.observe(1000, 1002, 10)
        regression = monitor.observe(1001, 1003, 9)
        self.assertTrue(duplicate.duplicate)
        self.assertFalse(duplicate.accepted)
        self.assertTrue(regression.sequence_regression)
        self.assertFalse(regression.accepted)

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
