"""Infer observed price tick and quantity step per symbol from recorded order books.

These are OBSERVED granularities (lower bounds on the true grid), not official exchange
constraints. Official step/min/tick must still come from the exchange or the account.
Usage: python analysis/observed_granularity.py <recording.jsonl> <out.csv>
"""
import csv, json, sys
from collections import defaultdict
from decimal import Decimal as D
from math import gcd


def decimals(s: str) -> int:
    return len(s.split(".", 1)[1]) if "." in s else 0


def unit(values):
    """Largest exact unit that divides every value (values are Decimal, > 0)."""
    scale = max(decimals(str(v)) for v in values) if values else 0
    ints = [int(v * (10 ** scale)) for v in values]
    g = 0
    for x in ints:
        g = gcd(g, x)
    return D(g) / (D(10) ** scale) if g else D(0)


def main(src: str, out: str) -> None:
    prices, qtys = defaultdict(set), defaultdict(set)
    snaps = defaultdict(int)
    with open(src, encoding="utf-8") as fh:
        for line in fh:
            rec = json.loads(line)
            for sym, book in rec["payload"].items():
                if sym == "status" or not isinstance(book, dict):
                    continue
                snaps[sym] += 1
                for side in ("bids", "asks"):
                    for p, q in book.get(side, []):
                        prices[sym].add(p)
                        qtys[sym].add(q)
    rows = []
    for sym in sorted(prices):
        ps = sorted({D(p) for p in prices[sym]})
        qs = sorted({D(q) for q in qtys[sym] if D(q) > 0})
        diffs = [b - a for a, b in zip(ps, ps[1:]) if b > a]
        tick = unit(diffs) if diffs else D(0)
        qstep = unit(qs) if qs else D(0)
        rows.append({
            "symbol": sym, "snapshots": snaps[sym],
            "distinct_prices": len(ps), "price_decimals_seen": max((decimals(p) for p in prices[sym]), default=0),
            "observed_price_tick": str(tick), "distinct_quantities": len(qs),
            "observed_qty_step": str(qstep), "min_observed_qty": str(qs[0]) if qs else "",
        })
    with open(out, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader(); w.writerows(rows)
    print(f"symbols={len(rows)} wrote {out}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
