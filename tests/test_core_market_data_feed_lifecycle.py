import unittest

from core_market_data.feed_lifecycle import (
    FeedLifecycle, FeedState, InvalidFeedTransition,
)


class FeedLifecycleTests(unittest.TestCase):
    def test_trust_requires_full_connection_and_reconciliation(self):
        feed = FeedLifecycle("Nobitex", "btCirt")
        self.assertEqual(feed.state, FeedState.STOPPED)
        feed.start()
        feed.on_connected()
        feed.on_subscribing()
        feed.on_subscribed()
        self.assertFalse(feed.may_publish_trusted)
        with self.assertRaises(InvalidFeedTransition):
            feed.mark_live_trusted(False)
        feed.mark_live_trusted(True)
        self.assertTrue(feed.may_publish_trusted)

    def test_disconnect_degrades_and_recovery_increments_epoch(self):
        feed = FeedLifecycle("bitpin", "BTC_IRT")
        first = feed.start()
        self.assertEqual(first.connection_epoch, 1)
        feed.on_connected()
        feed.on_subscribing()
        feed.on_subscribed()
        feed.mark_live_trusted(True)
        feed.degrade("websocket_disconnected")
        self.assertFalse(feed.may_publish_trusted)
        feed.start()
        self.assertEqual(feed.connection_epoch, 2)

    def test_resync_path_requires_reconciliation_again(self):
        feed = FeedLifecycle("ramzinex", "BTCIRT")
        feed.start()
        feed.on_connected()
        feed.on_subscribing()
        feed.on_subscribed()
        feed.mark_live_trusted(True)
        feed.degrade("sequence_gap")
        feed.begin_resync()
        feed.snapshot_ready()
        self.assertFalse(feed.may_publish_trusted)
        feed.mark_live_trusted(True)
        self.assertTrue(feed.may_publish_trusted)

    def test_invalid_transition_is_rejected(self):
        feed = FeedLifecycle("nobitex", "BTCIRT")
        with self.assertRaises(InvalidFeedTransition):
            feed.mark_live_trusted(True)
        with self.assertRaises(InvalidFeedTransition):
            feed.on_connected()

    def test_blocked_feed_cannot_restart_without_operator_stop(self):
        feed = FeedLifecycle("venue", "X")
        feed.start()
        feed.block("unsupported_schema")
        with self.assertRaises(InvalidFeedTransition):
            feed.start()
        feed.stop()
        feed.start()
        self.assertEqual(feed.connection_epoch, 2)

    def test_identity_and_reason_are_validated(self):
        with self.assertRaises(ValueError):
            FeedLifecycle("", "BTC")
        feed = FeedLifecycle("venue", "BTC")
        with self.assertRaises(ValueError):
            feed.transition(FeedState.CONNECTING, " ")


if __name__ == "__main__":
    unittest.main()
