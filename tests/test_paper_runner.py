from decimal import Decimal as D
from luna.cycles import find_cycles
from luna.liquidity import LiquidityPolicy
from luna.market_data_validation import BookFreshnessPolicy
from luna.paper_runner import run_paper_session
from test_stepped_pricing import fixture

FRESH = BookFreshnessPolicy(500, 1000, 100)
LIQ = LiquidityPolicy(D("1100"), D("0.001"))

def run(usdt_bid=D("100.5"), now_ms=10000, amounts=None):
    cycle, markets, books, rules = fixture(usdt_bid=usdt_bid)
    cycles = find_cycles(cycle.edges)
    return run_paper_session(cycles, markets, books, rules, initial_amounts=amounts or {"IRT": D("1000"), "USDT": D("10")}, freshness_policy=FRESH, liquidity_policy=LIQ, now_ms=now_ms, ungated=True)

def test_session_accepts_profitable_irr_and_usdt_origin_separately():
    report = run()
    origins = {s.origin: s for s in report.by_origin}
    assert origins["IRT"].accepted == 1
    assert origins["USDT"].accepted == 1
    assert origins["IRT"].net_profit > 0 and origins["USDT"].net_profit > 0

def test_session_rejects_unprofitable_cycles_with_reason():
    report = run(usdt_bid=D("95"))
    assert all(not d.accepted for d in report.decisions)
    assert report.reject_reasons.get("UNPROFITABLE", 0) >= 1

def test_stale_books_are_rejected_before_pricing():
    report = run(now_ms=10000 + 60000)
    assert report.reject_reasons.get("STALE_OR_SKEWED", 0) >= 1
    assert all(not d.accepted for d in report.decisions)

def test_missing_initial_amount_is_rejected():
    report = run(amounts={"IRT": D("1000")})
    usdt = [d for d in report.decisions if d.origin == "USDT"]
    assert usdt and usdt[0].reason == "NO_INITIAL_AMOUNT"

def test_residuals_are_reported_not_counted_as_profit():
    report = run()
    accepted = [d for d in report.decisions if d.accepted]
    assert accepted
    total_profit = sum(d.quote.net_profit for d in accepted)
    assert total_profit == sum(s.net_profit for s in report.by_origin)
    assert set(report.residuals) <= {"IRT", "USDT", "BTC"}

def test_markdown_report_states_simulation_and_unverified_fee():
    text = run().to_markdown()
    assert "Simulated" in text and "UNVERIFIED" in text and "| IRT |" in text
