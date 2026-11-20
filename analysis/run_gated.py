"""Discovery on selected recorded snapshots with and without the data-quality gates.

Trackers are fed every snapshot in order, so freshness and quarantine have history.
Usage: python3 run_gated.py <snapshots.jsonl> <fee> <idx,idx,...>
"""
import json, sys, time
from decimal import Decimal as D
from luna.cycle_pricing import MarketSpec
from luna.data_quality import ContentChangeTracker, CrossRateMonitor, filter_for_discovery
from luna.discovery import DiscoveryConfig, discover
from luna.market_constraints import MarketConstraints
from luna.orderbook import BookStatus, Level, OrderBook

SRC, FEE, IDXS = sys.argv[1], D(sys.argv[2]), {int(x) for x in sys.argv[3].split(",")}
CFG = DiscoveryConfig(hubs=frozenset({"IRT", "USDT"}), origins=frozenset({"IRT", "USDT"}))
tracker, monitor = ContentChangeTracker(), CrossRateMonitor()

def split(s):
    for q in ("USDT", "IRT"):
        if s.endswith(q):
            return s[:-len(q)], q

for i, ln in enumerate(open(SRC, encoding="utf-8")):
    o = json.loads(ln); now = o["received_ms"]; p = o["payload"]
    books = {}
    for sym, v in p.items():
        if sym == "status" or not isinstance(v, dict) or not v.get("bids") or not v.get("asks"):
            continue
        try:
            books[sym] = OrderBook(sym, tuple(Level(D(a), D(q)) for a, q in v["bids"]),
                                   tuple(Level(D(a), D(q)) for a, q in v["asks"]),
                                   v["lastUpdate"], now, BookStatus.VALID)
        except ValueError:
            continue
    for b in books.values():
        tracker.observe(b, now)
    monitor.observe(books)
    if i not in IDXS:
        continue
    markets = {s: MarketSpec(s, *split(s), FEE) for s in books}
    cons = {s: MarketConstraints(D("0.00000001"), D("0.00000001"), D("0"), D("0")) for s in books}
    t = time.time()
    fm, fb, rep = filter_for_discovery(markets, books, tracker, monitor, now_ms=now,
                                       max_silence_ms=30_000, max_unchanged_ms=None, quarantine_threshold=D("0.05"))
    res = discover(fm, fb, {s: cons[s] for s in fb}, CFG, now_ms=now, max_book_age_ms=5000) if fm else None
    from collections import Counter
    reasons = Counter(v.split(":")[0] for v in rep.rejected.values())
    out = {"idx": i, "kept_markets": len(fm), "rejected": dict(reasons),
           "cycles": res.cycles_considered if res else 0,
           "priced": len(res.priced) if res else 0,
           "positive": sum(1 for r in res.priced if r.net_profit > 0) if res else 0,
           "top": [(r.route_id, str(r.net_profit)) for r in sorted(res.priced, key=lambda r: -r.net_profit)[:3]] if res else [],
           "elapsed_s": round(time.time() - t, 1)}
    print(json.dumps(out, default=str), flush=True)
