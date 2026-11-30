#!/usr/bin/env python3
"""Market coverage check for Nobitex public order books (read-only, no API key).

Polls GET https://api.nobitex.ir/v3/orderbook/all for a chosen duration and records, for every
symbol the feed returns, whether it had a non-empty bid side and ask side in each poll.

Answers:
  - which markets appear in the feed at all (every quote, not only a chosen list);
  - how often each market appears (share of polls);
  - whether the set of markets changes between polls (flicker).

Rate: default one GET every 0.2 s (300 per minute, the owner-approved order-book ceiling).
On HTTP 429 the script backs off 60 s and continues. Ctrl+C writes the summary for completed polls.

Usage (one hour):
  python3 market_coverage.py --hours 1 --interval 0.2 --out coverage_out
"""
from __future__ import annotations

import argparse
import csv
import json
import statistics
import time
import urllib.error
import urllib.request
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

URL = "https://apiv2.nobitex.ir/v3/orderbook/all"  # same REST host as src/luna/nobitex_rest.py BASE_URL
USER_AGENT = "luna-market-coverage/1.0 (read-only)"
MIN_INTERVAL_S = 0.2  # 300 requests per minute: the owner-approved order-book ceiling
BACKOFF_429_S = 60


def fetch(timeout: float) -> dict:
    req = urllib.request.Request(URL, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def usable_symbols(payload: dict) -> set[str]:
    """Symbols whose book has at least one bid and one ask. Anything else is not counted."""
    out: set[str] = set()
    for sym, value in payload.items():
        if sym == "status" or not isinstance(value, dict):
            continue
        if value.get("bids") and value.get("asks"):
            out.add(sym)
    return out


def quote_of(sym: str) -> str:
    if sym.endswith("USDT"):
        return "USDT"
    if sym.endswith("IRT"):
        return "IRT"
    return "OTHER"


def write_summary(out: Path, per_poll_counts: list[int], seen: Counter, first_poll: dict,
                  last_poll: dict, changes: int, failures: int, rate_limited: int,
                  requested: int, interval: float) -> dict:
    ok = len(per_poll_counts)
    rows = []
    for sym in sorted(seen, key=lambda s: (-seen[s], s)):
        rows.append({
            "symbol": sym,
            "quote": quote_of(sym),
            "polls_seen": seen[sym],
            "share_percent": round(seen[sym] / ok * 100, 1),
            "first_poll": first_poll[sym],
            "last_poll": last_poll[sym],
        })

    with (out / "symbols.csv").open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=["symbol", "quote", "polls_seen", "share_percent",
                                                "first_poll", "last_poll"])
        writer.writeheader()
        writer.writerows(rows)

    summary = {
        "source": URL,
        "run_utc": datetime.now(timezone.utc).isoformat(),
        "polls_requested": requested,
        "polls_ok": ok,
        "polls_failed": failures,
        "rate_limited_429": rate_limited,
        "interval_s": interval,
        "symbols_ever_seen": len(rows),
        "symbols_by_quote": dict(Counter(r["quote"] for r in rows)),
        "usable_symbols_per_poll": {
            "min": min(per_poll_counts),
            "median": statistics.median(per_poll_counts),
            "max": max(per_poll_counts),
        },
        "poll_to_poll_set_changes": changes,
        "always_present_95pct_or_more": [r["symbol"] for r in rows if r["share_percent"] >= 95],
        "intermittent_5_to_95pct": [r["symbol"] for r in rows if 5 <= r["share_percent"] < 95],
        "rare_under_5pct": [r["symbol"] for r in rows if r["share_percent"] < 5],
    }
    (out / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    return summary


def main() -> int:
    ap = argparse.ArgumentParser(description="Nobitex market coverage (read-only)")
    ap.add_argument("--hours", type=float, default=1.0, help="how long to run (default 1 hour)")
    ap.add_argument("--interval", type=float, default=MIN_INTERVAL_S,
                    help=f"seconds between polls (>= {MIN_INTERVAL_S})")
    ap.add_argument("--timeout", type=float, default=5.0)
    ap.add_argument("--out", type=Path, default=Path("coverage_out"))
    args = ap.parse_args()
    if args.interval < MIN_INTERVAL_S:
        raise SystemExit(f"interval below {MIN_INTERVAL_S} s would exceed the 300/min ceiling")
    if args.hours <= 0:
        raise SystemExit("hours must be positive")

    requested = max(1, round(args.hours * 3600 / args.interval))  # planned polls (reporting only)
    deadline = time.monotonic() + args.hours * 3600
    args.out.mkdir(parents=True, exist_ok=True)

    seen: Counter = Counter()
    first_poll: dict[str, int] = {}
    last_poll: dict[str, int] = {}
    per_poll_counts: list[int] = []
    previous: set[str] | None = None
    changes = 0
    failures = 0
    rate_limited = 0
    latencies: list[float] = []
    consecutive_failures = 0
    max_consecutive_failures = 20  # fail fast: a dead host must not burn the whole run

    print(f"running {requested} polls every {args.interval} s (about {args.hours} h)", flush=True)
    try:
        with (args.out / "polls.jsonl").open("w", encoding="utf-8") as log:
            i = -1
            while time.monotonic() < deadline:
                i += 1
                started = time.monotonic()
                stamp = datetime.now(timezone.utc).isoformat()
                try:
                    t_fetch = time.monotonic()
                    payload = fetch(args.timeout)
                    fetch_ms = round((time.monotonic() - t_fetch) * 1000, 1)
                except urllib.error.HTTPError as exc:
                    failures += 1
                    consecutive_failures += 1
                    log.write(json.dumps({"poll": i, "ts": stamp, "error": f"HTTP {exc.code}"}) + "\n")
                    print(f"poll {i + 1}/{requested}: HTTP {exc.code}", flush=True)
                    if exc.code == 429:
                        consecutive_failures = 0
                        rate_limited += 1
                        print(f"rate limited: backing off {BACKOFF_429_S} s", flush=True)
                        time.sleep(BACKOFF_429_S)
                    continue
                except Exception as exc:  # recorded, never guessed
                    failures += 1
                    consecutive_failures += 1
                    log.write(json.dumps({"poll": i, "ts": stamp, "error": repr(exc)}) + "\n")
                    print(f"poll {i + 1}/{requested}: error {exc!r}", flush=True)
                    if consecutive_failures >= max_consecutive_failures:
                        print(f"{consecutive_failures} consecutive failures: stopping", flush=True)
                        break
                else:
                    consecutive_failures = 0
                    syms = usable_symbols(payload)
                    per_poll_counts.append(len(syms))
                    for s in syms:
                        seen[s] += 1
                        first_poll.setdefault(s, i)
                        last_poll[s] = i
                    if previous is not None and syms != previous:
                        changes += 1
                    previous = syms
                    latencies.append(fetch_ms)
                    log.write(json.dumps({"poll": i, "ts": stamp, "fetch_ms": fetch_ms,
                                          "count": len(syms), "symbols": sorted(syms)}) + "\n")
                    if i % 100 == 0:
                        print(f"poll {i + 1}/{requested}: {len(syms)} usable symbols", flush=True)
                time.sleep(max(0.0, args.interval - (time.monotonic() - started)))
    except KeyboardInterrupt:
        print("\nstopped by user; writing summary for completed polls", flush=True)

    if not per_poll_counts:
        print("no successful poll; nothing to summarise", flush=True)
        return 1

    summary = write_summary(args.out, per_poll_counts, seen, first_poll, last_poll,
                            changes, failures, rate_limited, requested, args.interval)
    if latencies:
        ordered = sorted(latencies)
        summary["fetch_ms"] = {
            "min": ordered[0], "median": statistics.median(ordered),
            "p95": ordered[int(0.95 * (len(ordered) - 1))], "max": ordered[-1],
        }
        (args.out / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(summary, indent=2, ensure_ascii=False), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
