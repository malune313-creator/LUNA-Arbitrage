"""Build a JSON store of opportunity windows and minimum-entry evidence from a recording.

Usage: PYTHONPATH=src python analysis/build_windows.py <recording.jsonl> <hunt_record.jsonl> <out.json>
Paper only. Times are recorded timestamps (ms since epoch, UTC). No profit claim.
"""
import hashlib, json, subprocess, sys
from datetime import datetime, timezone
from decimal import Decimal as D
from pathlib import Path
from collections import defaultdict

from luna.data_quality import MarketFeedGate
from luna.market_policy import apply_market_policy
from luna.graph_builder import build_conversion_edges
from luna.cycles import find_cycles
from luna.route_sizing import size_route, top_of_book_product
from luna.replay import HUBS, _markets_and_constraints, load_snapshots
from luna.paper_config import HUNT_CAPITAL, MIN_ENTRY
from luna.paper_config import TOMAN_PER_RIAL

FEE = D("0.001")  # UNVERIFIED placeholder (S7)


def iso(ms):
    return datetime.fromtimestamp(ms / 1000, tz=timezone.utc).isoformat()


def windows(record_path):
    rows = [json.loads(l) for l in open(record_path, encoding="utf-8")]
    seen = defaultdict(list)
    for row in rows:
        for x in row["routes"]:
            seen[(x["origin"], x["route_id"])].append((row["ts"], x))
    out = []
    for (origin, route_id), items in sorted(seen.items()):
        ts = [t for t, _ in items]
        runs = []
        # consecutive by snapshot index (the next snapshot in the file)
        index = {r["ts"]: i for i, r in enumerate(rows)}
        idx = [index[t] for t in ts]
        cur = [idx[0]]
        for i in idx[1:]:
            if i == cur[-1] + 1:
                cur.append(i)
            else:
                runs.append(cur)
                cur = [i]
        runs.append(cur)
        longest = max(runs, key=len)
        run_ts = [rows[i]["ts"] for i in longest]
        out.append({
            "origin": origin,
            "route_id": route_id,
            "markets": items[0][1]["markets"],
            "first_ts_ms": ts[0], "first_utc": iso(ts[0]),
            "last_ts_ms": ts[-1], "last_utc": iso(ts[-1]),
            "span_s": (ts[-1] - ts[0]) / 1000,
            "snapshots_present": len(ts),
            "longest_consecutive_snapshots": len(longest),
            "longest_consecutive_s": (run_ts[-1] - run_ts[0]) / 1000 if len(run_ts) > 1 else 0.0,
            "best_return": max(D(x["return"]) for _, x in items).__str__(),
            "per_snapshot": [{"ts_ms": t, "best_amount": x["best_amount"], "net_profit": x["net_profit"], "return": x["return"], "capacity": x["capacity"]} for t, x in items],
        })
    return rows, out


def min_entry(recording):
    snaps = load_snapshots(Path(recording))
    mk, cs = _markets_and_constraints(snaps[-1].books, FEE)
    gate = MarketFeedGate(quarantine_threshold=D("0.05"), consecutive=3)
    for s in snaps:
        gate.observe(s.books, s.received_ms)
    last = snaps[-1]
    km, kb, _ = gate.admit(mk, last.books, last.received_ms)
    p = {x.symbol: x for x in apply_market_policy(km.values(), HUBS).permitted}
    cycles = find_cycles(build_conversion_edges(p.values(), hubs=HUBS), min_legs=3, max_legs=4, starts=HUBS)
    sized = {"IRT": [], "USDT": []}
    for c in cycles:
        prod = top_of_book_product(c, p, kb)
        if prod is None or prod <= 1:
            continue
        lo, hi = (D("10000"), D("100000000")) if c.origin == "IRT" else (D("0.005"), D("100"))
        s = size_route(c, lo, hi, p, kb, cs, points=40)
        if s:
            sized[c.origin].append((s.best_amount, s.net_profit))
    result = {}
    for origin, items in sized.items():
        items.sort()
        if not items:
            result[origin] = None
            continue
        amounts = sorted(a for a, _ in items)
        result[origin] = {
            "routes_profitable_at_some_size": len(items),
            "smallest_profitable_amount": str(items[0][0]),
            "net_at_smallest": str(items[0][1]),
            "median_best_amount": str(amounts[len(amounts) // 2]),
            "snapshot_utc": iso(last.received_ms),
        }
    return result


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main(recording, record, out):
    rows, wins = windows(record)
    commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True).stdout.strip()
    doc = {
        "schema": "luna.opportunity_windows.v1",
        "paper_only": True,
        "profit_claim": False,
        "source": {"recording": Path(recording).name, "recording_sha256": sha256(recording),
                   "hunt_record": Path(record).name, "snapshots": len(rows),
                   "first_utc": iso(rows[0]["ts"]), "last_utc": iso(rows[-1]["ts"]),
                   "span_s": (rows[-1]["ts"] - rows[0]["ts"]) / 1000,
                   "code_commit": commit},
        "assumptions": {"fee_rate": str(FEE), "fee_status": "UNVERIFIED placeholder",
                        "constraints_status": "UNVERIFIED placeholder (step 1e-8, min 1e-8)",
                        "hunt_capital": {k: str(v) for k, v in HUNT_CAPITAL.items()},
                        "min_entry": {k: str(v) for k, v in MIN_ENTRY.items()},
                        "irt_toman_per_rial": str(TOMAN_PER_RIAL),
                        "guard": "cross-rate deviation 5% (fail closed)",
                        "gate": "MarketFeedGate, consecutive=3, quarantine 5%"},
        "minimum_entry": min_entry(recording),
        "windows": wins,
        "caveat": "One short recording. Gaps between snapshots are irregular (1.5 to 49 s). Durations are recorded time only, not executable time.",
    }
    Path(out).write_text(json.dumps(doc, ensure_ascii=False, indent=2), encoding="utf-8")
    print("routes", len(wins), "snapshots", len(rows))


if __name__ == "__main__":
    main(*sys.argv[1:4])
