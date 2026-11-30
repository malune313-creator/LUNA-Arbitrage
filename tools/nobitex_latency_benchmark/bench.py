"""Read-only REST latency benchmark for the public Nobitex order-book endpoint.

Run it on the machine that will host LUNA. Results from another location are not valid
for that machine. Stdlib only. Default pacing stays at or under 60 requests/minute (owner policy, 2026-11-28).

Usage:
  python bench.py --symbol BTCIRT --count 300 --delay 1.0 --out-dir ./bench_out
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import statistics
import time
from pathlib import Path
from typing import Callable
from urllib.request import Request, urlopen

BASE_URL = "https://apiv2.nobitex.ir"
MAX_PER_MINUTE = 60  # owner policy: at most 60 REST requests per minute


def percentile(sorted_values: list[float], pct: float) -> float:
    """Nearest-rank percentile of an already sorted, non-empty list."""
    if not sorted_values:
        raise ValueError("no values")
    rank = math.ceil(pct / 100 * len(sorted_values))
    return sorted_values[min(max(rank, 1), len(sorted_values)) - 1]


def summarize(rtts_ms: list[float], total: int, timeouts: int, http_errors: int) -> dict:
    """Summary over successful RTTs. Ratios are over all attempts, not only successes."""
    if total <= 0:
        raise ValueError("total must be positive")
    ok = sorted(rtts_ms)
    summary = {"attempts": total, "successes": len(ok),
               "success_ratio": len(ok) / total,
               "timeout_ratio": timeouts / total, "http_error_ratio": http_errors / total}
    if ok:
        summary.update({
            "min_ms": ok[0], "max_ms": ok[-1], "mean_ms": statistics.fmean(ok),
            "stdev_ms": statistics.pstdev(ok) if len(ok) > 1 else 0.0,
            "p50_ms": percentile(ok, 50), "p90_ms": percentile(ok, 90),
            "p95_ms": percentile(ok, 95), "p99_ms": percentile(ok, 99),
        })
    return summary


def run(symbol: str, count: int, delay_s: float, opener: Callable = urlopen,
        clock: Callable[[], float] = time.perf_counter, sleep: Callable[[float], None] = time.sleep,
        timeout_s: float = 5.0) -> tuple[list[dict], dict]:
    if not symbol.isascii() or not symbol.isalnum():
        raise ValueError("symbol must contain only letters and digits")
    if count <= 0:
        raise ValueError("count must be positive")
    if delay_s * MAX_PER_MINUTE < 60:
        raise ValueError("delay is too short for the 60 requests/minute owner limit")
    url = f"{BASE_URL}/v3/orderbook/{symbol.upper()}"
    rows: list[dict] = []
    rtts: list[float] = []
    timeouts = http_errors = 0
    for i in range(count):
        wall_ms = int(time.time() * 1000)
        start = clock()
        status, nbytes, error = None, 0, ""
        try:
            with opener(Request(url, headers={"Accept": "application/json"}, method="GET"), timeout=timeout_s) as resp:
                status = resp.status
                body = resp.read()
                nbytes = len(body)
                if status != 200:
                    http_errors += 1
                    error = f"HTTP {status}"
                else:
                    payload = json.loads(body.decode("utf-8"))
                    if payload.get("status") != "ok":
                        http_errors += 1
                        error = "payload status not ok"
        except TimeoutError:
            timeouts += 1
            error = "timeout"
        except OSError as exc:
            if "timed out" in str(exc).lower():
                timeouts += 1
                error = "timeout"
            else:
                http_errors += 1
                error = type(exc).__name__
        except Exception as exc:  # any other failure is recorded, never hidden
            http_errors += 1
            error = type(exc).__name__
        rtt_ms = (clock() - start) * 1000
        if not error:
            rtts.append(rtt_ms)
        rows.append({"index": i, "wall_ms": wall_ms, "rtt_ms": round(rtt_ms, 3),
                     "status": status, "bytes": nbytes, "error": error})
        if i + 1 < count:
            sleep(delay_s)
    summary = summarize(rtts, count, timeouts, http_errors)
    summary.update({"symbol": symbol.upper(), "endpoint": "/v3/orderbook/{SYMBOL}",
                    "delay_s": delay_s, "timeout_s": timeout_s})
    return rows, summary


def write_outputs(rows: list[dict], summary: dict, out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    with (out_dir / "latency_samples.csv").open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
    (out_dir / "latency_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--symbol", default="BTCIRT")
    parser.add_argument("--count", type=int, default=300)
    parser.add_argument("--delay", type=float, default=1.0)
    parser.add_argument("--timeout", type=float, default=5.0)
    parser.add_argument("--out-dir", type=Path, default=Path("bench_out"))
    args = parser.parse_args(argv)
    rows, summary = run(args.symbol, args.count, args.delay, timeout_s=args.timeout)
    write_outputs(rows, summary, args.out_dir)
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
