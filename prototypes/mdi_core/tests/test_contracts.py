import unittest
from luna_mdi.contracts import (DataEnvelope, DataKind, FreshnessPolicy,
                                FreshnessStatus, assess_freshness)

class ContractTests(unittest.TestCase):
    def envelope(self, received=10.0):
        return DataEnvelope(exchange="nobitex", capability="orderbook", symbol="BTCIRT",
                            source_path="ws-primary", kind=DataKind.UPDATE,
                            received_monotonic=received, payload={"bids": []}, sequence=7)

    def test_freshness_uses_monotonic_receive_age(self):
        result = assess_freshness(self.envelope(), now_monotonic=12.0,
                                  policy=FreshnessPolicy(max_age_seconds=3.0))
        self.assertEqual(result.status, FreshnessStatus.FRESH)
        self.assertEqual(result.age_seconds, 2.0)

    def test_stale_envelope_is_identified(self):
        result = assess_freshness(self.envelope(), now_monotonic=14.0,
                                  policy=FreshnessPolicy(max_age_seconds=3.0))
        self.assertEqual(result.status, FreshnessStatus.STALE)

    def test_monotonic_clock_regression_is_invalid(self):
        result = assess_freshness(self.envelope(), now_monotonic=9.0,
                                  policy=FreshnessPolicy(max_age_seconds=3.0))
        self.assertEqual(result.status, FreshnessStatus.INVALID_TIME)

    def test_envelope_rejects_missing_provenance(self):
        with self.assertRaises(ValueError):
            DataEnvelope(exchange="", capability="orderbook", symbol="BTCIRT",
                         source_path="ws", kind=DataKind.SNAPSHOT,
                         received_monotonic=1.0, payload={})

    def test_non_finite_timestamps_are_rejected(self):
        with self.assertRaises(ValueError):
            DataEnvelope(exchange="nobitex", capability="orderbook", symbol="BTCIRT",
                         source_path="ws", kind=DataKind.UPDATE,
                         received_monotonic=float("nan"), payload={})
        with self.assertRaises(ValueError):
            FreshnessPolicy(max_age_seconds=float("inf"))

    def test_envelope_rejects_negative_sequence(self):
        with self.assertRaises(ValueError):
            DataEnvelope(exchange="nobitex", capability="orderbook", symbol="BTCIRT",
                         source_path="ws", kind=DataKind.UPDATE,
                         received_monotonic=1.0, payload={}, sequence=-1)

if __name__ == "__main__":
    unittest.main()
