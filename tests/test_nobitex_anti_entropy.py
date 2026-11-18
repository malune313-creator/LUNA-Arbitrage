import asyncio
import unittest

from tools.nobitex_anti_entropy import NobitexAntiEntropy


class FakeBridge:
    symbol = "BTCIRT"

    def __init__(self):
        self.reconciled = []

    def reconcile_anti_entropy(self, snapshot, received_ms, received_monotonic_ns):
        result = (snapshot, received_ms, received_monotonic_ns)
        self.reconciled.append(result)
        return result


class SequenceAdapter:
    def __init__(self, outcomes):
        self.outcomes = list(outcomes)
        self.calls = 0

    def get_orderbook(self, symbol):
        self.calls += 1
        outcome = self.outcomes.pop(0)
        if isinstance(outcome, BaseException):
            raise outcome
        return outcome


class NobitexAntiEntropyTests(unittest.IsolatedAsyncioTestCase):
    async def test_transient_transport_failure_is_retried_and_success_resets_counter(self):
        stop = asyncio.Event()
        bridge = FakeBridge()
        adapter = SequenceAdapter([TimeoutError("temporary REST timeout"), "snapshot-ok"])
        sleep_calls = 0

        async def controlled_sleep(_delay):
            nonlocal sleep_calls
            sleep_calls += 1
            if sleep_calls == 3:
                stop.set()

        monitor = NobitexAntiEntropy(
            adapter,
            bridge,
            interval_seconds=1,
            clock_ms=lambda: 1234,
            clock_monotonic_ns=lambda: 5678,
        )
        failures = []

        await monitor.run(stop, failures.append, sleep=controlled_sleep)

        self.assertEqual(adapter.calls, 2)
        self.assertEqual(monitor.consecutive_transport_failures, 0)
        self.assertEqual(bridge.reconciled, [("snapshot-ok", 1234, 5678)])
        self.assertEqual(failures, [])

    async def test_non_retryable_snapshot_error_revokes_integrity(self):
        stop = asyncio.Event()
        bridge = FakeBridge()
        adapter = SequenceAdapter([ValueError("invalid REST payload")])

        async def no_wait(_delay):
            return None

        monitor = NobitexAntiEntropy(adapter, bridge, interval_seconds=1)
        failures = []

        await monitor.run(stop, failures.append, sleep=no_wait)

        self.assertEqual(adapter.calls, 1)
        self.assertEqual(len(failures), 1)
        self.assertIsInstance(failures[0], ValueError)
        self.assertEqual(bridge.reconciled, [])

    async def test_retryable_http_status_is_classified_without_revoking_trust(self):
        from urllib.error import HTTPError

        stop = asyncio.Event()
        bridge = FakeBridge()
        adapter = SequenceAdapter([HTTPError("https://example.invalid", 503, "busy", {}, None)])
        sleep_calls = 0

        async def stop_after_one_attempt(_delay):
            nonlocal sleep_calls
            sleep_calls += 1
            if sleep_calls == 2:
                stop.set()

        monitor = NobitexAntiEntropy(adapter, bridge, interval_seconds=1)
        failures = []
        await monitor.run(stop, failures.append, sleep=stop_after_one_attempt)

        self.assertEqual(adapter.calls, 1)
        self.assertEqual(monitor.consecutive_transport_failures, 1)
        self.assertEqual(failures, [])
        self.assertEqual(bridge.reconciled, [])


if __name__ == "__main__":
    unittest.main()
