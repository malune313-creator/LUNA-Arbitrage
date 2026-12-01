"""MVP service: gating, kill switch, feed-failure halt, atomic paper apply, restart. Paper only."""
from __future__ import annotations

import json
import os
import urllib.error
from dataclasses import replace
from decimal import Decimal as D

import pytest

from luna.discovery import PricedRoute
from luna.hunt_session import HuntReport
from luna.market_constraints import MarketConstraints
from luna.mvp import service as svc_mod
from luna.mvp.config import MvpConfig
from luna.mvp.feed import books_from_poll
from luna.mvp.service import LunaService


@pytest.fixture(autouse=True)
def _pin_wall_clock(monkeypatch):
    # Books carry fixed fetch times. Without an injected clock, the decision-time clock follows the
    # snapshot being stepped (age 0, fresh). Tests that check staleness inject their own clock.
    # A decision clock earlier than the snapshot is a future timestamp, which the freshness check rejects.
    current = {"ms": 0}
    original_step = svc_mod.LunaService.step

    def step_tracking_time(self, payload, received_ms, *a, **kw):
        current["ms"] = received_ms
        return original_step(self, payload, received_ms, *a, **kw)

    monkeypatch.setattr(svc_mod.LunaService, "step", step_tracking_time)
    monkeypatch.setattr(svc_mod, "_now_ms", lambda: current["ms"])


def _payload() -> dict:
    return {
        "status": "ok",
        "BTCIRT": {"bids": [["6000000000", "0.1"]], "asks": [["6000100000", "0.1"]]},
        "BTCUSDT": {"bids": [["60000", "0.1"]], "asks": [["60001", "0.1"]]},
        "USDTIRT": {"bids": [["100000", "10"]], "asks": [["100100", "10"]]},
    }


def _cfg(tmp_path, **kw) -> MvpConfig:
    base = dict(state_dir=tmp_path / "state", base_url="https://example.invalid",
                max_consecutive_failures=2)
    base.update(kw)
    return MvpConfig(**base)


def _route(origin="IRT", amount=D("1000000"), profit=D("5000")) -> PricedRoute:
    return PricedRoute(
        route_id=f"R-{origin}-{amount}", origin=origin, assets=(origin, "BTC", "USDT", origin),
        hop_count=3, markets=frozenset({"BTCIRT", "BTCUSDT", "USDTIRT"}), best_amount=amount,
        final_amount=amount + profit, net_profit=profit, capacity=amount * 10,
    )


def _force_routes(monkeypatch, routes):
    def fake_hunt(markets, books, constraints, feed_gate, *, now_ms, capital, min_entry, recorder=None, **kw):
        feed_gate.admit(markets, books, now_ms)  # keep the real gate path exercised
        report = HuntReport(now_ms, tuple(routes), {}, {})
        if recorder is not None:
            recorder.write(report)
        return report
    monkeypatch.setattr(svc_mod, "run_paper_hunt", fake_hunt)


def _warm(svc: LunaService, n: int = 4, start: int = 1_000_000) -> None:
    for i in range(n):
        svc.step(_payload(), start + i * 1000)


def test_no_warm_up_means_no_routes_and_status_written(tmp_path):
    svc = LunaService(_cfg(tmp_path))
    doc = svc.step(_payload(), 1_000_000)
    assert doc["paper_only"] is True
    assert doc["labels"]["mode"] == "PAPER ONLY"
    assert doc["trades_total"] == 0
    assert (tmp_path / "state" / "status.json").exists()
    svc.close()


def test_snapshot_reports_missing_rules_and_books(tmp_path, capsys):
    constraint = MarketConstraints(D("1"), D("0.001"), D("0.001"), D("1"))
    rules = {symbol: constraint for symbol in ("BTCIRT", "ETHIRT", "USDTIRT")}
    svc = LunaService(_cfg(tmp_path), rules=rules)
    try:
        doc = svc.step(_payload(), 1_000_000)
    finally:
        svc.close()

    snapshot = doc["last_snapshot"]
    assert snapshot["markets"] == 2
    assert doc["trades_total"] == 0
    evidence = json.loads(capsys.readouterr().out.removeprefix("snapshot "))
    for reason in ("UNVERIFIED_MARKET_RULES", "NO_BOOK"):
        assert snapshot["gate_rejections"][reason] == 1
        assert evidence["gate"][reason] == 1


def test_kill_switch_blocks_every_route(tmp_path, monkeypatch):
    cfg = _cfg(tmp_path)
    svc = LunaService(cfg)
    _warm(svc)
    _force_routes(monkeypatch, [_route()])
    cfg.kill_switch_path.write_text("stop", encoding="utf-8")
    doc = svc.step(_payload(), 2_000_000)
    decisions = doc["last_snapshot"]["decisions"]
    assert decisions and all(not d["allowed"] for d in decisions)
    assert {d["rule"] for d in decisions} == {"KILL_SWITCH"}
    assert svc.ledger.trades == []
    svc.close()


def test_allowed_route_is_applied_atomically_and_survives_restart(tmp_path, monkeypatch):
    cfg = _cfg(tmp_path)
    svc = LunaService(cfg)
    _warm(svc)  # warm-up admits nothing, so no routes are applied here
    _force_routes(monkeypatch, [_route(profit=D("5000"))])
    svc.step(_payload(), 2_000_000)
    assert svc.ledger.balance("IRT") == D("100000000") + D("5000")
    assert len(svc.ledger.trades) == 1
    svc.close()
    reloaded = LunaService(cfg)
    assert reloaded.ledger.balance("IRT") == D("100000000") + D("5000")
    assert len(reloaded.ledger.trades) == 1
    reloaded.close()


def test_loss_beyond_cycle_limit_is_denied(tmp_path, monkeypatch):
    cfg = _cfg(tmp_path, max_cycle_loss_ratio=D("0.005"))
    svc = LunaService(cfg)
    _warm(svc)
    _force_routes(monkeypatch, [_route(amount=D("1000000"), profit=D("-20000"))])
    doc = svc.step(_payload(), 2_000_000)
    rules = [d["rule"] for d in doc["last_snapshot"]["decisions"]]
    assert rules == ["CYCLE_LOSS_LIMIT"]
    assert svc.ledger.trades == []
    svc.close()


def test_daily_loss_halts_origin_and_persists(tmp_path, monkeypatch):
    cfg = _cfg(tmp_path, max_daily_loss_irt=D("1000"), max_cycle_loss_ratio=D("0.5"))
    svc = LunaService(cfg)
    # A small loss passes the cycle check but breaks the daily limit once it is booked.
    svc.ledger._balances["IRT"] = D("100000000")
    svc.ledger.trades.append({"ts": 2_000_000, "route_id": "old", "origin": "IRT", "amount": "1",
                              "net_profit": "-2000", "balance_after": "0"})
    _warm(svc)
    _force_routes(monkeypatch, [_route(profit=D("1"))])
    doc = svc.step(_payload(), 2_000_000)
    assert doc["last_snapshot"]["decisions"][0]["rule"] == "DAILY_LOSS_LIMIT"
    assert svc.halts.active() is not None
    svc.close()


def test_feed_failures_halt_after_threshold(tmp_path):
    def failing_opener(request, timeout):
        raise urllib.error.URLError("unreachable")
    svc = LunaService(_cfg(tmp_path, max_consecutive_failures=2), opener=failing_opener)
    first = svc.poll()
    assert first["status"] == "degraded" and first["consecutive_failures"] == 1
    second = svc.poll()
    assert second["status"] == "halted"
    assert "feed failures" in second["halt_reason"]
    assert second["last_error"] == "transport failure: URLError"
    svc.close()


def test_feed_non_ok_payload_is_a_failure_not_a_book(tmp_path):
    class Resp:
        status = 200
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def read(self): return json.dumps({"status": "error", "message": "nope"}).encode()
    svc = LunaService(_cfg(tmp_path, max_consecutive_failures=5), opener=lambda req, timeout: Resp())
    doc = svc.poll()
    assert doc["consecutive_failures"] == 1
    assert doc["last_error"] == "payload status is not ok"
    assert svc.ledger.trades == []
    svc.close()


def test_reset_halt_requires_operator(tmp_path):
    from luna.risk_controls import HaltStore
    store = HaltStore(tmp_path / "h.sqlite")
    store.halt("x")
    with pytest.raises(ValueError):
        store.reset("")
    store.reset("ops")
    assert store.active() is None
    store.close()


def test_config_refuses_unsafe_or_invalid_values(tmp_path):
    from luna.mvp.config import ConfigError
    with pytest.raises(ConfigError):
        MvpConfig.from_env({})
    with pytest.raises(ConfigError):
        MvpConfig.from_env({"LUNA_STATE_DIR": str(tmp_path), "LUNA_BASE_URL": "http://insecure.example"})
    with pytest.raises(ConfigError):
        MvpConfig.from_env({"LUNA_STATE_DIR": str(tmp_path), "LUNA_MAX_CYCLE_LOSS_RATIO": "0"})
    with pytest.raises(ConfigError):
        MvpConfig.from_env({"LUNA_STATE_DIR": str(tmp_path), "LUNA_POLL_SECONDS": "0.5"})
    ok = MvpConfig.from_env({"LUNA_STATE_DIR": str(tmp_path)})
    assert ok.base_url.startswith("https://")


def test_unchanged_books_are_not_applied_twice(tmp_path, monkeypatch):
    """Regression: the same route on the same books was booked every poll (live finding 2026-11-22)."""
    svc = LunaService(_cfg(tmp_path))
    _warm(svc)
    _force_routes(monkeypatch, [_route(profit=D("5000"))])
    svc.step(_payload(), 2_000_000)
    svc.step(_payload(), 2_005_000)  # identical books
    svc.step(_payload(), 2_010_000)
    assert len(svc.ledger.trades) == 1
    rules = [d["rule"] for d in svc.state.last_report["decisions"]]
    assert rules == ["UNCHANGED_BOOK"]
    svc.close()


def test_changed_book_allows_the_route_again(tmp_path, monkeypatch):
    svc = LunaService(_cfg(tmp_path, market_cooldown_seconds=D("0")))  # isolate the depth rule
    _warm(svc)
    _force_routes(monkeypatch, [_route(profit=D("5000"))])
    svc.step(_payload(), 2_000_000)
    moved = _payload()
    # Every leg changed: a route with any unchanged, consumed leg stays blocked (depth model).
    moved["USDTIRT"] = {"bids": [["100000", "9"]], "asks": [["100100", "10"]]}
    moved["BTCIRT"] = {"bids": [["6000000000", "0.09"]], "asks": [["6000100000", "0.1"]]}
    moved["BTCUSDT"] = {"bids": [["60000", "0.09"]], "asks": [["60001", "0.1"]]}
    svc.step(moved, 2_005_000)
    assert len(svc.ledger.trades) == 2
    svc.close()


def test_denied_route_is_rechecked_not_remembered(tmp_path, monkeypatch):
    cfg = _cfg(tmp_path)
    svc = LunaService(cfg)
    _warm(svc)
    _force_routes(monkeypatch, [_route()])
    cfg.kill_switch_path.write_text("stop", encoding="utf-8")
    svc.step(_payload(), 2_000_000)
    cfg.kill_switch_path.unlink()
    svc.step(_payload(), 2_005_000)  # same books, kill switch now off: must be allowed
    assert len(svc.ledger.trades) == 1
    svc.close()


def test_overlapping_routes_do_not_book_the_same_market(tmp_path, monkeypatch):
    """Depth model: two routes sharing a market in one snapshot cannot both be booked."""
    svc = LunaService(_cfg(tmp_path, market_cooldown_seconds=D("0")))  # isolate the depth rule
    _warm(svc)
    a = _route(amount=D("1000000"), profit=D("5000"))
    b = PricedRoute(route_id="R-other", origin="IRT", assets=("IRT", "BTC", "USDT", "IRT"), hop_count=3,
                    markets=frozenset({"BTCIRT", "USDTIRT"}), best_amount=D("1000000"),
                    final_amount=D("1005000"), net_profit=D("4000"), capacity=D("10000000"))
    _force_routes(monkeypatch, [a, b])
    svc.step(_payload(), 2_000_000)
    assert len(svc.ledger.trades) == 1
    rules = {d["route_id"]: d["rule"] for d in svc.state.last_report["decisions"]}
    assert rules[b.route_id] == "DEPTH_CONSUMED"
    svc.close()


def test_consumed_market_frees_when_its_book_changes(tmp_path, monkeypatch):
    svc = LunaService(_cfg(tmp_path, market_cooldown_seconds=D("0")))  # isolate the depth rule
    _warm(svc)
    _force_routes(monkeypatch, [_route(profit=D("5000"))])
    svc.step(_payload(), 2_000_000)
    blocked = _payload()
    blocked["BTCUSDT"] = {"bids": [["60000", "0.2"]], "asks": [["60001", "0.1"]]}  # one leg moved
    svc.step(blocked, 2_005_000)
    assert len(svc.ledger.trades) == 1  # other legs unchanged, still consumed
    moved = _payload()
    moved["BTCUSDT"] = {"bids": [["60000", "0.2"]], "asks": [["60001", "0.1"]]}
    moved["BTCIRT"] = {"bids": [["6000000000", "0.2"]], "asks": [["6000100000", "0.1"]]}
    moved["USDTIRT"] = {"bids": [["100000", "9"]], "asks": [["100100", "10"]]}
    _force_routes(monkeypatch, [_route(profit=D("5000"))])
    svc.step(moved, 2_010_000)
    assert len(svc.ledger.trades) == 2
    svc.close()


def test_trade_size_is_capped_below_full_balance(tmp_path, monkeypatch):
    """Sizing cap: the hunter receives at most max_trade_irt, never the whole balance."""
    seen = {}
    def fake_hunt(markets, books, constraints, feed_gate, *, now_ms, capital, min_entry, recorder=None, **kw):
        seen.update(capital)
        feed_gate.admit(markets, books, now_ms)
        return HuntReport(now_ms, (), {}, {})
    monkeypatch.setattr(svc_mod, "run_paper_hunt", fake_hunt)
    svc = LunaService(_cfg(tmp_path, max_trade_irt=D("10000000"), max_trade_usdt=D("10")))
    svc.step(_payload(), 1_000_000)
    assert seen["IRT"] == D("10000000") and seen["USDT"] == D("10")
    svc.close()


def test_market_cooldown_blocks_reuse_then_expires(tmp_path, monkeypatch):
    svc = LunaService(_cfg(tmp_path, market_cooldown_seconds=D("300")))
    _warm(svc)
    _force_routes(monkeypatch, [_route(profit=D("5000"))])
    svc.step(_payload(), 2_000_000)
    moved = _payload()
    moved["USDTIRT"] = {"bids": [["100000", "9"]], "asks": [["100100", "10"]]}
    moved["BTCIRT"] = {"bids": [["6000000000", "0.09"]], "asks": [["6000100000", "0.1"]]}
    moved["BTCUSDT"] = {"bids": [["60000", "0.09"]], "asks": [["60001", "0.1"]]}
    svc.step(moved, 2_010_000)  # 10 s later, books changed: cooldown still blocks
    assert len(svc.ledger.trades) == 1
    assert svc.state.last_report["decisions"][0]["rule"] == "MARKET_COOLDOWN"
    later = _payload()
    later["USDTIRT"] = {"bids": [["100000", "8"]], "asks": [["100100", "10"]]}
    later["BTCIRT"] = {"bids": [["6000000000", "0.08"]], "asks": [["6000100000", "0.1"]]}
    later["BTCUSDT"] = {"bids": [["60000", "0.08"]], "asks": [["60001", "0.1"]]}
    svc.step(later, 2_000_000 + 301_000)  # after cooldown
    assert len(svc.ledger.trades) == 2
    svc.close()


def _payload_eth() -> dict:
    p = _payload()
    p["ETHIRT"] = {"bids": [["300000000", "1"]], "asks": [["300100000", "1"]]}
    p["ETHUSDT"] = {"bids": [["3000", "1"]], "asks": [["3001", "1"]]}
    p["ETHBTC"] = {"bids": [["0.05", "1"]], "asks": [["0.0501", "1"]]}
    return p


def _eth_route(net: D) -> PricedRoute:
    return PricedRoute(
        route_id="R-ETH", origin="IRT", assets=("IRT", "ETH", "BTC", "IRT"),
        hop_count=3, markets=frozenset({"ETHIRT", "ETHUSDT", "ETHBTC"}), best_amount=D("1000000"),
        final_amount=D("1000000") + net, net_profit=net, capacity=D("10000000"),
    )


def test_daily_loss_counts_losses_already_planned_in_the_same_snapshot(tmp_path, monkeypatch):
    # Each route is within the per-cycle limit (5,000 rial on 1,000,000), but together they
    # exceed the daily limit of 5,000 rial. The second route must be denied.
    cfg = _cfg(tmp_path, max_daily_loss_irt=D("5000"), market_cooldown_seconds=D("0"))
    svc = LunaService(cfg)
    for i in range(4):
        svc.step(_payload_eth(), 1_000_000 + i * 1000)
    _force_routes(monkeypatch, [_route(profit=D("-4000")), _eth_route(D("-4000"))])
    doc = svc.step(_payload_eth(), 2_000_000)
    rules = {d["route_id"]: d["rule"] for d in doc["last_snapshot"]["decisions"]}
    assert rules[_route(profit=D("-4000")).route_id] == "ALLOWED"
    assert rules["R-ETH"] == "DAILY_LOSS_PLANNED"
    assert len(svc.ledger.trades) == 1
    svc.close()


@pytest.mark.parametrize("legacy", [False, True])
def test_restart_does_not_rebook_a_route_on_unchanged_books(tmp_path, monkeypatch, legacy):
    cfg = _cfg(tmp_path)
    svc = LunaService(cfg)
    _warm(svc)
    _force_routes(monkeypatch, [_route()])
    svc.step(_payload(), 2_000_000)
    assert len(svc.ledger.trades) == 1
    svc.close()
    if legacy:
        doc = json.loads(cfg.ledger_path.read_text(encoding="utf-8"))
        cfg.dedupe_path.write_text(json.dumps(doc.pop("dedupe")), encoding="utf-8")
        cfg.ledger_path.write_text(json.dumps(doc), encoding="utf-8")

    restarted = LunaService(cfg)  # same state directory, same books
    doc = restarted.step(_payload(), 3_000_000)
    rules = {d["rule"] for d in doc["last_snapshot"]["decisions"]}
    assert rules == {"UNCHANGED_BOOK"}
    assert len(restarted.ledger.trades) == 1
    restarted.close()


def test_books_too_old_at_decision_time_are_not_applied(tmp_path, monkeypatch):
    # The fetch happened at 1_000_000 ms; the decision is made 31 s later (slow step on a small host).
    # Books older than HUNT_MAX_BOOK_AGE_MS at decision time must not be applied.
    now = {"ms": 0}
    cfg = _cfg(tmp_path)
    svc = LunaService(cfg, clock_ms=lambda: now["ms"])
    now["ms"] = 1_000_000
    _warm(svc)
    _force_routes(monkeypatch, [_route()])
    now["ms"] = 1_010_000 + 31_000
    doc = svc.step(_payload(), 1_010_000)
    rules = {d["rule"] for d in doc["last_snapshot"]["decisions"]}
    assert rules == {"STALE_AT_DECISION"}
    assert svc.ledger.trades == []
    svc.close()


def test_fresh_books_at_decision_time_are_applied(tmp_path, monkeypatch):
    now = {"ms": 0}
    cfg = _cfg(tmp_path)
    svc = LunaService(cfg, clock_ms=lambda: now["ms"])
    now["ms"] = 2_000_000
    _warm(svc, start=1_900_000)
    _force_routes(monkeypatch, [_route()])
    now["ms"] = 2_000_000 + 5_000
    svc.step(_payload(), 2_000_000)
    assert len(svc.ledger.trades) == 1
    svc.close()


def _two_level_payload() -> dict:
    p = _payload()
    p["BTCIRT"] = {"bids": [["6000000000", "0.1"]],
                   "asks": [["6000100000", "0.1"], ["6000200000", "0.1"]]}
    return p


def test_consumed_depth_is_removed_from_the_next_hunt_input(tmp_path, monkeypatch):
    cfg = _cfg(tmp_path)
    svc = LunaService(cfg, clock_ms=lambda: 2_000_000)
    seen = []

    def fake_hunt(markets, books, constraints, feed_gate, *, now_ms, capital, min_entry, recorder=None, **kw):
        seen.append(books)
        return HuntReport(now_ms, tuple(routes_now), {}, {})

    monkeypatch.setattr(svc_mod, "run_paper_hunt", fake_hunt)
    routes_now = []
    for i in range(4):
        svc.step(_two_level_payload(), 1_000_000 + i * 1000)
    # One applied route buys 0.15 BTC: 0.1 at the first ask level, 0.05 at the second.
    routes_now = [PricedRoute(
        route_id="R-DEPTH", origin="IRT", assets=("IRT", "BTC", "USDT", "IRT"), hop_count=3,
        markets=frozenset({"BTCIRT", "BTCUSDT", "USDTIRT"}), best_amount=D("1000000"),
        final_amount=D("1005000"), net_profit=D("5000"), capacity=D("10000000"),
        leg_fills=(("BTCIRT", "ask", D("0.15")),),
    )]
    svc.step(_two_level_payload(), 2_000_000)
    assert len(svc.ledger.trades) == 1
    # Next snapshot: the first level is used up, the second has 0.05 left.
    svc.step(_two_level_payload(), 2_001_000)
    asks = seen[-1]["BTCIRT"].asks
    assert [(str(l.price), str(l.quantity)) for l in asks] == [("6000200000", "0.05")]
    svc.close()


def test_depth_record_clears_when_its_level_leaves_the_book(tmp_path, monkeypatch):
    cfg = _cfg(tmp_path)
    svc = LunaService(cfg, clock_ms=lambda: 2_000_000)
    svc._level_used = {"BTCIRT": {("ask", "6000100000"): D("0.1")}}
    seen = []

    def fake_hunt(markets, books, constraints, feed_gate, *, now_ms, capital, min_entry, recorder=None, **kw):
        seen.append(books)
        return HuntReport(now_ms, (), {}, {})

    monkeypatch.setattr(svc_mod, "run_paper_hunt", fake_hunt)
    p = _payload()
    p["BTCIRT"] = {"bids": [["6000000000", "0.1"]], "asks": [["6000300000", "0.1"]]}  # old level gone
    svc.step(p, 1_000_000)
    assert svc._level_used == {}
    assert [(str(l.price), str(l.quantity)) for l in seen[-1]["BTCIRT"].asks] == [("6000300000", "0.1")]
    svc.close()


def test_ledger_trades_must_reconcile_with_realized_pnl(tmp_path, monkeypatch):
    cfg = _cfg(tmp_path)
    svc = LunaService(cfg, clock_ms=lambda: 2_000_000)
    _warm(svc)
    _force_routes(monkeypatch, [_route()])
    svc.step(_payload(), 2_000_000)
    svc.close()
    doc = json.loads(cfg.ledger_path.read_text(encoding="utf-8"))
    doc["trades"] = []  # erase the trade but keep balances and realized consistent with each other
    cfg.ledger_path.write_text(json.dumps(doc), encoding="utf-8")
    with pytest.raises(ValueError, match="trades do not reconcile"):
        LunaService(cfg, clock_ms=lambda: 2_000_000)


def test_failed_ledger_commit_retries_once_after_restart(tmp_path, monkeypatch):
    cfg = _cfg(tmp_path)
    svc = LunaService(cfg, clock_ms=lambda: 2_000_000)
    try:
        _warm(svc)
        _force_routes(monkeypatch, [_route()])
        replace_file = os.replace

        def fail_ledger_replace(source, target):
            if target == cfg.ledger_path:
                raise OSError("interrupted ledger write")
            replace_file(source, target)

        with monkeypatch.context() as failure:
            failure.setattr(os, "replace", fail_ledger_replace)
            with pytest.raises(OSError, match="interrupted ledger write"):
                svc.step(_payload(), 2_000_000)
        assert not cfg.ledger_path.exists()
        assert not cfg.dedupe_path.exists()
        assert not svc.ledger.trades
    finally:
        svc.close()

    for _ in range(2):
        restarted = LunaService(cfg, clock_ms=lambda: 2_000_000)
        try:
            restarted.step(_payload(), 2_000_000)
            assert len(restarted.ledger.trades) == 1
        finally:
            restarted.close()


def test_restart_refused_when_trades_exist_but_dedupe_state_is_missing(tmp_path, monkeypatch):
    cfg = _cfg(tmp_path)
    svc = LunaService(cfg, clock_ms=lambda: 2_000_000)
    _warm(svc)
    _force_routes(monkeypatch, [_route()])
    svc.step(_payload(), 2_000_000)
    svc.close()
    ledger_doc = json.loads(cfg.ledger_path.read_text(encoding="utf-8"))
    del ledger_doc["dedupe"]
    cfg.ledger_path.write_text(json.dumps(ledger_doc), encoding="utf-8")
    with pytest.raises(RuntimeError, match="dedupe state missing"):
        LunaService(cfg, clock_ms=lambda: 2_000_000)


@pytest.mark.parametrize("has_consumed_depth", [False, True])
def test_legacy_dedupe_without_ledger(tmp_path, has_consumed_depth):
    cfg = _cfg(tmp_path)
    cfg.state_dir.mkdir()
    state = {
        "last_seen": {},
        "consumed": {"BTCIRT": "book fingerprint"} if has_consumed_depth else {},
        "cooldown": {},
        "level_used": {},
    }
    cfg.dedupe_path.write_text(json.dumps(state), encoding="utf-8")

    if has_consumed_depth:
        with pytest.raises(RuntimeError, match="legacy dedupe state exists without a ledger"):
            LunaService(cfg)
    else:
        svc = LunaService(cfg)
        try:
            assert svc.ledger.trades == []
        finally:
            svc.close()

    assert json.loads(cfg.dedupe_path.read_text(encoding="utf-8")) == state
    assert not cfg.ledger_path.exists()


def test_balance_below_min_entry_is_idle_not_a_crash(tmp_path, monkeypatch):
    cfg = _cfg(tmp_path)
    svc = LunaService(cfg, clock_ms=lambda: 2_000_000)
    _warm(svc)
    monkeypatch.setattr(svc.ledger, "balance", lambda asset: D("1"))
    seen = []
    def fake_hunt(markets, books, constraints, feed_gate, *, now_ms, capital, min_entry, recorder=None, **kw):
        seen.append(dict(capital))
        return HuntReport(now_ms, (), {}, {})
    monkeypatch.setattr(svc_mod, "run_paper_hunt", fake_hunt)
    doc = svc.step(_payload(), 2_000_000)  # must not raise
    assert doc["status"] == "running"
    assert all("IRT" not in c for c in seen) or seen == []
    svc.close()


def test_replay_uses_each_record_time_as_the_clock(tmp_path, monkeypatch):
    cfg = _cfg(tmp_path)
    svc = LunaService(cfg, clock_ms=lambda: 10**13)  # wall clock far from the recording
    _force_routes(monkeypatch, [_route()])
    records = [{"received_ms": 1_000_000 + i * 1000, "payload": _payload()} for i in range(4)]
    docs = []
    for doc in svc.replay(records):
        assert svc._clock_ms() == 10**13
        docs.append(doc)
    assert [doc["generated_ms"] for doc in docs] == [record["received_ms"] for record in records]
    rules = {d["rule"] for doc in docs for d in doc["last_snapshot"]["decisions"]}
    assert rules == {"ALLOWED", "MARKET_COOLDOWN", "UNCHANGED_BOOK", "DEPTH_CONSUMED"} & rules
    assert "STALE_AT_DECISION" not in rules
    assert "ALLOWED" in rules
    svc.close()


def test_ws_uses_rest_snapshot_when_fresh_reference_market_is_missing(tmp_path):
    """A large partial WS set must not bypass the required USDTIRT cross-rate reference."""
    class Resp:
        status = 200
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def read(self): return json.dumps(_payload()).encode()

    now = 2_000_000
    cfg = _cfg(tmp_path, feed_mode="ws", ws_min_books=2, ws_max_age_ms=10_000)
    rules = {"BTCIRT": MarketConstraints(D("1"), D("0.000001"), D("0.000001"), D("1"))}
    svc = LunaService(cfg, opener=lambda request, timeout: Resp(), clock_ms=lambda: now, rules=rules)
    svc._ws_store.apply("public:orderbook-BTCIRT", _payload()["BTCIRT"], now)
    svc._ws_store.apply("public:orderbook-BTCUSDT", _payload()["BTCUSDT"], now)

    assert svc._ws_books(now) is None
    doc = svc.poll()

    assert svc._source == "rest"
    assert doc["feed"]["source"] == "rest"
    assert doc["feed"]["ws_fallback_reason"] == "MISSING_USDTIRT_REFERENCE"
    assert doc["last_snapshot"]["received_ms"] == now
    svc.close()


def test_ws_accepts_fresh_snapshot_when_reference_market_is_present(tmp_path):
    now = 2_000_000
    payload = _payload()
    cfg = _cfg(tmp_path, feed_mode="ws", ws_min_books=2, ws_max_age_ms=10_000)
    svc = LunaService(cfg, clock_ms=lambda: now)
    for symbol in ("BTCIRT", "BTCUSDT", "USDTIRT"):
        svc._ws_store.apply("public:orderbook-" + symbol, payload[symbol], now)

    books = svc._ws_books(now)
    assert books is not None
    assert "USDTIRT" in books
    assert svc._ws_fallback_reason is None
    svc.close()


def _decision_rules_at(monkeypatch, tmp_path, age_ms):
    now = {"ms": 0}
    cfg = _cfg(tmp_path)
    svc = LunaService(cfg, clock_ms=lambda: now["ms"])
    now["ms"] = 1_000_000
    _warm(svc)
    _force_routes(monkeypatch, [_route()])
    now["ms"] = 1_010_000 + age_ms
    doc = svc.step(_payload(), 1_010_000)
    rules = {d["rule"] for d in doc["last_snapshot"]["decisions"]}
    svc.close()
    return rules


def test_book_just_over_5_seconds_is_rejected_at_decision_time(tmp_path, monkeypatch):
    # DECISION-7: maximum reference age is 5000 ms. 5001 ms is stale.
    assert _decision_rules_at(monkeypatch, tmp_path / "over", 5_001) == {"STALE_AT_DECISION"}


def test_book_exactly_5_seconds_old_is_not_rejected_for_age(tmp_path, monkeypatch):
    # 5000 ms is the limit itself: not stale.
    assert "STALE_AT_DECISION" not in _decision_rules_at(monkeypatch, tmp_path / "edge", 5_000)


def test_older_ws_leg_is_rejected_even_when_poll_is_fresh(tmp_path, monkeypatch):
    received_ms = 1_010_000
    with_clock = LunaService(_cfg(tmp_path), clock_ms=lambda: received_ms + 2)
    _warm(with_clock)
    _force_routes(monkeypatch, [_route()])
    books = books_from_poll(_payload(), received_ms)
    books["BTCUSDT"] = replace(books["BTCUSDT"], received_timestamp_ms=received_ms - 4_999)
    doc = with_clock.step_books(books, received_ms)
    with_clock.close()

    decision, = doc["last_snapshot"]["decisions"]
    assert decision["rule"] == "STALE_AT_DECISION"
    assert decision["symbol"] == "BTCUSDT"
    assert decision["book_age_ms"] == 5_001
    assert doc["trades_total"] == 0


@pytest.mark.parametrize("reference_age_ms", [5_000, 5_001])
def test_reference_outside_route_is_checked_at_decision(tmp_path, monkeypatch, reference_age_ms):
    received_ms = 1_010_000
    decision_ms = received_ms + 2
    svc = LunaService(_cfg(tmp_path), clock_ms=lambda: decision_ms)
    try:
        _warm(svc)
        route = replace(
            _route(),
            assets=("IRT", "ETH", "BTC", "IRT"),
            markets=frozenset({"ETHIRT", "ETHBTC", "BTCIRT"}),
        )
        _force_routes(monkeypatch, [route])
        books = books_from_poll(_payload_eth(), received_ms)
        books["USDTIRT"] = replace(
            books["USDTIRT"], received_timestamp_ms=decision_ms - reference_age_ms,
        )
        doc = svc.step_books(books, received_ms)
    finally:
        svc.close()

    decision, = doc["last_snapshot"]["decisions"]
    if reference_age_ms == 5_000:
        assert decision["rule"] == "ALLOWED"
        assert doc["trades_total"] == 1
    else:
        assert decision["rule"] == "STALE_AT_DECISION"
        assert decision["symbol"] == "USDTIRT"
        assert decision["book_age_ms"] == 5_001
        assert doc["trades_total"] == 0


def test_default_has_no_time_cooldown(tmp_path):
    # DECISION-9 (owner, 2026-11-29): trades are gated by freshness, discovery and book change, not by a time lock.
    assert _cfg(tmp_path).market_cooldown_seconds == D("0")


def test_same_market_is_reusable_on_a_changed_book_without_cooldown(tmp_path, monkeypatch):
    svc = LunaService(_cfg(tmp_path))  # default: no time cooldown
    _warm(svc)
    _force_routes(monkeypatch, [_route(profit=D("5000"))])
    svc.step(_payload(), 2_000_000)
    moved = _payload()
    moved["USDTIRT"] = {"bids": [["100000", "9"]], "asks": [["100100", "10"]]}
    moved["BTCIRT"] = {"bids": [["6000000000", "0.09"]], "asks": [["6000100000", "0.1"]]}
    moved["BTCUSDT"] = {"bids": [["60000", "0.09"]], "asks": [["60001", "0.1"]]}
    svc.step(moved, 2_001_000)  # 1 s later, books changed, still fresh
    assert len(svc.ledger.trades) == 2
    assert "MARKET_COOLDOWN" not in {d["rule"] for d in svc.state.last_report["decisions"]}
    svc.close()


def test_unchanged_book_is_still_not_reapplied_without_cooldown(tmp_path, monkeypatch):
    svc = LunaService(_cfg(tmp_path))
    _warm(svc)
    _force_routes(monkeypatch, [_route(profit=D("5000"))])
    svc.step(_payload(), 2_000_000)
    svc.step(_payload(), 2_001_000)  # identical books: must not count twice
    assert len(svc.ledger.trades) == 1
    svc.close()


def test_default_min_edge_is_zero_so_behaviour_is_unchanged(tmp_path):
    assert _cfg(tmp_path).min_edge_ratio == D("0")


def test_route_below_min_edge_is_rejected_and_above_is_allowed(tmp_path, monkeypatch):
    # stake 1,000,000; net 2,000 = 0.2 %: below a 0.3 % minimum
    svc = LunaService(_cfg(tmp_path, min_edge_ratio=D("0.003")), clock_ms=lambda: 2_000_000)
    _warm(svc)
    _force_routes(monkeypatch, [_route(profit=D("2000"))])
    svc.step(_payload(), 2_000_000)
    assert svc.state.last_report["decisions"][0]["rule"] == "BELOW_MIN_EDGE"
    assert svc.ledger.trades == []
    svc.close()
    svc2 = LunaService(_cfg(tmp_path / "ok", min_edge_ratio=D("0.003")), clock_ms=lambda: 2_000_000)
    _warm(svc2)
    _force_routes(monkeypatch, [_route(profit=D("5000"))])  # 0.5 %
    svc2.step(_payload(), 2_000_000)
    assert len(svc2.ledger.trades) == 1
    svc2.close()


def test_min_edge_ratio_out_of_range_is_refused(tmp_path):
    import pytest as _p
    from luna.mvp.config import ConfigError
    with _p.raises(ConfigError):
        _cfg(tmp_path, min_edge_ratio=D("1"))
