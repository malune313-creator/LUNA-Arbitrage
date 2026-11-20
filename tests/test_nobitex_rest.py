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


# I7: TooManyRequests handling with backOff and a single bounded retry.
import io
from urllib.error import HTTPError

import luna.nobitex_rest as rest_mod
from luna.nobitex_rest import NobitexRateLimited

def _limited(backoff=1):
    return FakeResponse({"status": "failed", "code": "TooManyRequests", "message": "slow down", "backOff": backoff, "limit": 300})

def test_rate_limit_body_retries_once_after_backoff(monkeypatch):
    sleeps = []
    monkeypatch.setattr(rest_mod.time, "sleep", lambda s: sleeps.append(s))
    responses = iter([_limited(2), FakeResponse(payload())])
    client = NobitexRestClient(NobitexRestConfig(max_backoff_seconds=30), opener=lambda req, timeout: next(responses), clock_ms=lambda: 1)
    book = client.fetch_orderbook("BTCIRT")
    assert sleeps == [2.0] and book.bids[0].price == Decimal("100")

def test_backoff_above_policy_raises_without_retry(monkeypatch):
    monkeypatch.setattr(rest_mod.time, "sleep", lambda s: (_ for _ in ()).throw(AssertionError("must not sleep")))
    calls = []
    def opener(req, timeout):
        calls.append(1)
        return _limited(120)
    client = NobitexRestClient(NobitexRestConfig(max_backoff_seconds=30), opener=opener, clock_ms=lambda: 1)
    with pytest.raises(NobitexRateLimited) as info:
        client.fetch_orderbook("BTCIRT")
    assert info.value.backoff_seconds == 120 and len(calls) == 1

def test_second_rate_limit_is_not_retried_again(monkeypatch):
    monkeypatch.setattr(rest_mod.time, "sleep", lambda s: None)
    calls = []
    def opener(req, timeout):
        calls.append(1)
        return _limited(1)
    client = NobitexRestClient(NobitexRestConfig(max_backoff_seconds=30), opener=opener, clock_ms=lambda: 1)
    with pytest.raises(NobitexRateLimited):
        client.fetch_orderbook("BTCIRT")
    assert len(calls) == 2

def test_http_429_with_body_maps_to_rate_limited(monkeypatch):
    monkeypatch.setattr(rest_mod.time, "sleep", lambda s: None)
    def opener(req, timeout):
        body = json.dumps({"code": "TooManyRequests", "backOff": 0}).encode()
        raise HTTPError(req.full_url, 429, "Too Many Requests", {}, io.BytesIO(body))
    client = NobitexRestClient(NobitexRestConfig(), opener=opener, clock_ms=lambda: 1)
    with pytest.raises(NobitexRateLimited):
        client.fetch_orderbook("BTCIRT")

@pytest.mark.parametrize("bad", ["NaN", "-1", "abc"])
def test_invalid_backoff_is_rejected(bad):
    body = {"status": "failed", "code": "TooManyRequests", "backOff": bad}
    client = NobitexRestClient(NobitexRestConfig(), opener=lambda req, timeout: FakeResponse(body), clock_ms=lambda: 1)
    with pytest.raises(NobitexRestError):
        client.fetch_orderbook("BTCIRT")

def test_max_backoff_must_be_non_negative():
    with pytest.raises(ValueError):
        NobitexRestConfig(max_backoff_seconds=-1)
