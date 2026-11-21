"""Discovery feeds the paper runner: selected cycles are priced and decided on fresh data."""
from decimal import Decimal as D

from luna.discovery import discover
from luna.liquidity import LiquidityPolicy
from luna.paper_runner import run_paper_session
from luna.market_data_validation import BookFreshnessPolicy
from test_discovery import books, constraints, markets

NOW = 10_000
FRESH = BookFreshnessPolicy(500, 1000, 100)
LIQ = LiquidityPolicy(D("1100"), D("0.001"))
AMOUNTS = {"IRT": D("1000"), "USDT": D("10")}

def test_selected_cycles_run_through_paper_session():
    b = {s: type(v)(v.symbol, v.bids, v.asks, NOW, NOW, v.status) for s, v in books().items()}
    result = discover(markets(), b, constraints(), now_ms=NOW, max_book_age_ms=500)
    assert result.selected_cycles, "discovery must select at least one cycle"
    permitted = {s: m for s, m in markets().items() if s != "BTCBNB"}
    report = run_paper_session(
        list(result.selected_cycles), permitted, b, constraints(),
        initial_amounts=AMOUNTS, freshness_policy=FRESH, liquidity_policy=LIQ, now_ms=NOW,
     ungated=True,)
    assert any(d.accepted for d in report.decisions)

def test_stale_books_are_not_selected_for_paper_session():
    result = discover(markets(), books(), constraints(), now_ms=NOW, max_book_age_ms=500)
    assert result.selected_cycles == ()

def test_gate_denies_every_session_decision_and_records_audit(tmp_path):
    from luna.controls import RunControls, read_audit
    from luna.risk_controls import AuditLog, ControlConfig, HaltStore
    b = {s: type(v)(v.symbol, v.bids, v.asks, NOW, NOW, v.status) for s, v in books().items()}
    result = discover(markets(), b, constraints(), now_ms=NOW, max_book_age_ms=500)
    permitted = {s: m for s, m in markets().items() if s != "BTCBNB"}
    ctl = RunControls(ControlConfig(D("0.01"), D("100"), 2, str(tmp_path / "STOP")), HaltStore(tmp_path / "h.db"),
                      AuditLog(tmp_path / "a.jsonl"), realized_today=D("0"), consecutive_failures=0)
    (tmp_path / "STOP").write_text("x")
    report = run_paper_session(list(result.selected_cycles), permitted, b, constraints(),
                               initial_amounts=AMOUNTS, freshness_policy=FRESH, liquidity_policy=LIQ, now_ms=NOW, controls=ctl, ungated=True)
    assert not any(d.accepted for d in report.decisions)
    assert report.reject_reasons.get("KILL_SWITCH", 0) == len(result.selected_cycles)
    assert read_audit(tmp_path / "a.jsonl")[-1]["rule"] == "KILL_SWITCH"

def test_thin_leg_depth_rejects_in_paper_session():
    b = {s: type(v)(v.symbol, v.bids, v.asks, NOW, NOW, v.status) for s, v in books().items()}
    result = discover(markets(), b, constraints(), now_ms=NOW, max_book_age_ms=500)
    permitted = {s: m for s, m in markets().items() if s != "BTCBNB"}
    report = run_paper_session(list(result.selected_cycles), permitted, b, constraints(),
                               initial_amounts=AMOUNTS, freshness_policy=FRESH, liquidity_policy=LIQ,
                               now_ms=NOW, min_leg_depth_ratio=D("1000000"), ungated=True)
    assert not any(d.accepted for d in report.decisions)
    assert report.reject_reasons.get("THIN_LEG_DEPTH", 0) == len(result.selected_cycles)
