from decimal import Decimal as D
from luna.cycle_pricing import MarketSpec
from luna.cycles import ArbitrageCycle, ConversionEdge, find_cycles
from luna.liquidity import LiquidityPolicy
from luna.market_constraints import MarketConstraints
from luna.market_data_validation import BookFreshnessPolicy
from luna.orderbook import Level, OrderBook
from luna.paper_runner import run_paper_session
from test_stepped_pricing import fixture

FRESH = BookFreshnessPolicy(500, 1000, 100)
LIQ = LiquidityPolicy(D("1100"), D("0.001"))
AMOUNTS = {"IRR": D("1000"), "USDT": D("10")}

def session(cycle, markets, books, rules, now_ms=10000, amounts=AMOUNTS):
    return run_paper_session(find_cycles(cycle.edges), markets, books, rules, initial_amounts=amounts, freshness_policy=FRESH, liquidity_policy=LIQ, now_ms=now_ms)

def accepted_origins(report):
    return {d.origin for d in report.decisions if d.accepted}

def test_baseline_scenario_accepts_candidates():
    cycle, markets, books, rules = fixture()
    assert accepted_origins(session(cycle, markets, books, rules)) == {"IRR", "USDT"}

def test_stale_book_is_rejected():
    cycle, markets, books, rules = fixture()
    assert accepted_origins(session(cycle, markets, books, rules, now_ms=60000)) == set()

def test_timestamp_skew_across_legs_is_rejected():
    cycle, markets, books, rules = fixture()
    b = books["BTCUSDT"]
    books["BTCUSDT"] = OrderBook(b.symbol, b.bids, b.asks, 8000, 8000)
    report = session(cycle, markets, books, rules)
    assert report.reject_reasons.get("STALE_OR_SKEWED", 0) >= 1
    assert accepted_origins(report) == set()

def test_missing_market_is_rejected():
    cycle, markets, books, rules = fixture()
    del books["USDTIRT"]
    report = session(cycle, markets, books, rules)
    assert report.reject_reasons.get("MISSING_BOOK_OR_CONSTRAINTS", 0) >= 1

def test_insufficient_depth_is_rejected():
    cycle, markets, books, rules = fixture()
    books["BTCIRT"] = OrderBook("BTCIRT", (Level(D("99.7777"), D("0.1")),), (Level(D("100.1234"), D("0.1")),), 9900, 9900)
    report = session(cycle, markets, books, rules)
    assert report.reject_reasons.get("INSUFFICIENT_DEPTH", 0) >= 1

def test_minimum_quantity_is_rejected():
    cycle, markets, books, rules = fixture()
    rules["BTCIRT"] = MarketConstraints(D("0.0001"), D("0.001"), D("500"), D("0.01"))
    report = session(cycle, markets, books, rules)
    assert report.reject_reasons.get("BELOW_MINIMUM", 0) >= 1

def test_wrong_direction_is_rejected():
    cycle, markets, books, rules = fixture()
    bad = ArbitrageCycle((ConversionEdge("BTC", "IRR", "BTCIRT"), ConversionEdge("IRR", "USDT", "BTCUSDT"), ConversionEdge("USDT", "BTC", "USDTIRT")))
    report = run_paper_session([bad], markets, books, rules, initial_amounts=AMOUNTS, freshness_policy=FRESH, liquidity_policy=LIQ, now_ms=10000)
    assert report.decisions and not report.decisions[0].accepted

def test_unprofitable_market_state_is_rejected():
    cycle, markets, books, rules = fixture(usdt_bid=D("95"))
    report = session(cycle, markets, books, rules)
    assert report.reject_reasons.get("UNPROFITABLE", 0) >= 1
    assert accepted_origins(report) == set()

def test_rerun_on_same_inputs_is_deterministic():
    cycle, markets, books, rules = fixture()
    a = session(cycle, markets, books, rules).to_markdown()
    b = session(cycle, markets, books, rules).to_markdown()
    assert a == b
