"""Data-quality gates applied to order books BEFORE discovery (opt-in).

Why: on recorded Nobitex data, lastUpdate changes on every poll even when the book
content does not (47.7% of polls), and one asset (RDNT) sat ~46% off its cross rate
in every snapshot. Both produced false top routes. These gates keep such books out
of discovery and report why.

Rules:
- Liveness: a symbol must have been received within max_silence_ms (dead feed = stale).
- Content age: a symbol whose content has not changed for max_unchanged_ms is stale.
  This is a long guard only. A quiet hub is not stale: USDTIRT changed 3 times in
  334 s on recorded data (median unchanged ~115 s), so a short content-age limit
  would empty every result.
- A symbol without enough observation history cannot pass the content-age guard (fail closed).
  The guard is optional (None disables it). Live use should enable it after warm-up; a recording
  shorter than the guard cannot evaluate it.
- Cross-rate quarantine: an asset is quarantined when its implied USDT/IRT rate
  deviates from the direct USDTIRT mid by more than threshold in k consecutive
  observations. Quarantine is a data-anomaly report, not an opportunity.
- Thresholds are operator inputs (UNVERIFIED until reviewed on more data).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from typing import Mapping

from luna.cycle_pricing import MarketSpec
from luna.market_policy import is_multiplier_denominated
from luna.orderbook import BookStatus, OrderBook

HUB_QUOTES = ("IRT", "USDT")
REF_HUB = "USDTIRT"


def _content(book: OrderBook) -> tuple:
    return (tuple((l.price, l.quantity) for l in book.bids),
            tuple((l.price, l.quantity) for l in book.asks))


def _mid(book: OrderBook | None) -> Decimal | None:
    if book is None:
        return None
    return (book.bids[0].price + book.asks[0].price) / Decimal(2)


@dataclass
class ContentChangeTracker:
    """Records when each symbol's book content last changed, as observed by this process."""
    first_seen_ms: dict[str, int] = field(default_factory=dict)
    last_seen_ms: dict[str, int] = field(default_factory=dict)
    last_change_ms: dict[str, int] = field(default_factory=dict)
    _last: dict[str, tuple] = field(default_factory=dict)

    def observe(self, book: OrderBook, now_ms: int) -> None:
        sym = book.symbol
        content = _content(book)
        self.first_seen_ms.setdefault(sym, now_ms)
        self.last_seen_ms[sym] = now_ms
        if self._last.get(sym) != content:
            self.last_change_ms[sym] = now_ms
            self._last[sym] = content

    def unchanged_for_ms(self, symbol: str, now_ms: int) -> int | None:
        if symbol not in self.first_seen_ms:
            return None
        return now_ms - self.last_change_ms.get(symbol, self.first_seen_ms[symbol])

    def is_live(self, symbol: str, now_ms: int, max_silence_ms: int) -> bool:
        seen = self.last_seen_ms.get(symbol)
        # A clock that steps backwards (now before the last sighting) is not evidence of liveness (R-4).
        return seen is not None and 0 <= now_ms - seen <= max_silence_ms

    def is_fresh(self, symbol: str, now_ms: int, max_unchanged_ms: int) -> bool:
        age = self.unchanged_for_ms(symbol, now_ms)
        if age is None or age < 0:
            return False
        # Fail closed: a symbol must have been observed for at least max_unchanged_ms
        # before a long unchanged period can be judged.
        observed_for = now_ms - self.first_seen_ms[symbol]
        if observed_for < max_unchanged_ms:
            return False
        return age <= max_unchanged_ms


class PriceJumpMonitor:
    """Hold a market after a sudden mid move between consecutive valid observations (R-3).

    A move larger than max_jump sets a hold of `hold` observations; the market is excluded while held.
    The new level becomes the reference after the jump, so a persistent move is admitted after the hold.
    Fail closed: no reference yet -> no hold, but the warm-up of the feed gate still applies.
    """

    def __init__(self, max_jump: Decimal, hold: int) -> None:
        if not (Decimal("0") < max_jump < Decimal("1")):
            raise ValueError("max_jump must be in (0, 1)")
        if hold < 1:
            raise ValueError("hold must be at least 1")
        self.max_jump = max_jump
        self.hold = hold
        self.last: dict[str, Decimal] = {}
        self.remaining: dict[str, int] = {}

    def observe(self, books: Mapping[str, OrderBook]) -> None:
        for symbol, book in books.items():
            mid = _mid(book)
            if mid is None or book.status is not BookStatus.VALID or mid <= 0:
                continue
            prev = self.last.get(symbol)
            if prev is not None and abs(mid / prev - Decimal("1")) > self.max_jump:
                self.remaining[symbol] = self.hold
            elif self.remaining.get(symbol, 0) > 0:
                self.remaining[symbol] -= 1
            self.last[symbol] = mid

    def held(self) -> frozenset[str]:
        return frozenset(s for s, n in self.remaining.items() if n > 0)


HISTORY_CAP = 64


@dataclass
class CrossRateMonitor:
    """Tracks per-asset cross-rate deviation over consecutive observations."""
    history: dict[str, list[Decimal]] = field(default_factory=dict)

    def observe(self, books: Mapping[str, OrderBook]) -> None:
        ref = _mid(books.get(REF_HUB))
        if ref is None or ref <= 0:
            return
        for sym, book in books.items():
            if not sym.endswith("USDT") or sym == REF_HUB:
                continue
            base = sym[:-4]
            irt_mid = _mid(books.get(base + "IRT"))
            usdt_mid = _mid(book)
            if irt_mid is None or usdt_mid is None or usdt_mid <= 0:
                continue
            implied = irt_mid / usdt_mid
            dev = abs(implied / ref - Decimal(1))
            hist = self.history.setdefault(base, [])
            hist.append(dev)
            del hist[:-HISTORY_CAP]  # bounded memory; quarantine needs only the last `consecutive`

    def quarantined(self, threshold: Decimal, consecutive: int = 3) -> frozenset[str]:
        out = set()
        for base, devs in self.history.items():
            if len(devs) >= consecutive and all(d > threshold for d in devs[-consecutive:]):
                out.add(base)
        return frozenset(out)


@dataclass(frozen=True, slots=True)
class GateReport:
    kept_markets: tuple[str, ...]
    rejected: Mapping[str, str]


def filter_for_discovery(
    markets: Mapping[str, MarketSpec],
    books: Mapping[str, OrderBook],
    tracker: ContentChangeTracker,
    monitor: CrossRateMonitor,
    *,
    now_ms: int,
    max_silence_ms: int,
    max_unchanged_ms: int | None,
    quarantine_threshold: Decimal,
    consecutive: int = 3,
) -> tuple[dict[str, MarketSpec], dict[str, OrderBook], GateReport]:
    """Return markets and books that pass both gates, with a per-symbol rejection reason.

    Call tracker.observe and monitor.observe for every snapshot before filtering.
    A quarantined asset removes every market that touches it. The reference hub
    USDTIRT is also gated: if it is stale or quarantined, nothing passes.
    """
    quarantined = monitor.quarantined(quarantine_threshold, consecutive)
    rejected: dict[str, str] = {}
    for sym in markets:
        spec = markets[sym]
        if sym not in books:
            rejected[sym] = "NO_BOOK"
            continue
        if not tracker.is_live(sym, now_ms, max_silence_ms):
            rejected[sym] = "NOT_LIVE"
            continue
        if max_unchanged_ms is not None and not tracker.is_fresh(sym, now_ms, max_unchanged_ms):
            rejected[sym] = "STALE_UNCHANGED"
            continue
        for asset in (spec.base_asset, spec.quote_asset):
            if asset in quarantined and asset not in HUB_QUOTES:
                rejected[sym] = f"QUARANTINED_CROSS_RATE:{asset}"
                break
    kept = {s: m for s, m in markets.items() if s not in rejected}
    if REF_HUB in rejected:
        kept = {}
    kept_books = {s: books[s] for s in kept if s in books}
    return kept, kept_books, GateReport(tuple(sorted(kept)), dict(rejected))


@dataclass
class MarketFeedGate:
    """Stateful feed gate for the paper path: call observe() once per snapshot, then admit().

    Fail closed: liveness, optional content freshness, cross-rate quarantine, and a
    warm-up of `consecutive` cross-rate observations for non-hub assets that have both direct IRT and USDT markets.
    """
    max_silence_ms: int = 30_000
    max_unchanged_ms: int | None = None
    quarantine_threshold: Decimal = Decimal("0.05")
    consecutive: int = 3
    tracker: ContentChangeTracker = field(default_factory=ContentChangeTracker)
    monitor: CrossRateMonitor = field(default_factory=CrossRateMonitor)
    max_jump: Decimal = Decimal("0.05")
    jump_hold: int = 3
    jumps: PriceJumpMonitor | None = None

    def __post_init__(self) -> None:
        if self.jumps is None:
            self.jumps = PriceJumpMonitor(self.max_jump, self.jump_hold)

    def observe(self, books: Mapping[str, OrderBook], now_ms: int) -> None:
        for book in books.values():
            self.tracker.observe(book, now_ms)
        self.monitor.observe(books)
        self.jumps.observe(books)  # type: ignore[union-attr]

    def admit(self, markets: Mapping[str, MarketSpec], books: Mapping[str, OrderBook], now_ms: int):
        # Cross-rate warm-up applies only when an asset has BOTH direct IRT- and
        # USDT-quoted markets. A single-anchor asset (for example BNBIRT without BNBUSDT)
        # cannot produce an independent cross-rate comparison; requiring one would make
        # legitimate intermediate paths impossible. Such markets still pass liveness,
        # book-integrity, freshness and pricing gates.
        irt_assets = {m.base_asset for m in markets.values() if m.quote_asset == "IRT"}
        usdt_assets = {m.base_asset for m in markets.values() if m.quote_asset == "USDT"}
        cross_rate_assets = irt_assets & usdt_assets
        warm: dict[str, str] = {}
        for sym, spec in markets.items():
            for asset in (spec.base_asset, spec.quote_asset):
                if asset in cross_rate_assets and len(self.monitor.history.get(asset, ())) < self.consecutive:
                    warm[sym] = f"CROSS_RATE_UNCONFIRMED:{asset}"
                    break
        # Price-jump hold (R-3) and denomination exclusion (1K_/1M_ until verified, S7).
        held = self.jumps.held()  # type: ignore[union-attr]
        denominated = {s for s in markets if is_multiplier_denominated(s)}
        pre = {}
        for sym in markets:
            if sym in warm:
                continue
            if sym in denominated:
                pre[sym] = "DENOMINATION_UNVERIFIED"
            elif sym in held:
                pre[sym] = "PRICE_JUMP_HOLD"
        warm = {**warm, **pre}
        open_markets = {s: m for s, m in markets.items() if s not in warm}
        kept, kept_books, report = filter_for_discovery(
            open_markets, books, self.tracker, self.monitor,
            now_ms=now_ms, max_silence_ms=self.max_silence_ms,
            max_unchanged_ms=self.max_unchanged_ms,
            quarantine_threshold=self.quarantine_threshold, consecutive=self.consecutive,
        )
        rejected = {**warm, **report.rejected}
        return kept, kept_books, GateReport(tuple(sorted(kept)), rejected)
