"""R-2: freshness on the hunter path and on the USDTIRT reference of the cross-rate guard."""
from decimal import Decimal as D

from luna.discovery import DiscoveryConfig, discover
from luna.hunter import hunt_opportunities
from luna.orderbook import BookStatus
from test_route_sizing import _triangle_books, book
from test_discovery import constraints, markets

NOW = 100_000
CAP = {"IRT": D("10000")}
MIN = {"IRT": D("1")}


def _books(ref_received=NOW - 1000, ref_status=BookStatus.VALID, other_received=NOW - 1000):
    b = {s: book(s, v.bids[0].price.__str__(), v.asks[0].price.__str__(), qty=D("3"),
                 received=other_received) for s, v in _triangle_books(D("3")).items()}
    ref = b["USDTIRT"]
    b["USDTIRT"] = type(ref)(ref.symbol, ref.bids, ref.asks, ref_received, ref_received, ref_status)
    return b


def _config(**kw):
    return DiscoveryConfig(size_bounds={"IRT": (D("1"), D("10000"))}, max_cross_deviation=D("0.05"), **kw)


FRESHNESS = {"STALE_ORDERBOOK", "MARKET_UNTRUSTED"}


def test_fresh_reference_raises_no_freshness_rejection():
    # Routes may still be rejected on cross-rate deviation (the fixture's BTC is ~7% off); not on freshness.
    result = discover(markets(), _books(), constraints(), _config(), now_ms=NOW, max_book_age_ms=30_000)
    assert not {r.code for r in result.rejections} & FRESHNESS


def test_stale_reference_rejects_every_route_even_without_usdtirt_in_the_cycle():
    result = discover(markets(), _books(ref_received=NOW - 60_000), constraints(), _config(),
                      now_ms=NOW, max_book_age_ms=30_000)
    assert not result.priced
    assert {r.code for r in result.rejections} == {"STALE_ORDERBOOK"}
    assert all(r.detail == "USDTIRT" for r in result.rejections)


def test_untrusted_reference_rejects_every_route():
    result = discover(markets(), _books(ref_status=BookStatus.DESYNCHRONIZED), constraints(), _config(),
                      now_ms=NOW, max_book_age_ms=30_000)
    assert not result.priced
    assert {r.code for r in result.rejections} == {"MARKET_UNTRUSTED"}


def test_hunter_enforces_book_age_when_now_is_given():
    plan = hunt_opportunities(markets(), _books(other_received=NOW - 60_000, ref_received=NOW - 1000),
                              constraints(), capital=CAP, min_entry=MIN, max_cross_deviation=None, min_legs=3,
                              now_ms=NOW, max_book_age_ms=30_000)
    assert not plan.routes
    assert "STALE_ORDERBOOK" in {r.code for r in plan.discovery.rejections}


def test_hunter_fresh_books_raise_no_freshness_rejection():
    plan = hunt_opportunities(markets(), _books(), constraints(), capital=CAP, min_entry=MIN, min_legs=3,
                              max_cross_deviation=None, now_ms=NOW, max_book_age_ms=30_000)
    assert not {r.code for r in plan.discovery.rejections} & FRESHNESS
