"""R-4: one test per bug fix. Each fails on the code before its fix."""
import http.client
import io
import json
from decimal import Decimal as D
from urllib.error import HTTPError

import pytest

from luna.cycle_pricing import MarketSpec
from luna.data_quality import ContentChangeTracker, CrossRateMonitor, HISTORY_CAP
from luna.discovery import DiscoveryConfig, discover
from luna.nobitex_rest import NobitexRateLimited, NobitexRestClient, NobitexRestConfig, NobitexRestError
from luna.orderbook import BookStatus, Level, OrderBook
from luna.paper_ledger import PaperLedger
from luna.request_budget import RequestBudgetExceeded
from luna.route_sizing import size_route
from test_discovery import books, constraints, markets
from test_route_sizing import IRT_CYCLE, _triangle_books
from test_nobitex_rest import FakeResponse, payload


def _route(origin="IRT", amount="100", net="1", rid="IRT|a"):
    from luna.discovery import PricedRoute
    return PricedRoute(rid, origin, (origin, "X", origin), 3, frozenset({"A", "B"}),
                       D(amount), D(amount) + D(net), D(net), D(amount) * D("2"))


# --- ledger invariants and persistence
def test_ledger_rejects_unknown_origin():
    with pytest.raises(ValueError, match="unknown origin"):
        PaperLedger.fresh().apply(_route(origin="EUR"), ts=1)


def test_ledger_rejects_loss_beyond_the_stake():
    with pytest.raises(ValueError, match="below the stake"):
        PaperLedger.fresh().apply(_route(amount="100", net="-150"), ts=1)


def test_ledger_rejects_zero_amount():
    with pytest.raises(ValueError, match="positive"):
        PaperLedger.fresh().apply(_route(amount="0", net="0"), ts=1)


def test_ledger_load_rejects_negative_balance_and_missing_paper_flag(tmp_path):
    p = tmp_path / "l.json"
    p.write_text(json.dumps({"paper_only": True, "balances": {"IRT": "-1", "USDT": "1"},
                             "realized": {"IRT": "0", "USDT": "0"}, "trades": []}), encoding="utf-8")
    with pytest.raises(ValueError, match="invalid balance"):
        PaperLedger.load(p)
    p.write_text(json.dumps({"balances": {"IRT": "1", "USDT": "1"}, "realized": {}, "trades": []}), encoding="utf-8")
    with pytest.raises(ValueError, match="paper_only"):
        PaperLedger.load(p)


def test_ledger_save_is_atomic_and_round_trips(tmp_path):
    led = PaperLedger.fresh()
    led.apply(_route(amount="1000", net="9"), ts=3)
    target = tmp_path / "led.json"
    led.save(target)
    assert not (tmp_path / "led.json.tmp").exists()
    again = PaperLedger.load(target)
    assert again.balance("IRT") == led.balance("IRT") and len(again.trades) == 1


# --- sizing grid stays within bounds
@pytest.mark.parametrize("lo,hi", [("1000000", "100000000"), ("1", "10000"), ("0.37", "36.82")])
def test_sized_amounts_never_exceed_the_bounds(lo, hi):
    sized = size_route(IRT_CYCLE, D(lo), D(hi), markets(), _triangle_books(D("3")), constraints())
    if sized is not None:
        assert D(lo) <= sized.best_amount <= D(hi)
        assert sized.capacity <= D(hi)


# --- discovery reports a missing book before sizing
def test_missing_book_on_sized_path_reports_blocking_symbol():
    b = dict(books())
    del b["BTCUSDT"]
    cfg = DiscoveryConfig(size_bounds={"IRT": (D("1"), D("10000"))})
    result = discover(markets(), b, constraints(), cfg)
    assert not result.priced
    assert {(r.code, r.detail) for r in result.rejections} == {
        ("MISSING_ORDERBOOK", "BTCUSDT"),
    }


# --- liveness: backwards clock is not liveness
def test_clock_stepping_backwards_is_not_live():
    t = ContentChangeTracker()
    b = OrderBook("X", (Level(D("1"), D("1")),), (Level(D("1.1"), D("1")),), 5000, 5000, BookStatus.VALID)
    t.observe(b, 5000)
    assert t.is_live("X", 5100, 30_000)
    assert not t.is_live("X", 4000, 30_000)


# --- bounded cross-rate history
def test_cross_rate_history_is_bounded():
    mon = CrossRateMonitor()
    for i in range(1, HISTORY_CAP + 51):
        b = {
            "BTCIRT": OrderBook("BTCIRT", (Level(D("99"), D("1")),), (Level(D("100"), D("1")),), i, i, BookStatus.VALID),
            "BTCUSDT": OrderBook("BTCUSDT", (Level(D("1.04"), D("1")),), (Level(D("1.06"), D("1")),), i, i, BookStatus.VALID),
            "USDTIRT": OrderBook("USDTIRT", (Level(D("100"), D("1")),), (Level(D("102"), D("1")),), i, i, BookStatus.VALID),
        }
        mon.observe(b)
    assert len(mon.history["BTC"]) == HISTORY_CAP


# --- REST: default budget, 429 wait, transport and parse errors, symbol charset
def test_rest_client_enforces_the_documented_budget_by_default():
    client = NobitexRestClient(opener=lambda *a, **k: FakeResponse(payload()), clock_ms=lambda: 1)
    for _ in range(300):
        client.fetch_orderbook("BTCIRT")
    with pytest.raises(RequestBudgetExceeded):
        client.fetch_orderbook("BTCIRT")


def test_429_without_backoff_waits_the_minimum_not_zero():
    def opener(request, timeout):
        raise HTTPError(request.full_url, 429, "rate", {}, io.BytesIO(b"{}"))
    client = NobitexRestClient(opener=opener, clock_ms=lambda: 1)
    with pytest.raises(NobitexRateLimited) as info:
        client._fetch_once("BTCIRT")
    assert info.value.backoff_seconds == 1.0


def test_incomplete_read_is_a_rest_error_not_a_crash():
    class Truncated(FakeResponse):
        def read(self):
            raise http.client.IncompleteRead(b"{")
    client = NobitexRestClient(opener=lambda *a, **k: Truncated(payload()), clock_ms=lambda: 1)
    with pytest.raises(NobitexRestError, match="transport"):
        client.fetch_orderbook("BTCIRT")


def test_malformed_numeric_payload_is_a_rest_error():
    bad = payload()
    bad["bids"] = [["ab", "1"]]
    client = NobitexRestClient(opener=lambda *a, **k: FakeResponse(bad), clock_ms=lambda: 1)
    with pytest.raises(NobitexRestError):
        client.fetch_orderbook("BTCIRT")


def test_non_ascii_symbol_is_refused_before_network():
    def opener(*a, **k):
        raise AssertionError("network must not be called")
    with pytest.raises(ValueError):
        NobitexRestClient(opener=opener, clock_ms=lambda: 1).fetch_orderbook("ÄBC")


def test_ledger_load_rejects_a_balance_that_does_not_reconcile(tmp_path):
    p = tmp_path / "t.json"
    p.write_text(json.dumps({"paper_only": True, "balances": {"IRT": "1000000000000000", "USDT": "100"},
                             "realized": {"IRT": "0", "USDT": "0"}, "trades": []}), encoding="utf-8")
    with pytest.raises(ValueError, match="reconcile"):
        PaperLedger.load(p)
