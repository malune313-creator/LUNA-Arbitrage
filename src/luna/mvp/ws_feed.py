"""Live order-book source over the public Nobitex WebSocket (Centrifugo), fail closed.

Each publication on public:orderbook-SYMBOL is a full book (no deltas, fossil not enabled).
The store keeps only the newest valid book per symbol, stamped with local receive time.
Books older than max_age_ms are never returned. Invalid publications are dropped and counted.
Subscriptions are split into chunks well below the documented 450-channel limit per connection.
"""
from __future__ import annotations

import json
import threading
import time
from typing import Callable, Iterable

from luna.orderbook import OrderBook
from luna.mvp.feed import books_from_all_payload  # validation shared with the REST path

PREFIX = "public:orderbook-"
CHUNK = 300  # documented limit is 450 channels per connection; keep headroom
MAX_SLOTS = 4  # one connection per slot; 4 x 300 covers the current ~466 markets with headroom
DEFAULT_URL = "wss://ws.nobitex.ir/connection/websocket"


REF_SYMBOL = "USDTIRT"  # the reference hub every cross-rate check needs (data_quality.REF_HUB)


def _drop_reason(data: object) -> str:
    """Why a publication for REF_SYMBOL was not stored. Diagnostic only; never changes admission."""
    if not isinstance(data, dict):
        return "not_a_book"
    if not data.get("bids") or not data.get("asks"):
        return "one_sided"
    return "invalid_levels"


class WsBookStore:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._books: dict[str, OrderBook] = {}
        self._symbols: list[str] = []
        self.dropped = 0
        self.publications = 0
        self._sessions: dict[int, tuple[int, frozenset[str]]] = {}
        self._book_sessions: dict[str, int] = {}
        self._session_count = 0
        self._gaps = 0
        self.last_error: str | None = None
        # Diagnostic counters for the reference hub only: why its publications were dropped,
        # and how many times the stored reference book was removed by a dropped publication.
        self.ref_drops: dict[str, int] = {}
        self.ref_book_removed = 0
        self.ref_publications = 0  # every publication received for REF_SYMBOL, valid or not

    def set_symbols(self, symbols: Iterable[str]) -> None:
        with self._lock:
            self._symbols = sorted(set(symbols))

    def symbols(self) -> list[str]:
        with self._lock:
            return list(self._symbols)

    @property
    def connected(self) -> bool:
        with self._lock:
            return bool(self._sessions)

    def session_status(self) -> dict:
        with self._lock:
            return {
                "started": self._session_count,
                "gaps": self._gaps,
                "active": [
                    {"slot": slot, "session_id": session, "subscriptions_requested": len(symbols)}
                    for slot, (session, symbols) in sorted(self._sessions.items())
                ],
            }

    def start_session(self, slot: int, symbols: Iterable[str]) -> int:
        with self._lock:
            self._session_count += 1
            self._sessions[slot] = (self._session_count, frozenset(symbols))
            return self._session_count

    def end_session(self, slot: int, session: int) -> None:
        with self._lock:
            active = self._sessions.get(slot)
            if active is not None and active[0] == session:
                del self._sessions[slot]
                self._gaps += 1
            for symbol, owner in tuple(self._book_sessions.items()):
                if owner == session:
                    del self._book_sessions[symbol]
                    self._books.pop(symbol, None)

    def apply(
        self, channel: str, data: dict, received_ms: int, *, session: int | None = None
    ) -> bool:
        if not channel.startswith(PREFIX):
            self.dropped += 1
            return False
        symbol = channel[len(PREFIX):]
        try:
            parsed = books_from_all_payload({symbol: data}, received_ms)
        except Exception:  # validation failure is a drop, never a crash
            parsed = {}
        with self._lock:
            self.publications += 1
            if symbol == REF_SYMBOL:
                self.ref_publications += 1
            if symbol not in parsed:
                self.dropped += 1
                if symbol == REF_SYMBOL:
                    reason = _drop_reason(data)
                    self.ref_drops[reason] = self.ref_drops.get(reason, 0) + 1
                    if symbol in self._books:
                        self.ref_book_removed += 1
                self._books.pop(symbol, None)  # an invalid update retires the old book
                self._book_sessions.pop(symbol, None)
                return False
            self._books[symbol] = parsed[symbol]
            if session is not None:
                self._book_sessions[symbol] = session
            return True

    def fresh(self, now_ms: int, max_age_ms: int) -> dict[str, OrderBook]:
        with self._lock:
            return {s: b for s, b in self._books.items() if 0 <= now_ms - b.received_timestamp_ms <= max_age_ms}


def parse_publication(text: str) -> tuple[str, dict] | None:
    """Return (channel, data) for a push publication, else None. Non-push frames are ignored."""
    try:
        msg = json.loads(text)
    except json.JSONDecodeError:
        return None
    push = msg.get("push") if isinstance(msg, dict) else None
    if not isinstance(push, dict):
        return None
    pub = push.get("pub")
    if not isinstance(pub, dict) or not isinstance(pub.get("data"), dict):
        return None
    channel = push.get("channel")
    if not isinstance(channel, str):
        return None
    return channel, pub["data"]


class WsBookFeed:
    """Background reader. connect is injectable for tests; production uses wsclient."""

    def __init__(self, store: WsBookStore, *, url: str = DEFAULT_URL, connect: Callable | None = None,
                 clock_ms: Callable[[], int] = lambda: int(time.time() * 1000),
                 sleep: Callable[[float], None] = time.sleep, max_backoff_s: float = 60.0) -> None:
        self.store = store
        self.url = url
        self._connect = connect
        self._clock_ms = clock_ms
        self._sleep = sleep
        self._max_backoff = max_backoff_s
        self._stop = threading.Event()
        self._threads: list[threading.Thread] = []

    def _connect_default(self, url: str):
        from luna.mvp.wsclient import WsConnection  # local import keeps tests free of sockets
        return WsConnection.connect(url)

    def start(self) -> None:
        """One thread and one connection per slot. Each slot owns a fixed slice of the sorted market list."""
        if self._threads:
            return
        self._stop.clear()
        for slot in range(MAX_SLOTS):
            t = threading.Thread(target=self.run, kwargs={"slot": slot}, name=f"luna-ws-feed-{slot}", daemon=True)
            t.start()
            self._threads.append(t)

    def stop(self) -> None:
        self._stop.set()

    def run(self, max_sessions: int | None = None, slot: int = 0) -> None:
        attempt = 0
        sessions = 0
        while not self._stop.is_set() and (max_sessions is None or sessions < max_sessions):
            symbols = self.store.symbols()[slot * CHUNK:(slot + 1) * CHUNK]
            if not symbols:
                self._sleep(1.0)  # no market list yet, or this slot has no markets
                continue
            sessions += 1
            try:
                conn = (self._connect or self._connect_default)(self.url)
            except Exception as exc:  # any transport error: back off and retry
                self.store.last_error = type(exc).__name__
                attempt += 1
                self._sleep(min(2.0 ** min(attempt, 60), self._max_backoff))
                continue
            session = self.store.start_session(slot, symbols)
            channels = {PREFIX + symbol for symbol in symbols}
            try:
                conn.send_text(json.dumps({"id": 1, "connect": {}}))
                msg_id = 2
                for sym in symbols:
                    conn.send_text(json.dumps({"id": msg_id, "subscribe": {"channel": PREFIX + sym}}))
                    msg_id += 1
                while not self._stop.is_set():
                    kind, text = conn.recv_message()
                    if kind == "close":
                        break
                    received_ms = self._clock_ms()
                    for part in text.split("\n"):
                        part = part.strip()
                        if part == "{}":
                            conn.send_text("{}")  # keepalive reply, required within 25 s
                            continue
                        parsed = parse_publication(part)
                        if parsed is not None:
                            channel, data = parsed
                            if channel in channels and self.store.apply(
                                channel, data, received_ms, session=session
                            ):
                                attempt = 0
            except Exception as exc:
                self.store.last_error = type(exc).__name__
            finally:
                self.store.end_session(slot, session)
                try:
                    conn.close_quietly()
                except Exception:
                    pass
            attempt += 1
            self._sleep(min(2.0 ** min(attempt, 60), self._max_backoff))
