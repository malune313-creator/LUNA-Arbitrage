import unittest

from luna_mdi import FailureKind, PathController, PathSpec, PathState

def paths():
    return [PathSpec("ws-primary", 1, frozenset({"orderbook", "trades"})),
            PathSpec("rest-snapshot", 2, frozenset({"orderbook"})),
            PathSpec("tertiary-stream", 3, frozenset({"orderbook", "trades"}))]

class PathControllerTests(unittest.TestCase):
    def test_sequential_failover_is_priority_ordered(self):
        c = PathController("nobitex", "orderbook", paths())
        a = c.report_active_result("ws-primary", valid=False, now=1.0, failure=FailureKind.TIMEOUT)
        b = c.report_active_result("rest-snapshot", valid=False, now=2.0, failure=FailureKind.TRANSPORT)
        self.assertEqual(a.current_path, "rest-snapshot")
        self.assertEqual(b.current_path, "tertiary-stream")

    def test_retry_after_sets_exact_deadline_and_blocks_early_probe(self):
        c = PathController("nobitex", "orderbook", paths())
        c.report_active_result("ws-primary", valid=False, now=1.0, failure=FailureKind.RATE_LIMITED, retry_after_seconds=12.0)
        self.assertEqual(c.snapshot().cooldown_until["ws-primary"], 13.0)
        self.assertIsNone(c.probe_path("ws-primary", valid=True, now=12.9))
        self.assertEqual(c.snapshot().states["ws-primary"], PathState.COOLDOWN)

    def test_cooldown_expiry_and_p1_failback_policy(self):
        c = PathController("nobitex", "orderbook", paths(), failback_successes=2, failback_stability_seconds=2.0)
        c.report_active_result("ws-primary", valid=False, now=0.0, failure=FailureKind.RATE_LIMITED, retry_after_seconds=3.0)
        self.assertIsNone(c.probe_path("ws-primary", valid=True, now=2.9))
        self.assertIsNone(c.probe_path("ws-primary", valid=True, now=3.0))
        t = c.probe_path("ws-primary", valid=True, now=5.0)
        self.assertEqual(t.current_path, "ws-primary")

    def test_policy_blocked_path_is_not_probed(self):
        c = PathController("nobitex", "orderbook", paths())
        c.report_active_result("ws-primary", valid=False, now=1.0, failure=FailureKind.POLICY_BLOCKED)
        self.assertIsNone(c.probe_path("ws-primary", valid=True, now=10.0))
        self.assertEqual(c.snapshot().states["ws-primary"], PathState.POLICY_BLOCKED)

    def test_inactive_probe_does_not_preempt_active_path(self):
        c = PathController("nobitex", "orderbook", paths())
        c.report_active_result("ws-primary", valid=False, now=1.0, failure=FailureKind.TIMEOUT)
        self.assertIsNone(c.probe_path("tertiary-stream", valid=True, now=2.0))
        self.assertEqual(c.active_path, "rest-snapshot")

    def test_active_path_cannot_be_probed_as_standby(self):
        c = PathController("nobitex", "orderbook", paths())
        with self.assertRaises(ValueError):
            c.probe_path("ws-primary", valid=True, now=1.0)

    def test_empty_feed_recovers_on_successful_probe(self):
        c = PathController("nobitex", "orderbook", paths())
        c.report_active_result("ws-primary", valid=False, now=1.0, failure=FailureKind.TIMEOUT)
        c.report_active_result("rest-snapshot", valid=False, now=2.0, failure=FailureKind.TRANSPORT)
        c.report_active_result("tertiary-stream", valid=False, now=3.0, failure=FailureKind.TIMEOUT)
        self.assertIsNone(c.active_path)
        self.assertEqual(c.probe_path("rest-snapshot", valid=True, now=4.0).current_path, "rest-snapshot")

    def test_controller_instances_are_isolated(self):
        a, b = PathController("nobitex", "orderbook", paths()), PathController("wallex", "orderbook", paths())
        a.report_active_result("ws-primary", valid=False, now=1.0, failure=FailureKind.TIMEOUT)
        self.assertEqual(a.active_path, "rest-snapshot")
        self.assertEqual(b.active_path, "ws-primary")

    def test_capability_filtering_and_missing_capability(self):
        c = PathController("nobitex", "trades", paths())
        self.assertEqual(c.report_active_result("ws-primary", valid=False, now=1.0, failure=FailureKind.TIMEOUT).current_path, "tertiary-stream")
        with self.assertRaises(ValueError):
            PathController("nobitex", "candles", paths())

if __name__ == "__main__":
    unittest.main()
