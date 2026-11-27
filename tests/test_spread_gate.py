"""E1: cross-rate mid taken across a wide spread is not a precise price (RDNT case).

Measured on the 2026-11-20 recording: RDNTUSDT median spread 21.5%, RDNTIRT 14.1%; the 5% deviation
guard already rejected its routes. The fix widens the tolerance by the half-spreads of the three mids
(a mid can be off by about half its spread). A hard spread gate (max_spread) stays opt-in: at 1% it
removed 82k of 108k cycles on the last snapshot, many of them valid depth-priced routes.
"""
from decimal import Decimal as D

import pytest

from luna.cycle_pricing import MarketSpec
from luna.cycles import ArbitrageCycle
from luna.discovery import DiscoveryConfig, discover
from luna.graph_builder import ConversionEdge
from luna.hunter import hunt_opportunities
from luna.route_sizing import cross_rate_check, relative_spread
from test_route_sizing import IRT_CYCLE, _triangle_books, book
from test_discovery import constraints, markets

RDNT_CYCLE = ArbitrageCycle((
    ConversionEdge("IRT", "RDNT", "RDNTIRT"),
    ConversionEdge("RDNT", "USDT", "RDNTUSDT"),
    ConversionEdge("USDT", "IRT", "USDTIRT"),
))
RDNT_MARKETS = {
    "RDNTIRT": MarketSpec("RDNTIRT", "RDNT", "IRT", D("0")),
    "RDNTUSDT": MarketSpec("RDNTUSDT", "RDNT", "USDT", D("0")),
    "USDTIRT": MarketSpec("USDTIRT", "USDT", "IRT", D("0")),
}


def _rdnt_books(irt_mid: str):
    """RDNTIRT spread 14%, RDNTUSDT spread 21%, USDTIRT spread 1%; USDT mid 1.0, USDTIRT mid 101.5."""
    m = D(irt_mid)
    return {
        "RDNTIRT": book("RDNTIRT", str((m * D("0.93")).quantize(D("0.01"))), str((m * D("1.07")).quantize(D("0.01"))), qty=D("3")),
        "RDNTUSDT": book("RDNTUSDT", "0.895", "1.105", qty=D("3")),
        "USDTIRT": book("USDTIRT", "101", "102", qty=D("3")),
    }


def _with(books, symbol, bid, ask):
    out = dict(books)
    out[symbol] = book(symbol, bid, ask, qty=D("3"))
    return out


def test_relative_spread_is_ask_minus_bid_over_mid():
    assert relative_spread(book("X", "99", "101", qty=D("1"))) == D("2") / D("100")


def test_rdnt_shaped_deviation_beyond_spread_band_is_rejected():
    # implied rate ~46% below USDTIRT; band = (14%+21%+1%)/2 = 18%; 5% + 18% < 46%
    reason = cross_rate_check(RDNT_CYCLE, RDNT_MARKETS, _rdnt_books("54.8"), D("0.05"))
    assert reason == "CROSS_RATE_INCONSISTENT:RDNT"


def test_deviation_inside_spread_band_is_not_rejected():
    # implied rate ~8% off; the band is capped at 5%, so tolerance is 10%: not inconsistent
    assert cross_rate_check(RDNT_CYCLE, RDNT_MARKETS, _rdnt_books(str(D("101.5") * D("1.08"))), D("0.05")) is None


def test_spread_band_is_capped_so_a_wide_market_cannot_hide_a_large_dislocation():
    # 14%/21% spreads would widen the tolerance to ~23%; the cap keeps it at 10%, so 20% is rejected
    assert cross_rate_check(RDNT_CYCLE, RDNT_MARKETS, _rdnt_books(str(D("101.5") * D("0.80"))), D("0.05")) == "CROSS_RATE_INCONSISTENT:RDNT"


def test_consistent_tight_books_pass():
    tight = {
        "BTCIRT": book("BTCIRT", "99.95", "100", qty=D("3")),
        "BTCUSDT": book("BTCUSDT", "0.9895", "0.9905", qty=D("3")),  # implied 99.975/0.99 ~ USDTIRT 100.975
        "USDTIRT": book("USDTIRT", "100.95", "101", qty=D("3")),
    }
    assert cross_rate_check(IRT_CYCLE, markets(), tight, D("0.05")) is None


def test_fixture_7pct_deviation_still_rejected_with_tight_band():
    # Shared fixture: BTC implied rate ~7% off with ~1% spreads (band ~1.5%): 5% + 1.5% < 7%
    reason = cross_rate_check(IRT_CYCLE, markets(), _triangle_books(D("3")), D("0.05"))
    assert reason == "CROSS_RATE_INCONSISTENT:BTC"


def test_hard_spread_gate_rejects_wide_usdt_book_when_enabled():
    books = _with(_triangle_books(D("3")), "BTCUSDT", "1.00", "1.30")
    reason = cross_rate_check(IRT_CYCLE, markets(), books, None, max_spread=D("0.01"))
    assert reason is not None and reason.startswith("CROSS_RATE_WIDE_SPREAD:")


def test_hard_spread_gate_passes_tight_books():
    tight = {
        "BTCIRT": book("BTCIRT", "99.95", "100", qty=D("3")),
        "BTCUSDT": book("BTCUSDT", "0.9895", "0.9905", qty=D("3")),
        "USDTIRT": book("USDTIRT", "100.95", "101", qty=D("3")),
    }
    assert cross_rate_check(IRT_CYCLE, markets(), tight, None, max_spread=D("0.01")) is None


def test_discovery_hard_gate_rejects_wide_route_when_configured():
    books = _with(_triangle_books(D("3")), "BTCUSDT", "1.00", "1.30")
    config = DiscoveryConfig(size_bounds={"IRT": (D("1"), D("10000"))}, max_spread=D("0.01"))
    result = discover(markets(), books, constraints(), config)
    assert not [r for r in result.priced if "BTCUSDT" in r.markets]
    assert any(r.code == "CROSS_RATE_WIDE_SPREAD" for r in result.rejections)


def test_hunter_default_rejects_wide_book_whose_mid_is_far_off_after_band_cap():
    # 26% spread: mid 1.15 vs implied ~1.0 (~14% off). Band capped at 5%, tolerance 10%: rejected.
    books = _with(_triangle_books(D("3")), "BTCUSDT", "1.00", "1.30")
    plan = hunt_opportunities(markets(), books, constraints(), min_legs=3,
                              capital={"IRT": D("10000")}, min_entry={"IRT": D("1")},
                              max_cross_deviation=D("0.05"))
    assert not any("BTCUSDT" in r.markets for r in plan.routes)
    assert any(r.code == "CROSS_RATE_INCONSISTENT" for r in plan.discovery.rejections)


def test_spread_threshold_must_be_a_fraction():
    with pytest.raises(ValueError, match="max_spread"):
        DiscoveryConfig(max_spread=D("1.5"))
