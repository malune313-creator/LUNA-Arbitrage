import unittest

from core_market_data.feed_lifecycle import FeedState
from core_market_data.integrity import StreamIntegrityMonitor
from dataclasses import dataclass

@dataclass(frozen=True)
class OrderBookUpdate:
    venue: str
    symbol: str
    timestamp_ms: int
    bids: tuple
    asks: tuple
    last_trade_price: object
    source: str
    stream_offset: object = None
from tools.nobitex_feed_bridge import NobitexFeedBridge


class MemoryStore:
    def __init__(self):
        self.events = []

    def append_event(self, **event):
        self.events.append(event)
        return True


def update(timestamp, bids=None, asks=None, source="rest", offset=None):
    return OrderBookUpdate(
        venue="nobitex",
        symbol="BTCIRT",
        timestamp_ms=timestamp,
        bids=tuple(bids or (("100", "2"), ("99", "1"))),
        asks=tuple(asks or (("101", "3"), ("102", "1"))),
        last_trade_price=None,
        source=source,
        stream_offset=offset,
    )


class NobitexFeedBridgeTests(unittest.TestCase):
    def setUp(self):
        self.store = MemoryStore()
        self.bridge = NobitexFeedBridge(
            self.store, integrity=StreamIntegrityMonitor(max_future_skew_ms=10000)
        )
        self.bridge.on_transport_connected()

    def test_reconciles_snapshot_and_first_ws_publication(self):
        result = self.bridge.bootstrap(
            update(1000),
            update(1010, source="websocket", offset=3),
            1011,
        )
        self.assertTrue(result["trusted"])
        self.assertTrue(result["first_publication_persisted"])
        self.assertEqual(self.bridge.lifecycle.state, FeedState.LIVE_TRUSTED)
        self.assertEqual(len(self.store.events), 2)
        self.assertEqual(self.store.events[0]["payload"]["source"], "rest")
        self.assertEqual(self.store.events[1]["venue"], "nobitex")

    def test_equal_timestamp_identical_book_is_reconciled_without_duplicate_write(self):
        result = self.bridge.bootstrap(
            update(1000),
            update(1000, source="websocket", offset=1),
            1001,
        )
        self.assertTrue(result["trusted"])
        self.assertFalse(result["first_publication_persisted"])
        self.assertEqual(len(self.store.events), 1)
        self.assertEqual(self.store.events[0]["payload"]["source"], "rest")

    def test_two_snapshot_bootstrap_trusts_quiet_market_without_ws_publication(self):
        result = self.bridge.bootstrap_snapshots(
            update(1000), update(1010), 1011
        )
        self.assertTrue(result["trusted"])
        self.assertEqual(self.bridge.lifecycle.state, FeedState.LIVE_TRUSTED)
        self.assertEqual(len(self.store.events), 1)
        self.assertEqual(self.store.events[0]["event_timestamp_ms"], 1010)

    def test_buffered_older_and_equal_identical_publications_do_not_roll_back(self):
        result = self.bridge.bootstrap_snapshots(
            update(1000), update(1010), 1011,
            buffered_publications=(
                update(1005, source="websocket"),
                update(1010, source="websocket"),
                update(1020, source="websocket"),
            ),
        )
        self.assertTrue(result["trusted"])
        self.assertEqual(result["buffered_publications"], 1)
        self.assertEqual(self.bridge.lifecycle.state, FeedState.LIVE_TRUSTED)
        self.assertEqual(len(self.store.events), 2)
        self.assertEqual(self.store.events[-1]["event_timestamp_ms"], 1020)

    def test_trust_gate_stays_closed_until_buffered_events_are_persisted(self):
        def inspect_before_finalize():
            self.assertEqual(self.bridge.lifecycle.state, FeedState.SYNCING)
            self.assertFalse(self.bridge.lifecycle.may_publish_trusted)
            self.assertEqual(len(self.store.events), 2)
            self.assertEqual(
                [row["event_timestamp_ms"] for row in self.store.events],
                [1010, 1020],
            )

        result = self.bridge.bootstrap_snapshots(
            update(1000), update(1010), 1011,
            buffered_publications=(update(1020, source="websocket"),),
            pre_finalize_check=inspect_before_finalize,
        )
        self.assertTrue(result["trusted"])
        self.assertEqual(self.bridge.lifecycle.state, FeedState.LIVE_TRUSTED)

    def test_buffered_publication_keeps_its_original_receive_clocks(self):
        self.bridge.bootstrap_snapshots(
            update(1000), update(1010), 1011,
            received_monotonic_ns=111,
            buffered_publications=(
                (update(1020, source="websocket"), 1022, 222),
            ),
        )
        event = self.store.events[-1]
        self.assertEqual(event["payload"]["received_at_utc_ms"], 1022)
        self.assertEqual(event["payload"]["received_monotonic_ns"], 222)

    def test_failed_pre_finalize_check_never_opens_trust_gate(self):
        with self.assertRaisesRegex(ConnectionError, "stream ended"):
            self.bridge.bootstrap_snapshots(
                update(1000), update(1010), 1011,
                pre_finalize_check=lambda: (_ for _ in ()).throw(
                    ConnectionError("stream ended during bootstrap")
                ),
            )
        self.assertEqual(self.bridge.lifecycle.state, FeedState.DEGRADED)
        self.assertFalse(self.bridge.lifecycle.may_publish_trusted)

    def test_equal_timestamp_different_buffered_book_fails_closed(self):
        with self.assertRaisesRegex(ValueError, "same-timestamp"):
            self.bridge.bootstrap_snapshots(
                update(1000), update(1010), 1011,
                buffered_publications=(
                    update(1010, bids=(("100", "9"),), source="websocket"),
                ),
            )
        self.assertEqual(self.bridge.lifecycle.state, FeedState.DEGRADED)

    def test_older_publication_after_live_trust_revokes_feed(self):
        self.bridge.bootstrap_snapshots(update(1000), update(1010), 1011)
        with self.assertRaisesRegex(ValueError, "older WebSocket publication"):
            self.bridge.on_publication(
                update(1005, source="websocket"), 1012
            )
        self.assertEqual(self.bridge.lifecycle.state, FeedState.RESYNCING)

    def test_anti_entropy_accepts_equal_timestamp_identical_book(self):
        self.bridge.bootstrap_snapshots(update(1000), update(1010), 1011)
        result = self.bridge.reconcile_anti_entropy(update(1010), 1020)
        self.assertEqual(result, "consistent")
        self.assertEqual(self.bridge.lifecycle.state, FeedState.LIVE_TRUSTED)
        self.assertEqual(len(self.store.events), 1)

    def test_anti_entropy_ignores_older_rest_snapshot_without_rollback(self):
        self.bridge.bootstrap_snapshots(update(1000), update(1010), 1011)
        result = self.bridge.reconcile_anti_entropy(update(1005), 1020)
        self.assertEqual(result, "stale_rest")
        self.assertEqual(self.bridge._snapshot.timestamp_ms, 1010)
        self.assertEqual(len(self.store.events), 1)

    def test_anti_entropy_advances_newer_rest_timestamp_when_book_is_identical(self):
        self.bridge.bootstrap_snapshots(update(1000), update(1010), 1011)
        result = self.bridge.reconcile_anti_entropy(update(1020), 1021)
        self.assertEqual(result, "advanced_same_book")
        self.assertEqual(self.bridge._snapshot.timestamp_ms, 1020)
        self.assertEqual(self.store.events[-1]["payload"]["source"], "rest")
        self.assertEqual(self.bridge.lifecycle.state, FeedState.LIVE_TRUSTED)

    def test_anti_entropy_equal_timestamp_content_mismatch_revokes_trust(self):
        self.bridge.bootstrap_snapshots(update(1000), update(1010), 1011)
        with self.assertRaisesRegex(ValueError, "equal timestamps"):
            self.bridge.reconcile_anti_entropy(
                update(1010, bids=(("100", "9"),)), 1020
            )
        self.assertEqual(self.bridge.lifecycle.state, FeedState.RESYNCING)

    def test_anti_entropy_newer_divergent_book_revokes_trust(self):
        self.bridge.bootstrap_snapshots(update(1000), update(1010), 1011)
        with self.assertRaisesRegex(ValueError, "newer REST book"):
            self.bridge.reconcile_anti_entropy(
                update(1020, bids=(("100", "9"),)), 1021
            )
        self.assertEqual(self.bridge.lifecycle.state, FeedState.RESYNCING)

    def test_older_first_buffered_publication_is_discarded_against_newer_snapshot(self):
        result = self.bridge.bootstrap(
            update(1000),
            update(999, source="websocket"),
            1001,
        )
        self.assertTrue(result["trusted"])
        self.assertFalse(result["first_publication_persisted"])
        self.assertEqual(self.bridge.lifecycle.state, FeedState.LIVE_TRUSTED)
        self.assertEqual(len(self.store.events), 1)

    def test_same_timestamp_different_bootstrap_book_fails_closed(self):
        with self.assertRaisesRegex(ValueError, "same-timestamp"):
            self.bridge.bootstrap(
                update(1000),
                update(1000, bids=(("100", "9"),), source="websocket"),
                1001,
            )
        self.assertEqual(self.bridge.lifecycle.state, FeedState.DEGRADED)

    def test_later_publication_is_persisted_and_transport_loss_degrades(self):
        self.bridge.bootstrap(update(1000), update(1010, source="websocket"), 1011)
        self.assertTrue(self.bridge.on_publication(
            update(1020, source="websocket"), 1021
        ))
        self.bridge.on_transport_lost()
        self.assertEqual(self.bridge.lifecycle.state, FeedState.DEGRADED)
        with self.assertRaises(RuntimeError):
            self.bridge.on_publication(update(1030, source="websocket"), 1031)

    def test_reconnect_increments_epoch_and_requires_fresh_snapshot(self):
        self.bridge.bootstrap(update(1000), update(1010, source="websocket"), 1011)
        self.bridge.on_transport_lost()
        self.bridge.on_transport_connected()
        self.assertEqual(self.bridge.lifecycle.connection_epoch, 2)
        self.assertEqual(self.bridge.lifecycle.state, FeedState.SYNCING)
        with self.assertRaises(RuntimeError):
            self.bridge.on_publication(update(1020, source="websocket"), 1021)
        result = self.bridge.bootstrap(
            update(2000), update(2010, source="websocket"), 2011
        )
        self.assertTrue(result["trusted"])
        self.assertEqual(self.bridge.lifecycle.state, FeedState.LIVE_TRUSTED)


if __name__ == "__main__":
    unittest.main()
