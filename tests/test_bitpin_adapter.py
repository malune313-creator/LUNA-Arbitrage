import json
import unittest

from bitpin_adapter import BitpinAdapter, BitpinAPIError, _RequestPacer
from bitpin_ws_adapter import (
    BitpinWebSocketAdapter, public_channel, validate_public_channel,
)


class FakeResponse:
    status = 200

    def __init__(self, payload):
        self.payload = payload

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self):
        return json.dumps(self.payload).encode("utf-8")


class FakeClock:
    def __init__(self):
        self.now = 0.0
        self.sleeps = []

    def clock(self):
        return self.now

    def sleep(self, delay):
        self.sleeps.append(delay)
        self.now += delay


class BitpinAdapterTests(unittest.TestCase):
    def test_public_markets_endpoint(self):
        adapter = BitpinAdapter(opener=lambda request, timeout: FakeResponse({"results": []}))
        self.assertEqual(adapter.get_markets(), {"results": []})

    def test_orderbook_path_encodes_symbol(self):
        seen = {}
        def opener(request, timeout):
            seen["url"] = request.full_url
            return FakeResponse({"bids": [], "asks": []})
        adapter = BitpinAdapter(opener=opener)
        adapter.get_orderbook("BTC/IRT")
        self.assertIn("BTC%2FIRT", seen["url"])

    def test_trades_endpoint(self):
        adapter = BitpinAdapter(opener=lambda request, timeout: FakeResponse([]))
        self.assertEqual(adapter.get_recent_trades("BTC_IRT"), [])

    def test_reject_empty_symbol(self):
        adapter = BitpinAdapter(opener=lambda request, timeout: FakeResponse({}))
        with self.assertRaises(ValueError):
            adapter.get_orderbook(" ")

    def test_reject_invalid_json(self):
        class BadResponse(FakeResponse):
            def read(self):
                return b"not-json"
        adapter = BitpinAdapter(opener=lambda request, timeout: BadResponse({}))
        with self.assertRaises(BitpinAPIError):
            adapter.get_markets()

    def test_non_success_http_status_is_reported(self):
        class ErrorResponse(FakeResponse):
            status = 503
        adapter = BitpinAdapter(opener=lambda request, timeout: ErrorResponse({}))
        with self.assertRaisesRegex(BitpinAPIError, "HTTP 503"):
            adapter.get_markets()

    def test_orderbook_requests_are_paced_at_documented_limit(self):
        clock = FakeClock()
        pacer = _RequestPacer(clock=clock.clock, sleep=clock.sleep)
        pacer.wait("orderbook")
        pacer.wait("orderbook")
        self.assertEqual(clock.sleeps, [1.0])

    def test_rate_buckets_are_independent(self):
        clock = FakeClock()
        pacer = _RequestPacer(clock=clock.clock, sleep=clock.sleep)
        pacer.wait("orderbook")
        pacer.wait("matches")
        self.assertEqual(clock.sleeps, [])


class BitpinWebSocketChannelTests(unittest.TestCase):
    def test_documented_public_channels(self):
        self.assertEqual(public_channel("market", "BTC_IRT"), "market:BTC_IRT")
        self.assertEqual(public_channel("orderbook", "BTC_IRT"), "orderbook:BTC_IRT")
        self.assertEqual(public_channel("matches", "BTC_IRT"), "matches:BTC_IRT")

    def test_private_or_unknown_channels_are_rejected(self):
        for channel in ("user:orders", "private:orderbook:BTC", "ticker:BTC", ""):
            with self.subTest(channel=channel):
                with self.assertRaises(ValueError):
                    validate_public_channel(channel)

    def test_empty_symbol_and_unknown_kind_are_rejected(self):
        with self.assertRaises(ValueError):
            public_channel("orderbook", " ")
        with self.assertRaises(ValueError):
            public_channel("ticker", "BTC")

    def test_queue_size_must_be_positive(self):
        with self.assertRaises(ValueError):
            BitpinWebSocketAdapter(queue_size=0)


if __name__ == "__main__":
    unittest.main()
