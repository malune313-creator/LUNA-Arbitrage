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
AMOUNTS = {"IRR": D("1000"), "USDT": D("10")}

def test_selected_cycles_run_through_paper_session():
    b = {s: type(v)(v.symbol, v.bids, v.asks, NOW, NOW, v.status) for s, v in books().items()}
    result = discover(markets(), b, constraints(), now_ms=NOW, max_book_age_ms=500)
    assert result.selected_cycles, "discovery must select at least one cycle"
    permitted = {s: m for s, m in markets().items() if s != "BTCBNB"}
    report = run_paper_session(
        list(result.selected_cycles), permitted, b, constraints(),
        initial_amounts=AMOUNTS, freshness_policy=FRESH, liquidity_policy=LIQ, now_ms=NOW,
    )
    assert any(d.accepted for d in report.decisions)

def test_stale_books_are_not_selected_for_paper_session():
    result = discover(markets(), books(), constraints(), now_ms=NOW, max_book_age_ms=500)
    assert result.selected_cycles == ()
