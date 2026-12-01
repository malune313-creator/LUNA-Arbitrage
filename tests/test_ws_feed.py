import json
from decimal import Decimal as D
from pathlib import Path

import pytest

from luna.mvp import service as svc_mod
from luna.mvp.config import ConfigError, MvpConfig
from luna.mvp.service import LunaService
from luna.mvp.ws_feed import PREFIX, WsBookFeed, WsBookStore, parse_publication

GOOD = {"asks": [["3", "1"]], "bids": [["2", "1"]], "lastTradePrice": "2", "lastUpdate": 1}
CROSSED = {"asks": [["2", "1"]], "bids": [["3", "1"]], "lastTradePrice": "2", "lastUpdate": 1}


def test_valid_publication_is_stored_and_crossed_one_retires_old_book():
    store = WsBookStore()
    assert store.apply(PREFIX + "BTCIRT", GOOD, 1000) is True
    assert store.apply(PREFIX + "BTCIRT", CROSSED, 1100) is False
    assert "BTCIRT" not in store.fresh(1100, 10_000)  # invalid update removed the stale book


def test_wrong_channel_is_dropped():
    store = WsBookStore()
    assert store.apply("public:trades-BTCIRT", GOOD, 1) is False and store.dropped == 1


def test_fresh_filters_by_receive_age():
    store = WsBookStore()
    store.apply(PREFIX + "BTCIRT", GOOD, 1000)
    assert set(store.fresh(5000, 10_000)) == {"BTCIRT"}
    assert store.fresh(20_000, 10_000) == {}  # older than max age: never used


def test_parse_publication_handles_push_and_ignores_others():
    text = json.dumps({"push": {"channel": PREFIX + "BTCIRT", "pub": {"data": GOOD}}})
    assert parse_publication(text) == (PREFIX + "BTCIRT", GOOD)
    assert parse_publication('{"id":1,"connect":{}}') is None
    assert parse_publication("not json") is None
    assert parse_publication('{"push":{"channel":null,"pub":{"data":{}}}}') is None


class ScriptedConn:
    def __init__(self, frames):
        self.frames = list(frames)
        self.sent = []
        self.closed = False
    def send_text(self, text):
        self.sent.append(text)
    def recv_message(self):
        if not self.frames:
            return "close", ""
        return "text", self.frames.pop(0)
    def close_quietly(self):
        self.closed = True


def test_feed_subscribes_in_chunks_answers_keepalive_and_applies_books(monkeypatch):
    store = WsBookStore()
    store.set_symbols(["BTCIRT", "ETHIRT"])
    pub = json.dumps({"push": {"channel": PREFIX + "BTCIRT", "pub": {"data": GOOD}}})
    conn = ScriptedConn(["{}", pub])
    feed = WsBookFeed(store, connect=lambda url: conn, clock_ms=lambda: 1000, sleep=lambda s: None)
    feed.run(max_sessions=1)
    sent = [json.loads(m) if m != "{}" else {} for m in conn.sent]
    assert sent[0] == {"id": 1, "connect": {}}
    subs = [m["subscribe"]["channel"] for m in sent[1:] if "subscribe" in m]
    assert subs == [PREFIX + "BTCIRT", PREFIX + "ETHIRT"]
    assert "{}" in conn.sent  # keepalive reply
    assert store.publications == 1
    assert store.fresh(1000, 10_000) == {}
    assert conn.closed


def test_feed_applies_multiple_books_in_one_frame():
    store = WsBookStore()
    store.set_symbols(["BTCIRT", "ETHIRT"])
    publications = [
        json.dumps({"push": {"channel": PREFIX + symbol, "pub": {"data": GOOD}}})
        for symbol in store.symbols()
    ]
    conn = ScriptedConn(["\n".join(["{}", *publications])])
    feed = WsBookFeed(store, connect=lambda url: conn, clock_ms=lambda: 1000, sleep=lambda s: None)
    feed.run(max_sessions=1)
    assert store.publications == 2
    assert store.fresh(1000, 0) == {}
    assert "{}" in conn.sent


def test_each_slot_subscribes_only_its_slice_and_slices_stay_under_limit():
    store = WsBookStore()
    symbols = [f"M{i:03d}IRT" for i in range(700)]
    store.set_symbols(symbols)
    conns = []
    for slot in range(3):
        conn = ScriptedConn([])
        conns.append(conn)
        WsBookFeed(store, connect=lambda url, c=conn: c, clock_ms=lambda: 1, sleep=lambda s: None).run(max_sessions=1, slot=slot)
    counts = [sum('"subscribe"' in m for m in c.sent) for c in conns]
    assert counts == [300, 300, 100]
    assert all(c <= 450 for c in counts)


def test_feed_waits_for_symbols_and_retries_connect_errors():
    store = WsBookStore()
    attempts = []
    def failing(url):
        attempts.append(url)
        raise OSError("refused")
    sleeps = []
    feed = WsBookFeed(store, connect=failing, sleep=sleeps.append, max_backoff_s=4)
    store.set_symbols(["BTCIRT"])
    feed.run(max_sessions=3)
    assert len(attempts) == 3 and max(sleeps) <= 4
    assert store.last_error == "OSError"


def _cfg(tmp_path, **kw):
    base = dict(state_dir=tmp_path / "state", base_url="https://example.invalid", max_consecutive_failures=2)
    base.update(kw)
    return MvpConfig(**base)


def test_invalid_feed_mode_is_refused(tmp_path):
    with pytest.raises(ConfigError):
        _cfg(tmp_path, feed_mode="udp")


def test_default_mode_is_rest_and_no_ws_thread(tmp_path):
    svc = LunaService(_cfg(tmp_path), rules={})
    assert svc.cfg.feed_mode == "rest" and svc._ws is None
    svc.start_ws()  # no-op in rest mode
    svc.close()


def test_ws_books_are_used_when_enough_are_fresh(tmp_path, monkeypatch):
    svc = LunaService(_cfg(tmp_path, feed_mode="ws", ws_min_books=2, ws_max_age_ms=10_000), rules={},
                      clock_ms=lambda: 5000)
    for sym in ("BTCIRT", "ETHIRT"):
        svc._ws_store.apply(PREFIX + sym, GOOD, 4000)
    called = {}
    monkeypatch.setattr(svc, "step_books", lambda books, ms: called.update(books=set(books), ms=ms) or {"ok": True})
    doc = svc.poll()
    assert svc._source == "ws" and called["books"] == {"BTCIRT", "ETHIRT"} and called["ms"] == 5000
    svc.close()


def test_rest_is_used_when_ws_books_are_too_few(tmp_path, monkeypatch):
    svc = LunaService(_cfg(tmp_path, feed_mode="ws", ws_min_books=5), rules={}, clock_ms=lambda: 5000,
                      opener=lambda req, timeout: (_ for _ in ()).throw(OSError("offline")))
    svc._ws_store.apply(PREFIX + "BTCIRT", GOOD, 4000)
    svc.poll()
    assert svc._source == "rest"
    svc.close()


def test_status_explains_why_nothing_is_executable(tmp_path):
    svc = LunaService(_cfg(tmp_path), rules={})
    doc = svc._publish_status()
    assert doc["execution_blocked_reason"].startswith("NO_VERIFIED_MARKET_RULES")
    svc.close()


def test_gap_retires_only_books_from_the_disconnected_session():
    store = WsBookStore()
    first = store.start_session(0, ["BTCIRT"])
    other = store.start_session(1, ["ETHIRT"])
    store.apply(PREFIX + "BTCIRT", GOOD, 1000, session=first)
    store.apply(PREFIX + "ETHIRT", GOOD, 1000, session=other)

    store.end_session(0, first)
    assert store.connected
    assert set(store.fresh(1000, 0)) == {"ETHIRT"}

    second = store.start_session(0, ["BTCIRT"])
    assert second != first
    assert set(store.fresh(1000, 0)) == {"ETHIRT"}
    store.apply(PREFIX + "BTCIRT", GOOD, 1001, session=second)
    assert set(store.fresh(1001, 1)) == {"BTCIRT", "ETHIRT"}
    assert store.session_status()["gaps"] == 1


def test_reconnect_resubscribes_and_backs_off_until_valid_publication():
    store = WsBookStore()
    store.set_symbols(["BTCIRT"])
    pending = iter([ScriptedConn([]), ScriptedConn([]), ScriptedConn([])])
    sleeps = []
    feed = WsBookFeed(store, connect=lambda url: next(pending), sleep=sleeps.append)
    feed.run(max_sessions=3)
    assert sleeps == [2.0, 4.0, 8.0]
    assert store.session_status() == {"started": 3, "gaps": 3, "active": []}
