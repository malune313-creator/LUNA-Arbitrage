"""R-3: price-jump hold per market, and denomination exclusion (1K_/1M_) until verified (S7)."""
from decimal import Decimal as D

import pytest

from luna.data_quality import MarketFeedGate, PriceJumpMonitor
from luna.market_policy import is_multiplier_denominated
from luna.orderbook import BookStatus, Level, OrderBook
from test_discovery import books, constraints, markets


def _book(symbol, mid, received=1, status=BookStatus.VALID):
    m = D(mid)
    return OrderBook(symbol, (Level(m * D("0.9995"), D("10")),), (Level(m * D("1.0005"), D("10")),),
                     received, received, status)


def test_jump_holds_market_for_hold_observations_then_releases():
    mon = PriceJumpMonitor(D("0.05"), hold=2)
    mon.observe({"X": _book("X", "100")})
    mon.observe({"X": _book("X", "110")})          # +10%: hold
    assert "X" in mon.held()
    mon.observe({"X": _book("X", "110")})          # hold 2 -> 1
    assert "X" in mon.held()
    mon.observe({"X": _book("X", "110")})          # hold 1 -> 0: released, new level is the reference
    assert "X" not in mon.held()


def test_small_move_never_holds():
    mon = PriceJumpMonitor(D("0.05"), hold=3)
    for mid in ("100", "102", "99", "101"):
        mon.observe({"X": _book("X", mid)})
    assert not mon.held()


def test_invalid_book_is_not_a_reference():
    mon = PriceJumpMonitor(D("0.05"), hold=3)
    mon.observe({"X": _book("X", "100")})
    mon.observe({"X": _book("X", "200", status=BookStatus.DESYNCHRONIZED)})
    assert not mon.held()


def test_monitor_rejects_bad_parameters():
    with pytest.raises(ValueError):
        PriceJumpMonitor(D("1.5"), hold=1)
    with pytest.raises(ValueError):
        PriceJumpMonitor(D("0.05"), hold=0)


def test_gate_excludes_a_held_market_with_price_jump_reason():
    gate = MarketFeedGate(quarantine_threshold=D("0.5"))
    b = books()
    for t in (8, 9, 10):
        gate.observe(b, t)
    jumped = dict(b)
    jumped["BTCUSDT"] = _book("BTCUSDT", "1.155", received=11)  # ~+10% vs 1.05
    gate.observe(jumped, 11)
    _, _, report = gate.admit(markets(), jumped, 11)
    assert report.rejected.get("BTCUSDT") == "PRICE_JUMP_HOLD"


def test_multiplier_symbols_are_identified():
    assert is_multiplier_denominated("1K_SHIBUSDT") and is_multiplier_denominated("1M_PEPEIRT")
    assert not is_multiplier_denominated("BTCIRT") and not is_multiplier_denominated("K_BONK")


def test_discovery_excludes_multiplier_markets_and_reports_them():
    from luna.discovery import DiscoveryConfig, discover
    from luna.cycle_pricing import MarketSpec
    m = dict(markets())
    m["1K_SHIBUSDT"] = MarketSpec("1K_SHIBUSDT", "1K_SHIB", "USDT", D("0"))
    b = dict(books())
    b["1K_SHIBUSDT"] = _book("1K_SHIBUSDT", "1")
    cons = dict(constraints())
    cons["1K_SHIBUSDT"] = constraints()["BTCIRT"]
    result = discover(m, b, cons, DiscoveryConfig(size_bounds={"IRT": (D("1"), D("10000"))}))
    assert "1K_SHIBUSDT" in result.policy_rejected_markets
    assert not [r for r in result.priced if "1K_SHIBUSDT" in r.markets]
