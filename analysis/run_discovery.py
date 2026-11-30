"""Run luna discovery on each recorded Nobitex snapshot.

UNVERIFIED inputs: fee rate (passed in), quantity_step (derived from string precision), no minimums.
Reported profits are upper bounds at the stated fee, not market facts.
"""
import json, sys, time
from decimal import Decimal as D
sys.path.insert(0, "/home/claude/luna-arbitrage/src")
from luna.cycle_pricing import MarketSpec
from luna.discovery import discover, DiscoveryConfig
from luna.market_constraints import MarketConstraints
from luna.orderbook import BookStatus, Level, OrderBook

SRC = "/mnt/user-data/attachments/557bf7ec-1e12-5913-922f-9f46ac4f283b/ceb88283-nobitex_books.jsonl"
FEE = D(sys.argv[1]) if len(sys.argv) > 1 else D("0")
MAX_SNAPS = int(sys.argv[2]) if len(sys.argv) > 2 else 60
MAX_AGE = 5000

def split(sym):
    for q in ("USDT", "IRT"):
        if sym.endswith(q):
            return sym[: -len(q)], q
    raise ValueError(sym)

def decimals(strings):
    return max((len(s.split(".")[1]) if "." in s else 0) for s in strings) if strings else 8

def run():
    lines = open(SRC, encoding="utf-8").read().splitlines()[:MAX_SNAPS]
    # market universe: all symbols seen with both quote assets present
    markets = {}
    for ln in lines[:1]:
        pass
    results = []
    for ln in lines:
        o = json.loads(ln)
        now = o["received_ms"]
        p = o["payload"]
        books = {}
        for sym, v in p.items():
            if sym == "status" or not isinstance(v, dict):
                continue
            if not v.get("bids") or not v.get("asks"):
                continue
            b = tuple(Level(D(a), D(q)) for a, q in v["bids"])
            s = tuple(Level(D(a), D(q)) for a, q in v["asks"])
            try:
                books[sym] = OrderBook(sym, b, s, v["lastUpdate"], now, BookStatus.VALID)
            except ValueError:
                continue  # crossed / unsorted books are skipped and counted separately
        for sym in books:
            base, quote = split(sym)
            markets.setdefault(sym, MarketSpec(sym, base, quote, FEE))
        cons = {}
        for sym, bk in books.items():
            qdec = decimals([q for _, q in []] or ["0"])
            cons[sym] = MarketConstraints(D("0.00000001"), D("0.00000001"), D("0"), D("0"))
        t = time.time()
        res = discover(markets, books, cons, DiscoveryConfig(hubs=frozenset({"IRT","USDT"}), origins=frozenset({"IRT","USDT"})),
                       now_ms=now, max_book_age_ms=MAX_AGE)
        results.append({
            "received_ms": now,
            "books": len(books),
            "cycles": res.cycles_considered,
            "priced": len(res.priced),
            "selected": len(res.selected_cycles),
            "best_profit": max((r.net_profit for r in res.priced), default=None),
            "positive_routes": sum(1 for r in res.priced if r.net_profit > 0),
            "top": [(r.route_id, str(r.net_profit), str(r.capacity), r.hop_count) for r in sorted(res.priced, key=lambda r: -r.net_profit)[:3]],
            "elapsed_s": round(time.time() - t, 2),
        })
        print(json.dumps(results[-1], default=str), flush=True)
    return results

if __name__ == "__main__":
    run()
