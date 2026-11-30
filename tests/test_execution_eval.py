from dataclasses import replace
from decimal import Decimal as D

import pytest

from luna.cycle_pricing import MarketSpec
from luna.cycles import ArbitrageCycle, ConversionEdge
from luna.execution_eval import (
    book_at,
    direct_unwind_market,
    evaluate_execution,
    persistence,
    priced_with_latency,
    unwind_after_failure,
)
from luna.market_constraints import MarketConstraints
from luna.orderbook import Level, OrderBook
from luna.stepped_pricing import price_cycle_stepped

FEE = D("0.0005")
RULE = MarketConstraints(D("0.0001"), D("0.001"), D("0.001"), D("0.01"))
CYCLE = ArbitrageCycle((
    ConversionEdge("IRT", "BTC", "BTCIRT"),
    ConversionEdge("BTC", "USDT", "BTCUSDT"),
    ConversionEdge("USDT", "IRT", "USDTIRT"),
))
MARKETS = {
    "BTCIRT": MarketSpec("BTCIRT", "BTC", "IRT", FEE),
    "BTCUSDT": MarketSpec("BTCUSDT", "BTC", "USDT", FEE),
    "USDTIRT": MarketSpec("USDTIRT", "USDT", "IRT", FEE),
}
CONSTRAINTS = {m: RULE for m in MARKETS}


def book(symbol, bid, ask, qty=D("50"), ts=10_000, asks=None):
    ask_levels = asks if asks is not None else (Level(D(ask), qty),)
    return OrderBook(symbol, (Level(D(bid), qty),), ask_levels, ts, ts)


def static_history(btcusdt_bid="1.0007", btcusdt_ask="1.0011", ts=10_000):
    return {
        "BTCIRT": [book("BTCIRT", "99.7777", "100.1234", ts=ts)],
        "BTCUSDT": [book("BTCUSDT", btcusdt_bid, btcusdt_ask, ts=ts)],
        "USDTIRT": [book("USDTIRT", "100.5", "100.6", ts=ts)],
    }


def adverse_history():
    """BTCUSDT is good at 10_000 and collapses at 10_100 (what leg 2 sees with 100 ms latency)."""
    hist = static_history()
    hist["BTCUSDT"] = [
        book("BTCUSDT", "1.0007", "1.0011", ts=10_000),
        book("BTCUSDT", "0.99", "0.9950", ts=10_100),
    ]
    return hist


def test_book_at_never_uses_future_snapshots():
    hist = adverse_history()
    assert book_at(hist, "BTCUSDT", 10_050, 1_000).exchange_timestamp_ms == 10_000
    with pytest.raises(ValueError, match="no snapshot"):
        book_at({"X": [book("X", "1", "2", ts=20_000)]}, "X", 10_000, 1_000)


def test_book_at_ignores_exchange_time_until_snapshot_has_arrived():
    previous = book("X", "1", "2", ts=10_000)
    delayed = replace(book("X", "2", "3", ts=10_050), received_timestamp_ms=10_200)
    history = {"X": [previous, delayed]}
    assert book_at(history, "X", 10_100, 1_000) == previous
    assert book_at(history, "X", 10_200, 1_000) == delayed


def test_book_at_rejects_stale_snapshot():
    with pytest.raises(ValueError, match="stale"):
        book_at(static_history(), "BTCUSDT", 10_000 + 5_000, 1_000)


def test_depth_walk_lowers_profit_versus_top_of_book():
    top_only = static_history()
    deep = static_history()
    deep["BTCIRT"] = [OrderBook("BTCIRT", (Level(D("99.7777"), D("50")),),
                                (Level(D("100.1234"), D("5")), Level(D("101"), D("100"))), 10_000, 10_000)]
    top = price_cycle_stepped(CYCLE, D("1000"), MARKETS, {m: top_only[m][0] for m in MARKETS}, CONSTRAINTS)
    walked = price_cycle_stepped(CYCLE, D("1000"), MARKETS, {m: deep[m][0] for m in MARKETS}, CONSTRAINTS)
    assert walked.quote.net_profit < top.quote.net_profit


def test_zero_latency_matches_screening_profit():
    hist = static_history()
    screen = price_cycle_stepped(CYCLE, D("1000"), MARKETS, {m: hist[m][0] for m in MARKETS}, CONSTRAINTS)
    timed = priced_with_latency(CYCLE, D("1000"), MARKETS, CONSTRAINTS, hist,
                                t0_ms=10_000, latency_ms=0, max_age_ms=1_000)
    assert timed.quote.net_profit == screen.quote.net_profit


def test_adverse_move_on_second_leg_erases_profit_at_latency():
    hist = adverse_history()
    fast = priced_with_latency(CYCLE, D("1000"), MARKETS, CONSTRAINTS, hist,
                               t0_ms=10_000, latency_ms=0, max_age_ms=1_000)
    slow = priced_with_latency(CYCLE, D("1000"), MARKETS, CONSTRAINTS, hist,
                               t0_ms=10_000, latency_ms=100, max_age_ms=1_000)
    assert fast.quote.net_profit > 0
    assert slow.quote.net_profit < 0


def test_unwind_after_first_leg_is_small_loss_and_direct_market_found():
    hist = static_history()
    stepped = priced_with_latency(CYCLE, D("1000"), MARKETS, CONSTRAINTS, hist,
                                  t0_ms=10_000, latency_ms=0, max_age_ms=1_000)
    results = unwind_after_failure(CYCLE, stepped, D("1000"), MARKETS, CONSTRAINTS, hist,
                                   t0_ms=10_000, latency_ms=0, max_age_ms=1_000)
    assert [r.held_asset for r in results] == ["BTC", "USDT"]
    assert all(r.loss is not None for r in results)
    assert results[0].loss > 0  # selling BTC back at the bid loses spread and fee


def test_direct_unwind_market_missing_returns_none():
    assert direct_unwind_market("ETH", "IRT", MARKETS) is None
    assert direct_unwind_market("BTC", "IRT", MARKETS) == "BTCIRT"


def test_evaluate_accepts_profitable_cycle_with_replayed_label():
    verdict = evaluate_execution(CYCLE, D("1000"), MARKETS, CONSTRAINTS, static_history(),
                                 source="RECORDED", t0_ms=10_000, required_latency_ms=0,
                                 latency_grid_ms=(0, 100, 500), max_age_ms=1_000,
                                 max_unwind_loss_ratio=D("0.05"))
    assert verdict.accepted and verdict.reason == "ACCEPTED"
    assert verdict.evidence == "REPLAYED"


def test_evaluate_rejects_when_latency_erases_profit():
    verdict = evaluate_execution(CYCLE, D("1000"), MARKETS, CONSTRAINTS, adverse_history(),
                                 source="RECORDED", t0_ms=10_000, required_latency_ms=100,
                                 latency_grid_ms=(0, 100), max_age_ms=1_000,
                                 max_unwind_loss_ratio=D("0.05"))
    assert not verdict.accepted and verdict.reason == "UNPROFITABLE_AT_LATENCY"


def test_evaluate_rejects_when_unwind_risk_exceeds_limit():
    verdict = evaluate_execution(CYCLE, D("1000"), MARKETS, CONSTRAINTS, static_history(),
                                 source="RECORDED", t0_ms=10_000, required_latency_ms=0,
                                 latency_grid_ms=(0,), max_age_ms=1_000,
                                 max_unwind_loss_ratio=D("0"))
    assert not verdict.accepted and verdict.reason == "UNWIND_RISK_EXCEEDED"


def test_evaluate_rejects_when_slippage_exceeds_cap():
    verdict = evaluate_execution(CYCLE, D("1000"), MARKETS, CONSTRAINTS, static_history(),
                                 source="RECORDED", t0_ms=10_000, required_latency_ms=0,
                                 latency_grid_ms=(0,), max_age_ms=1_000,
                                 max_unwind_loss_ratio=D("0.05"), max_slippage_bps=D("0"))
    assert not verdict.accepted and verdict.reason == "SLIPPAGE_EXCEEDED"


def test_synthetic_source_is_labelled_simulated():
    verdict = evaluate_execution(CYCLE, D("1000"), MARKETS, CONSTRAINTS, static_history(),
                                 source="SYNTHETIC", t0_ms=10_000, required_latency_ms=0,
                                 latency_grid_ms=(0,), max_age_ms=1_000,
                                 max_unwind_loss_ratio=D("0.05"))
    assert verdict.evidence == "SIMULATED"


def test_invalid_source_is_rejected():
    with pytest.raises(ValueError, match="source"):
        evaluate_execution(CYCLE, D("1000"), MARKETS, CONSTRAINTS, static_history(),
                           source="LIVE", t0_ms=10_000, required_latency_ms=0,
                           latency_grid_ms=(0,), max_age_ms=1_000,
                           max_unwind_loss_ratio=D("0.05"))


def test_persistence_measures_profitable_runs():
    hist = static_history()
    # BTCUSDT alternates: good at 10_000 and 10_200, bad at 10_100 and 10_300.
    hist["BTCUSDT"] = [
        book("BTCUSDT", "1.0007", "1.0011", ts=10_000),
        book("BTCUSDT", "0.99", "0.9950", ts=10_100),
        book("BTCUSDT", "1.0007", "1.0011", ts=10_200),
        book("BTCUSDT", "0.99", "0.9950", ts=10_300),
    ]
    report = persistence(CYCLE, D("1000"), MARKETS, CONSTRAINTS, hist,
                         times_ms=(10_000, 10_100, 10_200, 10_300, 10_400),
                         latency_ms=0, max_age_ms=10_000)
    assert report.samples == 5
    assert report.profitable_samples == 2
    assert report.profitable_run_ms == (100, 100)
    assert report.median_profitable_run_ms == 100
    assert report.censored_runs == 0


def test_persistence_censors_run_reaching_last_sample():
    report = persistence(CYCLE, D("1000"), MARKETS, CONSTRAINTS, static_history(),
                         times_ms=(10_000, 10_100), latency_ms=0, max_age_ms=10_000)
    assert report.censored_runs == 1
    assert report.median_profitable_run_ms is None
