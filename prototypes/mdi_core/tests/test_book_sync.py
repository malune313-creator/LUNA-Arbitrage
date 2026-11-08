import unittest
from luna_mdi.book_sync import BookSyncGuard, BookSyncState
from luna_mdi.contracts import DataEnvelope, DataKind

class NextSequenceRule:
    def is_contiguous(self, last_sequence, sequence, previous_sequence):
        return sequence == last_sequence + 1

class PreviousLinkRule:
    def is_contiguous(self, last_sequence, sequence, previous_sequence):
        return previous_sequence == last_sequence and sequence > last_sequence

def envelope(kind, sequence, *, exchange="nobitex", symbol="BTCIRT", previous=None):
    return DataEnvelope(exchange=exchange, capability="orderbook", symbol=symbol,
                        source_path="ws-primary", kind=kind, received_monotonic=1.0,
                        payload={}, sequence=sequence, previous_sequence=previous)

class BookSyncGuardTests(unittest.TestCase):
    def test_requires_snapshot_before_updates(self):
        guard = BookSyncGuard("nobitex", "BTCIRT", NextSequenceRule())
        result = guard.apply_update(envelope(DataKind.UPDATE, 11))
        self.assertFalse(result.accepted)
        self.assertEqual(guard.state, BookSyncState.INVALID)

    def test_accepts_snapshot_then_contiguous_updates(self):
        guard = BookSyncGuard("nobitex", "BTCIRT", NextSequenceRule())
        self.assertTrue(guard.apply_snapshot(envelope(DataKind.SNAPSHOT, 10)).accepted)
        self.assertTrue(guard.apply_update(envelope(DataKind.UPDATE, 11)).accepted)
        self.assertEqual(guard.last_sequence, 11)

    def test_sequence_gap_invalidates_book_until_new_snapshot(self):
        guard = BookSyncGuard("nobitex", "BTCIRT", NextSequenceRule())
        guard.apply_snapshot(envelope(DataKind.SNAPSHOT, 10))
        result = guard.apply_update(envelope(DataKind.UPDATE, 12))
        self.assertFalse(result.accepted)
        self.assertEqual(guard.state, BookSyncState.INVALID)
        self.assertTrue(guard.apply_snapshot(envelope(DataKind.SNAPSHOT, 50)).accepted)

    def test_venue_specific_previous_link_rule_is_injected(self):
        guard = BookSyncGuard("wallex", "BTCIRT", PreviousLinkRule())
        guard.apply_snapshot(envelope(DataKind.SNAPSHOT, 100, exchange="wallex"))
        good = guard.apply_update(envelope(DataKind.UPDATE, 103, exchange="wallex", previous=100))
        self.assertTrue(good.accepted)
        bad = guard.apply_update(envelope(DataKind.UPDATE, 104, exchange="wallex", previous=101))
        self.assertFalse(bad.accepted)

    def test_wrong_symbol_or_venue_invalidates(self):
        guard = BookSyncGuard("nobitex", "BTCIRT", NextSequenceRule())
        result = guard.apply_snapshot(envelope(DataKind.SNAPSHOT, 1, symbol="ETHIRT"))
        self.assertFalse(result.accepted)

if __name__ == "__main__":
    unittest.main()
