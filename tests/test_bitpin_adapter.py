import json
import unittest
from unittest.mock import patch

from bitpin_adapter import BitpinAdapter, BitpinAPIError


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


if __name__ == "__main__":
    unittest.main()
