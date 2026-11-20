from decimal import Decimal as D

from luna.cycle_pricing import MarketSpec
from luna.data_quality import ContentChangeTracker, CrossRateMonitor, filter_for_discovery
from luna.orderbook import Level, OrderBook


def book(sym, bid, ask, ts=1000, qty="10"):
    return OrderBook(sym, (Level(D(bid), D(qty)),), (Level(D(ask), D(qty)),), ts, ts)


def test_unseen_symbol_is_not_fresh():
    t = ContentChangeTracker()
    assert not t.is_fresh("X", 10_000, 60_000)


def test_symbol_must_be_observed_long_enough_before_judged_fresh():
    t = ContentChangeTracker()
    t.observe(book("X", "1", "2"), 0)
    assert not t.is_fresh("X", 30_000, 60_000)  # observed only 30 s: cannot judge yet
    assert t.is_fresh("X", 60_000, 60_000)  # 60 s with no change: age == limit, still fresh
    assert not t.is_fresh("X", 60_001, 60_000)  # 60.001 s unchanged: stale


def test_content_change_resets_freshness():
    t = ContentChangeTracker()
    t.observe(book("X", "1", "2"), 0)
    t.observe(book("X", "1", "2", ts=50_000), 50_000)  # same content, lastUpdate moved: not a change
    assert t.last_change_ms["X"] == 0
    t.observe(book("X", "1.1", "2"), 70_000)  # real change
    assert t.last_change_ms["X"] == 70_000
    assert t.is_fresh("X", 70_000 + 60_000, 60_000)


def test_quarantine_requires_consecutive_deviations():
    m = CrossRateMonitor()
    thr = D("0.05")
    # USDTIRT mid 100; MAGIC implied rate deviates by ~50%, but only on two of three observations
    for dev_books in [True, True, False]:
        irt = "150" if dev_books else "100"
        books = {
            "USDTIRT": book("USDTIRT", "99", "101"),
            "MAGICIRT": book("MAGICIRT", irt, str(D(irt) + 1)),
            "MAGICUSDT": book("MAGICUSDT", "1", "1.01"),
        }
        m.observe(books)
    assert "MAGIC" not in m.quarantined(thr, consecutive=3)
    books = {
        "USDTIRT": book("USDTIRT", "99", "101"),
        "MAGICIRT": book("MAGICIRT", "150", "151"),
        "MAGICUSDT": book("MAGICUSDT", "1", "1.01"),
    }
    for _ in range(3):
        m.observe(books)
    assert "MAGIC" in m.quarantined(thr, consecutive=3)


def _markets():
    return {
        "USDTIRT": MarketSpec("USDTIRT", "USDT", "IRT", D("0")),
        "RDNTIRT": MarketSpec("RDNTIRT", "RDNT", "IRT", D("0")),
        "RDNTUSDT": MarketSpec("RDNTUSDT", "RDNT", "USDT", D("0")),
        "JUPIRT": MarketSpec("JUPIRT", "JUP", "IRT", D("0")),
        "JUPUSDT": MarketSpec("JUPUSDT", "JUP", "USDT", D("0")),
    }


def _step_books(step):
    """Every book changes content each step (so none is stale); RDNT stays ~25% off its cross rate."""
    eps = D(step) * D("0.01")
    return {
        "USDTIRT": book("USDTIRT", str(99 + eps), str(101 + eps)),
        "RDNTIRT": book("RDNTIRT", str(75 + eps), str(76 + eps)),
        "RDNTUSDT": book("RDNTUSDT", str(1 + eps / 100), str(D("1.01") + eps / 100)),
        "JUPIRT": book("JUPIRT", str(100 + eps), str(101 + eps)),
        "JUPUSDT": book("JUPUSDT", str(1 + eps / 100), str(D("1.01") + eps / 100)),
    }


def test_filter_quarantines_persistent_cross_rate_outlier_and_keeps_clean_markets():
    markets = _markets()
    tracker = ContentChangeTracker()
    monitor = CrossRateMonitor()
    for step in range(4):
        now = step * 60_000
        books = _step_books(step)
        for b in books.values():
            tracker.observe(b, now)
        monitor.observe(books)
    kept_m, kept_b, rep = filter_for_discovery(
        markets, books, tracker, monitor,
        now_ms=3 * 60_000, max_silence_ms=30_000, max_unchanged_ms=100_000,
        quarantine_threshold=D("0.05"))
    assert rep.rejected["RDNTIRT"] == "QUARANTINED_CROSS_RATE:RDNT"
    assert rep.rejected["RDNTUSDT"] == "QUARANTINED_CROSS_RATE:RDNT"
    assert "JUPIRT" in kept_m and "JUPUSDT" in kept_m and "USDTIRT" in kept_m
    assert set(kept_b) == set(kept_m)


def test_quiet_but_live_hub_is_not_rejected():
    markets = _markets()
    tracker = ContentChangeTracker()
    monitor = CrossRateMonitor()
    books = {s: book(s, "1", "2") for s in markets}
    for b in books.values():
        tracker.observe(b, 0)
    # Polls at 50 s and 100 s: content never changes (quiet). Age 100 s equals the guard: still fresh.
    for t in (50_000, 100_000):
        for b in books.values():
            tracker.observe(b, t)
    kept_m, _, rep = filter_for_discovery(
        markets, books, tracker, monitor,
        now_ms=100_000, max_silence_ms=30_000, max_unchanged_ms=100_000,
        quarantine_threshold=D("0.05"))
    assert "USDTIRT" in kept_m and rep.rejected == {}


def test_content_guard_disabled_when_none():
    markets = _markets()
    tracker = ContentChangeTracker()
    books = {s: book(s, "1", "2") for s in markets}
    for b in books.values():
        tracker.observe(b, 0)
    for t in (50_000, 100_000):
        for b in books.values():
            tracker.observe(b, t)
    kept_m, _, _ = filter_for_discovery(
        markets, books, tracker, CrossRateMonitor(),
        now_ms=100_000, max_silence_ms=30_000, max_unchanged_ms=None,
        quarantine_threshold=D("0.05"))
    assert "USDTIRT" in kept_m


def test_silent_feed_is_rejected_as_not_live():
    markets = _markets()
    tracker = ContentChangeTracker()
    monitor = CrossRateMonitor()
    books = {s: book(s, "1", "2") for s in markets}
    for b in books.values():
        tracker.observe(b, 0)
    kept_m, kept_b, rep = filter_for_discovery(
        markets, books, tracker, monitor,
        now_ms=60_000, max_silence_ms=30_000, max_unchanged_ms=600_000,
        quarantine_threshold=D("0.05"))
    assert kept_m == {} and kept_b == {}
    assert rep.rejected["USDTIRT"] == "NOT_LIVE"


def test_reference_hub_stale_empties_everything():
    markets = _markets()
    tracker = ContentChangeTracker()
    monitor = CrossRateMonitor()
    books = {s: book(s, "1", "2") for s in markets}
    for b in books.values():
        tracker.observe(b, 0)
    kept_m, kept_b, rep = filter_for_discovery(
        markets, books, tracker, monitor,
        now_ms=10_000, max_silence_ms=30_000, max_unchanged_ms=600_000,
        quarantine_threshold=D("0.05"))
    assert kept_m == {} and kept_b == {}
