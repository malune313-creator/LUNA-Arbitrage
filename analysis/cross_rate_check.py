"""Cross-rate consistency: implied USDT/IRT from each asset's IRT and USDT mids vs the direct USDTIRT mid.

Usage: python3 cross_rate_check.py <snapshots.jsonl>
Data file is not in the repo (recorded attachment). Output is a measurement, not a profit claim.
"""
import json, sys, statistics as st

def mid(v):
    if not v or not v.get("bids") or not v.get("asks"):
        return None
    return (float(v["bids"][0][0]) + float(v["asks"][0][0])) / 2

devs, per_asset = [], {}
for ln in open(sys.argv[1], encoding="utf-8"):
    p = json.loads(ln)["payload"]
    usdt_irt = mid(p.get("USDTIRT"))
    if not usdt_irt:
        continue
    for s, v in p.items():
        if s in ("status", "USDTIRT") or not s.endswith("USDT"):
            continue
        base = s[:-4]
        ir, um = mid(p.get(base + "IRT")), mid(v)
        if ir and um:
            d = (ir / um) / usdt_irt - 1
            devs.append(d)
            per_asset.setdefault(base, []).append(d)
ab = sorted(abs(x) for x in devs); n = len(ab)
print(f"pairs {n}; median {100*ab[n//2]:.2f}%, p90 {100*ab[int(n*.9)]:.2f}%, p99 {100*ab[int(n*.99)]:.2f}%, max {100*ab[-1]:.1f}%")
for a, xs in sorted(per_asset.items(), key=lambda kv: -abs(st.median(kv[1])))[:8]:
    print(f"  {a}: median dev {100*st.median(xs):.1f}% over {len(xs)} snapshots")
