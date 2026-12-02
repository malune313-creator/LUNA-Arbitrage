"""LUNA MVP service: poll public books, hunt, gate every route, paper-apply atomically, publish status.

Paper only. This module has no order method and no credentials. Every trade is a ledger entry.
Fail closed: any feed failure is counted; too many in a row halts trading until an operator resets it.
"""
from __future__ import annotations

import json
import os
import time
from collections import Counter
from copy import deepcopy
from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path
from typing import Callable, Iterable, Iterator
from urllib.request import urlopen

from luna.controls import RunControls
from luna.data_quality import MarketFeedGate
from luna.discovery import PricedRoute
from luna.hunt_session import HuntReport, OpportunityRecorder, run_paper_hunt
from luna.paper_ledger import PaperLedger
from luna.paper_config import HUNT_CAPITAL
from luna.mvp.derived_min_quantity import OWNER_MAX_REFERENCE_AGE_MS, decision_freshness  # DECISION-7
from luna.risk_controls import AuditLog, ControlConfig, HaltStore
from luna.mvp.config import MvpConfig
from luna.orderbook import Level, OrderBook
from luna.mvp.feed import FeedError, books_from_poll, fetch_all, markets_for
from luna.mvp.rules import load_verified_rules
from luna.mvp.ws_feed import WsBookFeed, WsBookStore
from luna.request_budget import RequestBudgetPolicy, SlidingWindowRequestBudget

LABELS = {
    "mode": "PAPER ONLY",
    "fee": "official taker fee, base tier (nobitex.ir/pricing, 2026-11-23); VIP tiers not applied",
    "constraints": "operator-verified rules only; markets without them are not executable",
    "evidence": "single 5.5-minute recording; replay trades are NOT profit evidence",
}
DAY_MS = 86_400_000


def _now_ms() -> int:
    return int(time.time() * 1000)


def _atomic_json(path: Path, doc: dict) -> None:
    tmp = path.with_name(path.name + ".tmp")
    with tmp.open("w", encoding="utf-8") as fh:
        fh.write(json.dumps(doc, ensure_ascii=False, indent=2, default=str))
        fh.flush()
        os.fsync(fh.fileno())
    os.replace(tmp, path)


@dataclass
class ServiceState:
    last_error: str | None = None
    consecutive_failures: int = 0
    polls: int = 0
    snapshots_admitted: int = 0
    last_received_ms: int | None = None
    last_report: dict = field(default_factory=dict)


def _fingerprint(route: PricedRoute, books: dict) -> str | None:
    """Content fingerprint of every book a route uses. Same prices and sizes -> same fingerprint."""
    parts = []
    for symbol in sorted(route.markets):
        book = books.get(symbol)
        if book is None:
            return None
        parts.append((
            symbol,
            tuple((str(level.price), str(level.quantity)) for level in book.bids),
            tuple((str(level.price), str(level.quantity)) for level in book.asks),
        ))
    return repr(parts)


def _ref_summary(book, now_ms: int) -> dict | None:
    """Diagnostic only: status, age and top of book of the USDTIRT reference that gates every route."""
    if book is None:
        return None
    return {
        "status": book.status.name,
        "age_ms": now_ms - book.received_timestamp_ms,
        "bids": len(book.bids), "asks": len(book.asks),
        "best_bid": str(book.bids[0].price) if book.bids else None,
        "best_ask": str(book.asks[0].price) if book.asks else None,
    }


def _consume(book: OrderBook, side: str, base_qty: Decimal) -> list[tuple[str, Decimal]]:
    """Levels a fill of base_qty takes, best price first (asks for a buy, bids for a sell)."""
    levels = book.asks if side == "ask" else book.bids
    taken: list[tuple[str, Decimal]] = []
    remaining = base_qty
    for level in levels:
        if remaining <= 0:
            break
        amount = min(level.quantity, remaining)
        taken.append((str(level.price), amount))
        remaining -= amount
    return taken


def _depth_adjusted(book: OrderBook, used: dict) -> OrderBook | None:
    """The book with depth already consumed by applied paper trades removed.

    Conservative: a level keeps its consumed amount subtracted while it stays in the book, even if
    the venue later shows a larger quantity at that price. Returns None when a side has no depth
    left (the market is then not priced).
    """
    def remaining(levels, side):
        out = []
        for level in levels:
            qty = level.quantity - used.get((side, str(level.price)), Decimal("0"))
            if qty > 0:
                out.append(Level(level.price, qty))
        return tuple(out)

    bids = remaining(book.bids, "bid")
    asks = remaining(book.asks, "ask")
    if not bids or not asks:
        return None
    return OrderBook(book.symbol, bids, asks, book.exchange_timestamp_ms,
                     book.received_timestamp_ms, book.status)


def _book_fp(book) -> str:
    return repr((tuple((str(l.price), str(l.quantity)) for l in book.bids),
                 tuple((str(l.price), str(l.quantity)) for l in book.asks)))


class LunaService:
    def __init__(
        self,
        cfg: MvpConfig,
        *,
        opener: Callable | None = None,
        clock_ms: Callable[[], int] | None = None,
        sleep: Callable[[float], None] = time.sleep,
        monotonic: Callable[[], float] = time.monotonic,
        rules: dict | None = None,
    ) -> None:
        self.cfg = cfg
        self._rules = rules if rules is not None else load_verified_rules(cfg.market_rules_path)
        self._clock_ms = clock_ms if clock_ms is not None else (lambda: _now_ms())
        self._sleep = sleep
        self._ws_store = WsBookStore()
        self._ws = WsBookFeed(self._ws_store, url=cfg.ws_url, clock_ms=self._clock_ms, sleep=sleep) if cfg.feed_mode == "ws" else None
        self._source = "rest"
        self._ws_fallback_reason: str | None = None
        cfg.state_dir.mkdir(parents=True, exist_ok=True)
        ledger_doc = None
        if cfg.ledger_path.exists():
            ledger_doc = json.loads(cfg.ledger_path.read_text(encoding="utf-8"))
            self.ledger = PaperLedger.from_document(ledger_doc)
        else:
            self.ledger = PaperLedger.fresh()
        self.gate = MarketFeedGate(max_silence_ms=cfg.max_silence_ms)
        self.halts = HaltStore(cfg.halts_path)
        self.audit = AuditLog(cfg.audit_path, max_bytes=cfg.log_max_bytes)
        self.recorder = OpportunityRecorder(cfg.records_path, max_bytes=cfg.log_max_bytes)
        self.budget = SlidingWindowRequestBudget(RequestBudgetPolicy(cfg.request_budget_per_minute, 60.0), monotonic)
        self._opener = opener
        self.state = ServiceState()
        # route_id -> fingerprint of its books at the last snapshot it was seen in (bounded to the current snapshot).
        self._last_seen: dict[str, str] = {}
        # market -> book fingerprint at which an applied route used it. A market used by an applied
        # route is not reused by another route until its book content changes (conservative depth
        # model: overlapping routes cannot both book the same visible depth).
        self._consumed: dict[str, str] = {}
        self._cooldown: dict[str, int] = {}  # market -> ms until which it may not be reused
        # market -> {(side, price string): base quantity already consumed by applied paper trades}
        self._level_used: dict[str, dict[tuple[str, str], Decimal]] = {}
        if ledger_doc is not None and "dedupe" in ledger_doc:
            self._load_dedupe(ledger_doc["dedupe"])
        elif cfg.dedupe_path.exists():
            self._load_dedupe(json.loads(cfg.dedupe_path.read_text(encoding="utf-8")))
            if ledger_doc is None and (self._last_seen or self._consumed or self._cooldown or self._level_used):
                raise RuntimeError("legacy dedupe state exists without a ledger; reconcile before starting")
        elif self.ledger.trades:
            # Without dedupe state, a restart would book the same opportunities again. Refuse to start.
            raise RuntimeError("dedupe state missing while the ledger has trades; refusing to start")
        self._rule_totals: Counter = Counter()
        self._controls: dict[str, ControlConfig] = {
            "IRT": ControlConfig(cfg.max_cycle_loss_ratio, cfg.max_daily_loss_irt,
                                 cfg.max_consecutive_failures, str(cfg.kill_switch_path)),
            "USDT": ControlConfig(cfg.max_cycle_loss_ratio, cfg.max_daily_loss_usdt,
                                  cfg.max_consecutive_failures, str(cfg.kill_switch_path)),
        }

    # ---- helpers -------------------------------------------------------------
    def _realized_today(self, origin: str, now_ms: int) -> Decimal:
        day_start = now_ms - (now_ms % DAY_MS)
        total = Decimal("0")
        for trade in self.ledger.trades:
            if trade["origin"] == origin and trade["ts"] >= day_start:
                total += Decimal(trade["net_profit"])
        return total

    def _controls_for(self, origin: str, realized_today: Decimal) -> RunControls:
        return RunControls(
            config=self._controls[origin],
            halts=self.halts,
            audit=self.audit,
            realized_today=realized_today,
            consecutive_failures=self.state.consecutive_failures,
        )

    # Dedupe memory survives a restart (on a persistent disk), so a restart does not book an
    # opportunity again on the same unchanged books.
    def _load_dedupe(self, doc: dict) -> None:
        try:
            self._last_seen = {str(k): str(v) for k, v in doc["last_seen"].items()}
            self._consumed = {str(k): str(v) for k, v in doc["consumed"].items()}
            self._cooldown = {str(k): int(v) for k, v in doc["cooldown"].items()}
            self._level_used = {
                str(m): {(str(side), str(price)): Decimal(str(qty)) for side, price, qty in rows}
                for m, rows in doc.get("level_used", {}).items()
            }
        except (KeyError, TypeError, ValueError, AttributeError, ArithmeticError) as exc:
            # Fail closed: an unreadable memory means markets are treated as recently used.
            raise RuntimeError("dedupe state unreadable, refusing to start") from exc

    def _dedupe_document(self) -> dict:
        return {
            "last_seen": dict(sorted(self._last_seen.items())),
            "consumed": dict(sorted(self._consumed.items())),
            "cooldown": dict(sorted(self._cooldown.items())),
            "level_used": {m: [[side, price, str(qty)] for (side, price), qty in sorted(used.items())]
                           for m, used in sorted(self._level_used.items())},
        }

    def kill_switch_on(self) -> bool:
        return self.cfg.kill_switch_path.exists()

    # ---- one snapshot --------------------------------------------------------
    def step(self, payload: dict, received_ms: int) -> dict:
        return self.step_books(books_from_poll(payload, received_ms), received_ms)

    def step_books(self, books: dict, received_ms: int) -> dict:
        previous_dedupe = self._dedupe_document()
        self.gate.observe(books, received_ms)
        markets, constraints = markets_for(books, self.cfg.fee_taker_irt, self.cfg.fee_taker_usdt, self._rules)
        # Depth records of a level that is no longer in the book are cleared (the level was replaced).
        for symbol in list(self._level_used):
            book = books.get(symbol)
            if book is None:
                del self._level_used[symbol]
                continue
            live = {("bid", str(l.price)) for l in book.bids} | {("ask", str(l.price)) for l in book.asks}
            used = self._level_used[symbol]
            for key in [k for k in used if k not in live]:
                del used[key]
            if not used:
                del self._level_used[symbol]
        hunt_books = {}
        for symbol, book in books.items():
            adjusted = _depth_adjusted(book, self._level_used.get(symbol, {}))
            if adjusted is not None:
                hunt_books[symbol] = adjusted
        # Per-trade cap: the hunter sizes within this capital, so no trade takes the whole balance.
        capital = {"IRT": min(self.ledger.balance("IRT"), self.cfg.max_trade_irt),
                   "USDT": min(self.ledger.balance("USDT"), self.cfg.max_trade_usdt)}
        min_entry = {"IRT": self.cfg.min_entry_irt, "USDT": self.cfg.min_entry_usdt}
        eligible = [o for o in ("IRT", "USDT") if capital[o] >= min_entry[o]]
        if eligible:
            report: HuntReport = run_paper_hunt(
                markets, hunt_books, constraints, self.gate,
                now_ms=received_ms, capital={o: capital[o] for o in eligible},
                min_entry={o: min_entry[o] for o in eligible}, recorder=self.recorder,
                max_book_age_ms=OWNER_MAX_REFERENCE_AGE_MS,  # DECISION-7: at most 5 s
            )
        else:
            # Balance below minimum entry on both origins: idle, not an exception.
            report = HuntReport(received_ms, (), {}, {})
        self.state.snapshots_admitted += 1
        # The hunt measures book age at the fetch time. The decision is made later (the hunt can take
        # tens of seconds on a small host), so the age is checked again at decision time.
        decision_ms = self._clock_ms()
        # WS books arrive independently. Check their own local receive times, not the poll time.
        book_freshness = {
            symbol: decision_freshness(book.received_timestamp_ms, decision_ms)
            for symbol, book in books.items()
        }
        decisions = []
        allowed: list[PricedRoute] = []
        # Daily realized P&L per origin, computed once per snapshot (not once per route).
        today = {o: self._realized_today(o, received_ms) for o in ("IRT", "USDT")}
        # Losses planned earlier in this same plan count against the daily limit too.
        kept: dict[str, str] = {}      # routes still applied at these books (skipped as unchanged)
        allowed_fp: dict[str, str] = {}  # routes allowed now, with their fingerprint
        book_fps = {symbol: _book_fp(book) for symbol, book in books.items()}
        # Consumption expires as soon as a market's book changes.
        self._consumed = {m: fp for m, fp in self._consumed.items() if book_fps.get(m) == fp}
        claimed: dict[str, str] = {}   # markets claimed by routes allowed earlier in this snapshot
        cooldown_ms = int(self.cfg.market_cooldown_seconds * 1000)
        self._cooldown = {m: until for m, until in self._cooldown.items() if until > received_ms}
        cool_claim: dict[str, int] = {}
        for route in report.routes:
            fingerprint = _fingerprint(route, books)
            if fingerprint is None:
                decisions.append({"route_id": route.route_id, "origin": route.origin, "allowed": False,
                                  "rule": "MISSING_BOOK", "reason": "a leg has no book in this snapshot",
                                  "net_profit": str(route.net_profit)})
                continue
            if self._last_seen.get(route.route_id) == fingerprint:
                kept[route.route_id] = fingerprint
                # Same books as when this route was last applied: applying again would count one
                # opportunity many times. Skip it until a leg's book changes.
                decisions.append({"route_id": route.route_id, "origin": route.origin, "allowed": False,
                                  "rule": "UNCHANGED_BOOK", "reason": "books unchanged since last applied",
                                  "net_profit": str(route.net_profit)})
                continue
            stale_symbol = min((symbol for symbol in route.markets if not book_freshness[symbol][0]), default=None)
            # The cross-rate reference can age out during pricing even when it is not a route leg.
            if stale_symbol is None and not book_freshness.get("USDTIRT", (True, ""))[0]:
                stale_symbol = "USDTIRT"
            if stale_symbol is not None:
                decisions.append({"route_id": route.route_id, "origin": route.origin, "allowed": False,
                                  "rule": "STALE_AT_DECISION",
                                  "reason": book_freshness[stale_symbol][1],
                                  "symbol": stale_symbol,
                                  "book_age_ms": decision_ms - books[stale_symbol].received_timestamp_ms,
                                  "net_profit": str(route.net_profit)})
                continue
            # Losing routes keep their path to the loss controls; the minimum edge applies to profitable routes.
            if route.net_profit >= 0 and route.best_amount > 0 and route.net_profit / route.best_amount < self.cfg.min_edge_ratio:
                decisions.append({"route_id": route.route_id, "origin": route.origin, "allowed": False,
                                  "rule": "BELOW_MIN_EDGE",
                                  "reason": "net profit ratio below LUNA_MIN_EDGE_RATIO",
                                  "net_profit": str(route.net_profit)})
                continue
            cooling = [m for m in route.markets
                       if self._cooldown.get(m, 0) > received_ms or cool_claim.get(m, 0) > received_ms]
            if cooling:
                decisions.append({"route_id": route.route_id, "origin": route.origin, "allowed": False,
                                  "rule": "MARKET_COOLDOWN",
                                  "reason": "market traded recently: " + ",".join(sorted(cooling)),
                                  "net_profit": str(route.net_profit)})
                continue
            busy = [m for m in route.markets
                    if m in self._consumed or m in claimed]
            if busy:
                decisions.append({"route_id": route.route_id, "origin": route.origin, "allowed": False,
                                  "rule": "DEPTH_CONSUMED",
                                  "reason": "a market is already used by an applied route: " + ",".join(sorted(busy)),
                                  "net_profit": str(route.net_profit)})
                continue
            limit = self._controls[route.origin].max_daily_loss
            if route.net_profit < 0 and today[route.origin] + route.net_profit <= -limit:
                decisions.append({"route_id": route.route_id, "origin": route.origin, "allowed": False,
                                  "rule": "DAILY_LOSS_PLANNED",
                                  "reason": "planned losses in this snapshot would reach the daily limit",
                                  "net_profit": str(route.net_profit)})
                continue
            controls = self._controls_for(route.origin, today[route.origin])
            decision = controls.gate(route.route_id, allocated_capital=route.best_amount,
                                     net_profit=route.net_profit)
            decisions.append({"route_id": route.route_id, "origin": route.origin,
                              "allowed": decision.allowed, "rule": decision.rule,
                              "reason": decision.reason, "net_profit": str(route.net_profit)})
            if decision.allowed:
                allowed.append(route)
                today[route.origin] += route.net_profit
                allowed_fp[route.route_id] = fingerprint
                for m in route.markets:
                    claimed[m] = book_fps[m]
                    cool_claim[m] = received_ms + cooldown_ms
        applied = False
        ledger_error = None
        if allowed and self.kill_switch_on():
            ledger_error = "kill switch engaged before apply; nothing applied"
            allowed = []
        ledger = self.ledger
        if allowed:
            try:
                ledger = deepcopy(self.ledger)
                ledger.apply_plan(allowed, ts=received_ms)  # atomic in memory: all or nothing
                applied = True
            except ValueError as exc:
                ledger_error = str(exc)
        # Remember only routes that are really applied at these books. Denied routes are re-checked
        # by the controls on the next snapshot, so a cleared halt or kill switch takes effect.
        self._last_seen = dict(kept)
        if applied:
            self._last_seen.update(allowed_fp)
            self._consumed.update(claimed)
            self._cooldown.update(cool_claim)
            for route in allowed:
                for market, side, base_qty in route.leg_fills:
                    used = self._level_used.setdefault(market, {})
                    for price, taken in _consume(hunt_books[market], side, base_qty):
                        used[(side, price)] = used.get((side, price), Decimal("0")) + taken
        dedupe = self._dedupe_document()
        if applied or dedupe != previous_dedupe:
            try:
                ledger.save(self.cfg.ledger_path, dedupe=dedupe)
            except OSError:
                self._load_dedupe(previous_dedupe)
                raise
            self.ledger = ledger
        for d in decisions:
            self._rule_totals[d["rule"]] += 1
        self.state.last_received_ms = received_ms
        # These markets were excluded before the feed gate could evaluate them.
        eligibility_rejections = Counter(
            UNVERIFIED_MARKET_RULES=len(books.keys() - self._rules.keys()),
            NO_BOOK=len(self._rules.keys() - books.keys()),
        )
        # One evidence line per snapshot, readable from platform logs: what was found and decided.
        allowed_net = sum((r.net_profit for r in allowed), Decimal("0"))
        print("snapshot " + json.dumps({
            "received_ms": received_ms, "routes_found": len(report.routes), "allowed": len(allowed),
            "allowed_net_sum": str(allowed_net), "applied": applied,
            "rules": dict(Counter(d["rule"] for d in decisions)),
            "gate": dict(Counter(str(v).split(":")[0] for v in report.gate_rejections.values())
                         + eligibility_rejections),
            "diag": dict(report.diagnostics),
            "markets": len(markets), "books": len(books),
            "book_status": dict(Counter(str(b.status.name) for b in books.values())),
            "ref_usdtirt": _ref_summary(books.get("USDTIRT"), received_ms),
        }, sort_keys=True, default=str), flush=True)
        self.state.last_report = {
            "received_ms": received_ms,
            "markets": len(markets),
            "books": len(books),
            "routes_found": len(report.routes),
            "routes_allowed": len(allowed),
            "applied": applied,
            "ledger_error": ledger_error,
            "gate_rejections": dict(Counter(report.gate_rejections.values()) + eligibility_rejections),
            "diagnostics": dict(report.diagnostics),
            "decisions": decisions[:50],
        }
        return self._publish_status()

    # ---- feed poll -----------------------------------------------------------
    def start_ws(self) -> None:
        """Start the WebSocket reader (ws mode only). Safe to call in any mode."""
        if self._ws is not None:
            self._ws.start()

    def _ws_books(self, now_ms: int):
        if self._ws is None:
            return None
        books = self._ws_store.fresh(now_ms, self.cfg.ws_max_age_ms)
        if len(books) < self.cfg.ws_min_books:
            self._ws_fallback_reason = "INSUFFICIENT_FRESH_BOOKS"
            return None
        # The route cross-rate guard requires a fresh USDTIRT reference for every candidate.
        # A large partial WS set is not sufficient: use one complete REST snapshot instead.
        if self._rules and "USDTIRT" not in books:
            self._ws_fallback_reason = "MISSING_USDTIRT_REFERENCE"
            return None
        self._ws_fallback_reason = None
        return books

    def poll(self) -> dict:
        self.state.polls += 1
        now = self._clock_ms()
        ws_books = self._ws_books(now)
        if ws_books is not None:
            self._source = "ws"
            self.state.consecutive_failures = 0
            self.state.last_error = None
            doc = self.step_books(ws_books, now)
            print(f"poll ok source=ws books={len(ws_books)} received_ms={now}", flush=True)
            return doc
        self._source = "rest"
        started = time.monotonic()
        try:
            payload, received = fetch_all(
                base_url=self.cfg.base_url, budget=self.budget, clock_ms=self._clock_ms,
                opener=self._opener or urlopen,
            )
        except FeedError as exc:
            self.state.consecutive_failures += 1
            self.state.last_error = str(exc)
            # One line per poll: fetch time from this host (latency evidence, read from platform logs).
            print(f"poll failed fetch_ms={int((time.monotonic() - started) * 1000)} reason={exc}", flush=True)
            if self.state.consecutive_failures >= self.cfg.max_consecutive_failures:
                self.halts.halt(f"feed failures in a row: {self.state.consecutive_failures}")
            return self._publish_status()
        self.state.consecutive_failures = 0
        self.state.last_error = None
        fetch_ms = int((time.monotonic() - started) * 1000)
        step_started = time.monotonic()
        self._ws_store.set_symbols(k for k in payload if k != "status")
        doc = self.step(payload, received)
        print(f"poll ok fetch_ms={fetch_ms} step_ms={int((time.monotonic() - step_started) * 1000)} "
              f"received_ms={received}", flush=True)
        return doc

    def replay(self, records: Iterable[dict]) -> Iterator[dict]:
        """Process records in nondecreasing receive-time order through step()."""
        previous_ms = None
        for record_number, record in enumerate(records, start=1):
            ms = int(record["received_ms"])
            if previous_ms is not None and ms < previous_ms:
                raise ValueError(f"replay record {record_number}: received_ms {ms} precedes {previous_ms}")
            previous_ms = ms
            live_clock = self._clock_ms
            self._clock_ms = lambda ms=ms: ms
            try:
                status = self.step(record["payload"], ms)
            finally:
                self._clock_ms = live_clock
            yield status

    def run(self, *, cycles: int | None = None) -> None:
        from luna.mvp.options_refresh import OptionsRefresher
        refresher = OptionsRefresher(self.cfg.state_dir, clock_ms=self._clock_ms,
                                     taker_irt=self.cfg.fee_taker_irt, taker_usdt=self.cfg.fee_taker_usdt)
        done = 0
        while cycles is None or done < cycles:
            self.poll()
            refreshed = refresher.refresh_if_due()
            if refreshed is not None:
                self._options_summary = refreshed
            done += 1
            if cycles is None or done < cycles:
                self._sleep(float(self.cfg.poll_seconds))

    # ---- status --------------------------------------------------------------
    def _publish_status(self) -> dict:
        halt = self.halts.active()
        doc = {
            "labels": LABELS,
            "paper_only": True,
            "generated_ms": self._clock_ms(),
            "status": "halted" if halt else ("degraded" if self.state.consecutive_failures else "running"),
            "halt_reason": halt,
            "kill_switch": self.kill_switch_on(),
            "consecutive_failures": self.state.consecutive_failures,
            "polls": self.state.polls,
            "last_error": self.state.last_error,
            "warm_up_required_observations": self.gate.consecutive,
            "execution_blocked_reason": None if self._rules else "NO_VERIFIED_MARKET_RULES: tick, step and minimum quantity are not verified, so no market is executable",
            "feed": {"mode": self.cfg.feed_mode, "source": self._source,
                     "ws_connected": bool(self._ws_store.connected) if self._ws else False,
                     "ws_fresh_books": len(self._ws_store.fresh(self._clock_ms(), self.cfg.ws_max_age_ms)) if self._ws else 0,
                     "ws_publications": self._ws_store.publications, "ws_dropped": self._ws_store.dropped,
                     "ws_last_error": self._ws_store.last_error,
                     "ws_fallback_reason": self._ws_fallback_reason,
                     "ws_ref_drops": dict(self._ws_store.ref_drops),
                     "ws_ref_book_removed": self._ws_store.ref_book_removed,
                     "ws_ref_publications": self._ws_store.ref_publications},
            "options_snapshot": getattr(self, "_options_summary", None),
            "balances": {k: str(self.ledger.balance(k)) for k in ("IRT", "USDT")},
            "realized": {k: str(self.ledger.realized(k)) for k in ("IRT", "USDT")},
            "trades_total": len(self.ledger.trades),
            "trades_last_hour": sum(1 for t in self.ledger.trades if t["ts"] >= self._clock_ms() - 3_600_000),
            "cooldowns": sorted(
                [{"market": m, "seconds_left": int((until - self._clock_ms()) / 1000)}
                 for m, until in self._cooldown.items() if until > self._clock_ms()],
                key=lambda c: -c["seconds_left"])[:50],
            "rule_totals": dict(self._rule_totals),
            "snapshots_admitted": self.state.snapshots_admitted,
            "daily_loss_remaining": {
                "IRT": str(self.cfg.max_daily_loss_irt + min(Decimal("0"), self._realized_today("IRT", self._clock_ms()))),
                "USDT": str(self.cfg.max_daily_loss_usdt + min(Decimal("0"), self._realized_today("USDT", self._clock_ms()))),
            },
            "last_snapshot": self.state.last_report,
        }
        _atomic_json(self.cfg.status_path, doc)
        return doc

    def close(self) -> None:
        self.halts.close()
