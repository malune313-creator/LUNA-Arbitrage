import unittest

from core_market_data.feed_lifecycle import FeedLifecycle, FeedState, InvalidFeedTransition
from core_market_data.feed_pipeline import FeedPipeline
from core_market_data.integrity import StreamIntegrityMonitor
from core_market_data.models import Level, OrderBook


class MemoryStore:
    def __init__(self):
        self.events = []

    def append_event(self, **event):
        self.events.append(event)
        return True


def book(timestamp, sequence, bid_quantity="1", venue="nobitex", symbol="BTCIRT", source="websocket"):
    return OrderBook(
        venue, symbol, timestamp,
        (Level("100", bid_quantity),), (Level("101", "2"),),
        sequence=sequence, source=source,
    )


def syncing_feed():
    lifecycle = FeedLifecycle("Nobitex", "btCirt")
    lifecycle.start()
    lifecycle.on_connected()
    lifecycle.on_subscribing()
    lifecycle.on_subscribed()
    return lifecycle


class FeedPipelineTests(unittest.TestCase):
    def setUp(self):
        self.store = MemoryStore()
        self.lifecycle = syncing_feed()
        self.pipeline = FeedPipeline(
            self.lifecycle, self.store,
            integrity=StreamIntegrityMonitor(max_future_skew_ms=1000),
        )
        self.assertTrue(self.pipeline.install_snapshot(
            book(1000, 10, source="rest"), 1001, reconciliation_passed=True
        ))

    def test_persists_only_trusted_update_with_active_epoch(self):
        update = book(1010, 11)
        self.assertTrue(self.pipeline.accept_update(update, 1011))
        self.assertEqual(len(self.store.events), 2)
        event = self.store.events[1]
        self.assertEqual(event["payload"]["connection_epoch"], 1)
        self.assertEqual(
            event["event_key"],
            "nobitex:BTCIRT:orderbook:epoch:1:sequence:11",
        )

    def test_sequence_gap_degrades_and_is_not_persisted(self):
        self.assertFalse(self.pipeline.accept_update(book(1010, 13), 1011))
        self.assertEqual(self.lifecycle.state, FeedState.DEGRADED)
        self.assertEqual(len(self.store.events), 1)

    def test_duplicate_degrades_and_is_not_persisted(self):
        self.assertTrue(self.pipeline.accept_update(book(1010, 11), 1011))
        self.assertFalse(self.pipeline.accept_update(book(1010, 11), 1012))
        self.assertEqual(self.lifecycle.state, FeedState.DEGRADED)
        self.assertEqual(len(self.store.events), 2)

    def test_reused_sequence_with_newer_timestamp_is_rejected(self):
        self.assertTrue(self.pipeline.accept_update(book(1010, 11), 1011))
        self.assertFalse(self.pipeline.accept_update(book(1020, 11), 1021))
        self.assertEqual(self.lifecycle.state, FeedState.DEGRADED)
        self.assertEqual(len(self.store.events), 2)

    def test_old_snapshot_relative_update_degrades(self):
        with self.assertRaisesRegex(ValueError, "older than installed snapshot"):
            self.pipeline.accept_update(book(999, 11), 1011)
        self.assertEqual(self.lifecycle.state, FeedState.DEGRADED)
        self.assertEqual(len(self.store.events), 1)

    def test_wrong_venue_rejected_and_degraded(self):
        with self.assertRaisesRegex(ValueError, "venue"):
            self.pipeline.accept_update(book(1010, 11, venue="bitpin"), 1011)
        self.assertEqual(self.lifecycle.state, FeedState.DEGRADED)

    def test_cannot_persist_before_snapshot_reconciliation(self):
        lifecycle = syncing_feed()
        isolated_store = MemoryStore()
        pipeline = FeedPipeline(lifecycle, isolated_store)
        with self.assertRaises(InvalidFeedTransition):
            pipeline.accept_update(book(1010, 11), 1011)
        self.assertEqual(isolated_store.events, [])

    def test_resync_requires_new_snapshot_before_trust(self):
        self.pipeline.begin_resync()
        self.assertEqual(self.lifecycle.state, FeedState.RESYNCING)
        self.pipeline.snapshot_ready()
        self.assertEqual(self.lifecycle.state, FeedState.SYNCING)
        self.assertTrue(self.pipeline.install_snapshot(
            book(2000, 1, source="rest"), 2001, reconciliation_passed=True
        ))
        self.assertEqual(self.lifecycle.connection_epoch, 1)
        self.assertTrue(self.pipeline.accept_update(book(2010, 2), 2011))
        self.assertEqual(self.store.events[-1]["payload"]["connection_epoch"], 1)

    def test_gap_degraded_feed_can_enter_resync(self):
        self.assertFalse(self.pipeline.accept_update(book(1010, 13), 1011))
        self.pipeline.begin_resync()
        self.assertEqual(self.lifecycle.state, FeedState.RESYNCING)

    def test_snapshot_requires_explicit_reconciliation_success(self):
        lifecycle = syncing_feed()
        pipeline = FeedPipeline(lifecycle, self.store)
        with self.assertRaises(InvalidFeedTransition):
            pipeline.install_snapshot(
                book(1000, 10, source="rest"), 1001,
                reconciliation_passed=False,
            )
        self.assertEqual(lifecycle.state, FeedState.DEGRADED)
        self.assertFalse(lifecycle.may_publish_trusted)

    def test_invalid_snapshot_degrades_and_never_opens_trust_gate(self):
        lifecycle = syncing_feed()
        pipeline = FeedPipeline(lifecycle, self.store)
        invalid = OrderBook(
            "nobitex", "BTCIRT", 1000,
            (Level("101", "1"),), (Level("100", "1"),),
            sequence=10, source="rest",
        )
        with self.assertRaises(ValueError):
            pipeline.install_snapshot(invalid, 1001, reconciliation_passed=True)
        self.assertEqual(lifecycle.state, FeedState.DEGRADED)
        self.assertFalse(lifecycle.may_publish_trusted)

    def test_reconnect_epoch_scopes_reused_sequence(self):
        self.pipeline.accept_update(book(1010, 11), 1011)
        self.lifecycle.degrade("transport_lost")
        self.lifecycle.start()
        self.lifecycle.on_connected()
        self.lifecycle.on_subscribing()
        self.lifecycle.on_subscribed()
        self.pipeline.integrity.reset()
        self.pipeline._snapshot_timestamp_ms = None
        self.assertTrue(self.pipeline.install_snapshot(
            book(2000, 11, source="rest"), 2001, reconciliation_passed=True
        ))
        self.assertTrue(self.pipeline.accept_update(book(2010, 12), 2011))
        self.assertEqual(
            self.store.events[-1]["payload"]["connection_epoch"], 2
        )


if __name__ == "__main__":
    unittest.main()
