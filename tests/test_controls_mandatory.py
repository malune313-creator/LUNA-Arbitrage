"""R-1: risk controls are mandatory in the paper runner; the cycle-loss rule is reachable."""
from decimal import Decimal as D

import pytest

from luna.controls import RunControls
from luna.discovery import discover
from luna.liquidity import LiquidityPolicy
from luna.market_data_validation import BookFreshnessPolicy
from luna.orderbook import OrderBook
from luna.paper_runner import run_paper_session
from luna.risk_controls import AuditLog, ControlConfig, HaltStore, cycle_loss_breached
from test_discovery import books, constraints, markets

NOW = 10_000
FRESH = BookFreshnessPolicy(500, 1000, 100)
LIQ = LiquidityPolicy(D("1100"), D("0.001"))
AMOUNTS = {"IRT": D("1000"), "USDT": D("10")}


def _controls(tmp_path, ratio="0.01"):
    cfg = ControlConfig(D(ratio), D("100"), 2, str(tmp_path / "STOP"))
    return RunControls(cfg, HaltStore(tmp_path / "h.db"), AuditLog(tmp_path / "a.jsonl"),
                       realized_today=D("0"), consecutive_failures=0)


def _at_now(b):
    return {s: OrderBook(v.symbol, v.bids, v.asks, NOW, NOW, v.status) for s, v in b.items()}


def _losing_books():
    from luna.orderbook import Level
    b = _at_now(books())
    # Sell BTC for USDT at 0.90 instead of 1.05 (tight 0.5% spread, same sizes): the IRT>BTC>USDT>IRT cycle loses ~9%.
    old = b["BTCUSDT"]
    b["BTCUSDT"] = OrderBook("BTCUSDT", (Level(D("0.90"), old.bids[0].quantity),),
                             (Level(D("0.9045"), old.asks[0].quantity),), NOW, NOW, old.status)
    return b


def _triangle_cycles():
    from luna.cycles import find_cycles
    from luna.graph_builder import build_conversion_edges
    from luna.market_policy import apply_market_policy
    edges = build_conversion_edges(apply_market_policy(markets().values()).permitted)
    # Only the losing direction: IRT -> BTC -> USDT -> IRT (the reverse direction is profitable on this book).
    return [c for c in find_cycles(edges, min_legs=3, max_legs=3, starts=frozenset({"IRT"}))
            if [(e.source_asset, e.target_asset) for e in c.edges] == [("IRT", "BTC"), ("BTC", "USDT"), ("USDT", "IRT")]]


def test_paper_session_without_controls_is_refused():
    b = _at_now(books())
    permitted = markets()
    cycles = list(discover(permitted, b, constraints(), now_ms=NOW, max_book_age_ms=500).selected_cycles)
    with pytest.raises(ValueError, match="RunControls"):
        run_paper_session(cycles, permitted, b, constraints(), initial_amounts=AMOUNTS,
                          freshness_policy=FRESH, liquidity_policy=LIQ, now_ms=NOW, ungated=False,
                          feed_gate=object())


def test_losing_cycle_beyond_ratio_is_denied_with_cycle_loss_limit(tmp_path):
    b = _losing_books()
    cycles = _triangle_cycles()
    assert cycles
    report = run_paper_session(cycles, markets(), b, constraints(), initial_amounts=AMOUNTS,
                               freshness_policy=FRESH, liquidity_policy=LIQ, now_ms=NOW,
                               controls=_controls(tmp_path), ungated=True)
    reasons = {d.reason for d in report.decisions}
    assert "CYCLE_LOSS_LIMIT" in reasons and "UNPROFITABLE" not in reasons


def test_small_loss_within_ratio_stays_unprofitable(tmp_path):
    b = _losing_books()
    report = run_paper_session(_triangle_cycles(), markets(), b, constraints(), initial_amounts=AMOUNTS,
                               freshness_policy=FRESH, liquidity_policy=LIQ, now_ms=NOW,
                               controls=_controls(tmp_path, ratio="0.5"), ungated=True)
    assert {d.reason for d in report.decisions} == {"UNPROFITABLE"}


def test_cycle_loss_predicate_boundaries():
    cfg = ControlConfig(D("0.01"), D("100"), 2, "/nonexistent")
    assert cycle_loss_breached(D("-11"), D("1000"), cfg)
    assert not cycle_loss_breached(D("-10"), D("1000"), cfg)
    assert not cycle_loss_breached(D("5"), D("1000"), cfg)
