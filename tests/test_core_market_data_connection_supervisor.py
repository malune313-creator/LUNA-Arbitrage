import unittest

from core_market_data.connection_supervisor import (
    ConnectionSupervisor, RecoveryPolicy,
)
from core_market_data.feed_lifecycle import FeedState, InvalidFeedTransition


def make_live(supervisor, venue, symbol):
    supervisor.start(venue, symbol)
    feed = supervisor.get_feed(venue, symbol)
    feed.on_connected()
    feed.on_subscribing()
    feed.on_subscribed()
    supervisor.mark_trusted(venue, symbol, True)
    return feed


class ConnectionSupervisorTests(unittest.TestCase):
    def test_venue_failure_is_isolated(self):
        supervisor = ConnectionSupervisor(
            RecoveryPolicy(base_delay_seconds=1, max_delay_seconds=8,
                           max_attempts=3, jitter_fraction=0),
        )
        failed = supervisor.register("nobitex", "BTCIRT")
        healthy = supervisor.register("bitpin", "BTC_IRT")
        make_live(supervisor, "nobitex", "BTCIRT")
        make_live(supervisor, "bitpin", "BTC_IRT")

        plan = supervisor.report_failure("nobitex", "BTCIRT", "socket_closed")
        self.assertEqual(plan.delay_seconds, 1)
        self.assertEqual(failed.state, FeedState.DEGRADED)
        self.assertEqual(healthy.state, FeedState.LIVE_TRUSTED)
        self.assertTrue(healthy.may_publish_trusted)

    def test_exponential_backoff_is_capped(self):
        supervisor = ConnectionSupervisor(
            RecoveryPolicy(base_delay_seconds=2, max_delay_seconds=5,
                           max_attempts=4, jitter_fraction=0),
        )
        supervisor.register("bitpin", "BTC_IRT")
        supervisor.start("bitpin", "BTC_IRT")
        feed = supervisor.get_feed("bitpin", "BTC_IRT")
        feed.on_connected()
        plans = [
            supervisor.report_failure("bitpin", "BTC_IRT", "connection_lost")
        ]
        supervisor.begin_reconnect("bitpin", "BTC_IRT")
        feed.on_connected()
        plans.append(supervisor.report_failure("bitpin", "BTC_IRT", "connection_lost"))
        self.assertEqual([p.delay_seconds for p in plans], [2, 4])

    def test_retry_exhaustion_blocks_only_affected_feed(self):
        supervisor = ConnectionSupervisor(
            RecoveryPolicy(max_attempts=1, jitter_fraction=0),
        )
        supervisor.register("ramzinex", "BTCIRT")
        supervisor.register("nobitex", "BTCIRT")
        supervisor.start("ramzinex", "BTCIRT")
        supervisor.get_feed("ramzinex", "BTCIRT").on_connected()
        supervisor.report_failure("ramzinex", "BTCIRT", "timeout")
        supervisor.begin_reconnect("ramzinex", "BTCIRT")
        supervisor.get_feed("ramzinex", "BTCIRT").on_connected()
        plan = supervisor.report_failure("ramzinex", "BTCIRT", "timeout")
        self.assertTrue(plan.exhausted)
        self.assertEqual(supervisor.get_feed("ramzinex", "BTCIRT").state,
                         FeedState.BLOCKED)
        self.assertEqual(supervisor.get_feed("nobitex", "BTCIRT").state,
                         FeedState.STOPPED)

    def test_successful_reconciliation_resets_retry_counter(self):
        supervisor = ConnectionSupervisor(
            RecoveryPolicy(max_attempts=2, jitter_fraction=0),
        )
        supervisor.register("nobitex", "BTCIRT")
        feed = supervisor.get_feed("nobitex", "BTCIRT")
        supervisor.start("nobitex", "BTCIRT")
        feed.on_connected()
        supervisor.report_failure("nobitex", "BTCIRT", "timeout")
        supervisor.begin_reconnect("nobitex", "BTCIRT")
        feed.on_connected()
        feed.on_subscribing()
        feed.on_subscribed()
        supervisor.mark_trusted("nobitex", "BTCIRT", True)
        self.assertEqual(supervisor.health_snapshot()[0]["recovery_attempts"], 0)

    def test_unknown_feed_and_bad_reason_are_rejected(self):
        supervisor = ConnectionSupervisor()
        with self.assertRaises(KeyError):
            supervisor.get_feed("unknown", "BTC")
        supervisor.register("nobitex", "BTCIRT")
        with self.assertRaises(ValueError):
            supervisor.report_failure("nobitex", "BTCIRT", " ")

    def test_public_and_authenticated_routes_are_independent(self):
        supervisor = ConnectionSupervisor(RecoveryPolicy(jitter_fraction=0))
        public = supervisor.register("ramzinex", "BTCIRT", "public", "rest")
        authenticated = supervisor.register("ramzinex", "BTCIRT", "authenticated", "rest")
        self.assertIsNot(public, authenticated)

        supervisor.start("ramzinex", "BTCIRT", "public", "rest")
        public.on_connected()
        supervisor.start("ramzinex", "BTCIRT", "authenticated", "rest")
        authenticated.on_connected()

        plan = supervisor.report_failure(
            "ramzinex", "BTCIRT", "http_503", "public", "rest"
        )
        self.assertEqual(plan.access_path, "public")
        self.assertEqual(public.state, FeedState.DEGRADED)
        self.assertEqual(authenticated.state, FeedState.CONNECTED)
        self.assertEqual(
            supervisor.get_feed("ramzinex", "BTCIRT", "authenticated", "rest").state,
            FeedState.CONNECTED,
        )

    def test_public_rest_and_public_websocket_are_independent_routes(self):
        supervisor = ConnectionSupervisor()
        rest = supervisor.register("ramzinex", "BTCIRT", "public", "rest")
        websocket = supervisor.register("ramzinex", "BTCIRT", "public", "websocket")
        self.assertIsNot(rest, websocket)
        snapshot = supervisor.health_snapshot()
        self.assertEqual({item["transport"] for item in snapshot}, {"rest", "websocket"})

    def test_route_identity_validation_and_duplicate_detection(self):
        supervisor = ConnectionSupervisor()
        supervisor.register("ramzinex", "BTCIRT", "public", "rest")
        with self.assertRaises(ValueError):
            supervisor.register("ramzinex", "BTCIRT", "PUBLIC", "REST")
        with self.assertRaises(ValueError):
            supervisor.register("ramzinex", "BTCIRT", "unknown", "rest")
        with self.assertRaises(ValueError):
            supervisor.register("ramzinex", "BTCIRT", "public", "udp")

    def test_incident_contains_route_provenance(self):
        supervisor = ConnectionSupervisor(RecoveryPolicy(jitter_fraction=0))
        supervisor.register("ramzinex", "BTCIRT", "authenticated", "rest")
        supervisor.start("ramzinex", "BTCIRT", "authenticated", "rest")
        supervisor.get_feed("ramzinex", "BTCIRT", "authenticated", "rest").on_connected()
        plan = supervisor.report_failure(
            "ramzinex", "BTCIRT", "auth_expired", "authenticated", "rest"
        )
        self.assertEqual(plan.access_path, "authenticated")
        self.assertEqual(supervisor.incidents[0].access_path, "authenticated")
        self.assertEqual(supervisor.incidents[0].transport, "rest")

    def test_incidents_and_health_are_read_only_snapshots(self):
        supervisor = ConnectionSupervisor(
            RecoveryPolicy(jitter_fraction=0),
        )
        supervisor.register("nobitex", "BTCIRT")
        supervisor.start("nobitex", "BTCIRT")
        supervisor.get_feed("nobitex", "BTCIRT").on_connected()
        supervisor.report_failure("nobitex", "BTCIRT", "ws_disconnect")
        self.assertEqual(len(supervisor.incidents), 1)
        self.assertEqual(supervisor.health_snapshot()[0]["state"], "DEGRADED")


if __name__ == "__main__":
    unittest.main()
