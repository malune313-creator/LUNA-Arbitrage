import unittest

from luna_mdi import FailureKind, PathController, PathSpec


def paths():
    return [
        PathSpec("ws-primary", 1, frozenset({"orderbook", "trades"})),
        PathSpec("rest-snapshot", 2, frozenset({"orderbook"})),
        PathSpec("tertiary-stream", 3, frozenset({"orderbook", "trades"})),
    ]


class PathControllerTests(unittest.TestCase):
    def test_sequential_failover_is_priority_ordered(self):
        c = PathController("nobitex", "orderbook", paths())
        self.assertEqual(c.active_path, "ws-primary")
        t1 = c.report_active_result(
            "ws-primary", valid=False, now=1.0, failure=FailureKind.TIMEOUT
        )
        self.assertEqual(t1.current_path, "rest-snapshot")
        t2 = c.report_active_result(
            "rest-snapshot", valid=False, now=2.0, failure=FailureKind.TRANSPORT
        )
        self.assertEqual(t2.current_path, "tertiary-stream")

    def test_policy_blocked_path_is_not_retried_or_selected(self):
        c = PathController("nobitex", "orderbook", paths())
        t = c.report_active_result(
            "ws-primary", valid=False, now=1.0, failure=FailureKind.POLICY_BLOCKED
        )
        self.assertEqual(t.current_path, "rest-snapshot")
        self.assertEqual(c.snapshot().states["ws-primary"].value, "POLICY_BLOCKED")

    def test_failback_requires_success_streak_and_stability_window(self):
        c = PathController(
            "nobitex", "orderbook", paths(),
            failback_successes=3, failback_stability_seconds=5.0,
        )
        c.report_active_result(
            "ws-primary", valid=False, now=0.0, failure=FailureKind.TIMEOUT
        )
        self.assertIsNone(c.probe_primary(valid=True, now=0.0))
        self.assertIsNone(c.probe_primary(valid=True, now=1.0))
        transition = c.probe_primary(valid=True, now=5.0)
        self.assertEqual(transition.current_path, "ws-primary")
        self.assertEqual(c.active_path, "ws-primary")

    def test_failed_probe_resets_recovery_streak(self):
        c = PathController("nobitex", "orderbook", paths())
        c.report_active_result(
            "ws-primary", valid=False, now=1.0, failure=FailureKind.TIMEOUT
        )
        c.probe_primary(valid=True, now=2.0)
        c.probe_primary(valid=False, now=3.0)
        self.assertIsNone(c.probe_primary(valid=True, now=4.0))
        self.assertEqual(c.snapshot().p1_success_streak, 1)

    def test_controller_instances_are_isolated(self):
        a = PathController("nobitex", "orderbook", paths())
        b = PathController("wallex", "orderbook", paths())
        a.report_active_result(
            "ws-primary", valid=False, now=1.0, failure=FailureKind.TIMEOUT
        )
        self.assertEqual(a.active_path, "rest-snapshot")
        self.assertEqual(b.active_path, "ws-primary")

    def test_paths_without_capability_are_excluded(self):
        c = PathController("nobitex", "trades", paths())
        self.assertEqual(c.active_path, "ws-primary")
        t = c.report_active_result(
            "ws-primary", valid=False, now=1.0, failure=FailureKind.TIMEOUT
        )
        self.assertEqual(t.current_path, "tertiary-stream")

    def test_missing_capability_fails_closed(self):
        with self.assertRaises(ValueError):
            PathController("nobitex", "candles", paths())


if __name__ == "__main__":
    unittest.main()
