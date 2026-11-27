"""S4: stateful feed gate in the paper path (fail-closed warm-up, quarantine, explicit opt-out)."""
from decimal import Decimal as D

import pytest

from luna.data_quality import MarketFeedGate
from luna.discovery import discover
from luna.liquidity import LiquidityPolicy
from luna.market_data_validation import BookFreshnessPolicy
from luna.orderbook import OrderBook
from luna.paper_runner import run_paper_session
from test_discovery import books, constraints, markets

NOW = 10_000
FRESH = BookFreshnessPolicy(500, 1000, 100)
LIQ = LiquidityPolicy(D("1100"), D("0.001"))
AMOUNTS = {"IRT": D("1000"), "USDT": D("10")}


def _at_now(b):
    return {s: OrderBook(v.symbol, v.bids, v.asks, NOW, NOW, v.status) for s, v in b.items()}


def _selected():
    b = _at_now(books())
    result = discover(markets(), b, constraints(), now_ms=NOW, max_book_age_ms=500)
    assert result.selected_cycles
    return list(result.selected_cycles), b


def _controls(tmp_path):
    from luna.controls import RunControls
    from luna.risk_controls import AuditLog, ControlConfig, HaltStore
    cfg = ControlConfig(D("0.01"), D("100"), 2, str(tmp_path / "STOP"))
    return RunControls(cfg, HaltStore(tmp_path / "h.db"), AuditLog(tmp_path / "a.jsonl"),
                       realized_today=D("0"), consecutive_failures=0)


def _run(b, cycles, tmp_path=None, **extra):
    permitted = markets()
    kwargs = dict(initial_amounts=AMOUNTS, freshness_policy=FRESH, liquidity_policy=LIQ, now_ms=NOW)
    if tmp_path is not None and "controls" not in extra and "ungated" not in extra:
        kwargs["controls"] = _controls(tmp_path)
    kwargs.update(extra)
    kwargs.update(extra)
    return run_paper_session(cycles, permitted, b, constraints(), **kwargs)


def test_paper_session_requires_a_gate_or_an_explicit_opt_out():
    cycles, b = _selected()
    with pytest.raises(ValueError, match="MarketFeedGate"):
        _run(b, cycles)


def test_single_snapshot_is_fail_closed_during_warm_up(tmp_path):
    cycles, b = _selected()
    gate = MarketFeedGate()
    gate.observe(b, NOW)
    report = _run(b, cycles, tmp_path=tmp_path, feed_gate=gate)
    assert not any(d.accepted for d in report.decisions)
    assert all(d.reason.startswith("GATE:CROSS_RATE_UNCONFIRMED") for d in report.decisions)


def test_single_anchor_intermediate_does_not_require_impossible_cross_rate_warmup():
    b = _at_now(books())
    market_specs = markets()
    gate = MarketFeedGate()
    gate.observe(b, NOW)
    kept, _, report = gate.admit(market_specs, b, NOW)
    assert "BNBIRT" in kept
    assert "BTCBNB" in kept
    assert report.rejected.get("BNBIRT") != "CROSS_RATE_UNCONFIRMED:BNB"


def test_stable_books_are_accepted_after_warm_up(tmp_path):
    # The shared fixture's BTC cross-rate is ~7% off USDTIRT, which the 5% default would quarantine
    # (a correct rejection, covered below). Raise the threshold here to isolate warm-up and liveness.
    cycles, b = _selected()
    gate = MarketFeedGate(quarantine_threshold=D("0.5"))
    for t in (NOW - 2000, NOW - 1000, NOW):
        gate.observe(b, t)
    report = _run(b, cycles, tmp_path=tmp_path, feed_gate=gate)
    assert any(d.accepted for d in report.decisions)


def test_quarantined_cross_rate_blocks_every_route_touching_the_asset(tmp_path):
    cycles, b = _selected()
    deviating = dict(b)
    deviating["BTCUSDT"] = OrderBook("BTCUSDT", (type(b["BTCUSDT"].bids[0])(D("1.19"), D("100")),),
                                     (type(b["BTCUSDT"].asks[0])(D("1.21"), D("100")),), NOW, NOW, b["BTCUSDT"].status)
    gate = MarketFeedGate(quarantine_threshold=D("0.05"), consecutive=3)
    for t in (NOW - 2000, NOW - 1000, NOW):
        gate.observe(deviating, t)
    report = _run(deviating, cycles, tmp_path=tmp_path, feed_gate=gate)
    assert not any(d.accepted for d in report.decisions)
    assert any(d.reason == "GATE:QUARANTINED_CROSS_RATE:BTC" for d in report.decisions)
