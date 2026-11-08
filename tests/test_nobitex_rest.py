import json
from contextlib import contextmanager
from decimal import Decimal
import pytest
from luna.nobitex_rest import NobitexRestClient, NobitexRestConfig, NobitexRestError

class FakeResponse:
    def __init__(self, payload, status=200): self.status=status; self.payload=payload
    def read(self): return json.dumps(self.payload).encode()
    def __enter__(self): return self
    def __exit__(self, *args): return False

def payload():
    return {"status":"ok","lastUpdate":123456,"bids":[["100","2"]],"asks":[["101","3"]],"lastTradePrice":"100.5"}

def test_rest_adapter_parses_public_book_without_float_conversion():
    seen={}
    def opener(request, timeout):
        seen["url"]=request.full_url; seen["method"]=request.get_method(); seen["timeout"]=timeout
        return FakeResponse(payload())
    book=NobitexRestClient(NobitexRestConfig(timeout_seconds=3),opener=opener,clock_ms=lambda:123500).fetch_orderbook("btcirT")
    assert seen["url"].endswith("/v3/orderbook/BTCIRT") and seen["method"]=="GET"
    assert book.bids[0].price == Decimal("100") and book.received_timestamp_ms==123500

def test_rejects_invalid_symbol_before_network():
    def opener(*args,**kwargs): raise AssertionError("network must not be called")
    client=NobitexRestClient(opener=opener,clock_ms=lambda:1)
    with pytest.raises(ValueError): client.fetch_orderbook("BTC/IRT")

def test_rejects_exchange_error_payload():
    client=NobitexRestClient(opener=lambda *a,**k:FakeResponse({"status":"failed"}),clock_ms=lambda:123500)
    with pytest.raises(NobitexRestError,match="schema validation"): client.fetch_orderbook("BTCIRT")

def test_rejects_invalid_json():
    class Bad(FakeResponse):
        def read(self): return b"not-json"
    client=NobitexRestClient(opener=lambda *a,**k:Bad({}),clock_ms=lambda:123500)
    with pytest.raises(NobitexRestError,match="invalid JSON"): client.fetch_orderbook("BTCIRT")

def test_transport_error_is_sanitized():
    from urllib.error import URLError
    client=NobitexRestClient(opener=lambda *a,**k:(_ for _ in ()).throw(URLError("offline")),clock_ms=lambda:123500)
    with pytest.raises(NobitexRestError,match="transport failure"): client.fetch_orderbook("BTCIRT")


def test_rest_adapter_enforces_request_budget_before_network():
    from luna.request_budget import RequestBudgetExceeded, RequestBudgetPolicy, SlidingWindowRequestBudget
    class Clock:
        def __call__(self): return 1.0
    clock=Clock()
    budget=SlidingWindowRequestBudget(RequestBudgetPolicy(1,60),clock)
    calls=[]
    def opener(*args,**kwargs):
        calls.append(True)
        return FakeResponse(payload())
    client=NobitexRestClient(opener=opener,clock_ms=lambda:123500,request_budget=budget)
    client.fetch_orderbook("BTCIRT")
    with pytest.raises(RequestBudgetExceeded):
        client.fetch_orderbook("ETHIRT")
    assert len(calls)==1
