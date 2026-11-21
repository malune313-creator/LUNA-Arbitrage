"""Opt-in execution check in the paper runner: rejects with the given reason; off by default."""
from decimal import Decimal as D

from luna.discovery import discover
from luna.liquidity import LiquidityPolicy
from luna.market_data_validation import BookFreshnessPolicy
from luna.paper_runner import run_paper_session
from test_discovery import books, constraints, markets

NOW = 10_000
FRESH = BookFreshnessPolicy(500, 1000, 100)
LIQ = LiquidityPolicy(D("1100"), D("0.001"))
AMOUNTS = {"IRT": D("1000"), "USDT": D("10")}


def _session(execution_check=None):
    b = {s: type(v)(v.symbol, v.bids, v.asks, NOW, NOW, v.status) for s, v in books().items()}
    result = discover(markets(), b, constraints(), now_ms=NOW, max_book_age_ms=500)
    permitted = {s: m for s, m in markets().items() if s != "BTCBNB"}
    return run_paper_session(list(result.selected_cycles), permitted, b, constraints(),
                             initial_amounts=AMOUNTS, freshness_policy=FRESH, liquidity_policy=LIQ,
                             now_ms=NOW, execution_check=execution_check, ungated=True)


def test_hook_absent_leaves_acceptance_unchanged():
    assert any(d.accepted for d in _session().decisions)


def test_hook_rejects_with_its_reason():
    report = _session(execution_check=lambda cycle, amount: "UNWIND_RISK_EXCEEDED")
    assert not any(d.accepted for d in report.decisions)
    assert report.reject_reasons.get("UNWIND_RISK_EXCEEDED", 0) >= 1


def test_hook_returning_none_accepts():
    assert any(d.accepted for d in _session(execution_check=lambda c, a: None).decisions)
