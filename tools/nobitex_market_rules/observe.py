"""Observed bounds from raw public WebSocket recordings. Offline and read-only.

Reads JSONL written by tools/nobitex_ws_recorder/recorder.py and reports, per market:
- public:trades-SYMBOL: executed prices and volumes. Gaps and gcd bound the price grid (tick) and
  the volume grid (step) from above; the true value divides the gcd.
- public:market-stats-SYMBOL: isClosed values (market open or closed over the recording).

Output is OBSERVED evidence only. It is never a verified tick, step or minimum, and must not be
written into a rules file as VERIFIED or OPERATOR_CONFIRMED.

Usage:
  python observe.py recordings/nobitex/websocket/*.jsonl
"""
from __future__ import annotations

import json
import math
import sys
from collections import defaultdict
from decimal import Decimal
from fractions import Fraction
from pathlib import Path
from typing import Iterator

TRADES_PREFIX = "public:trades-"
STATS_PREFIX = "public:market-stats-"


def gcd_dec(values) -> Fraction:
    """Exact gcd of non-negative decimals, as a Fraction. Zero values are ignored."""
    g = Fraction(0)
    for value in values:
        f = Fraction(value)
        if f == 0:
            continue
        if g == 0:
            g = f
            continue
        num = math.gcd(g.numerator * f.denominator, f.numerator * g.denominator)
        g = Fraction(num, g.denominator * f.denominator)
    return g


def _messages(raw: str) -> Iterator[dict]:
    """Each JSON object in a raw WebSocket frame. Centrifugo can send several objects in one frame,
    separated by newlines; the recorder stores such frames as 'unparsed', so they are split here."""
    for part in raw.split("\n"):
        part = part.strip()
        if not part:
            continue
        try:
            msg = json.loads(part)
        except json.JSONDecodeError:
            continue
        if isinstance(msg, dict):
            yield msg


def iter_publications(path: Path) -> Iterator[tuple[str, dict]]:
    """(channel, data) for every push message, including those inside multi-message frames.
    Frames that are not JSON objects are skipped."""
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        record = json.loads(line)
        if record.get("event") not in ("publication", "unparsed"):
            continue
        for msg in _messages(record.get("raw", "")):
            push = msg.get("push")
            if not isinstance(push, dict):
                continue
            channel = push.get("channel")
            pub = push.get("pub", {})
            data = pub.get("data", pub) if isinstance(pub, dict) else None
            if isinstance(channel, str) and isinstance(data, dict):
                yield channel, data


def analyse(paths: list[Path]) -> tuple[dict, dict]:
    trades: dict[str, dict] = defaultdict(lambda: {"frames": 0, "bad": 0, "prices": set(), "volumes": set()})
    stats: dict[str, dict] = defaultdict(lambda: {"frames": 0, "isClosed": set()})
    for path in paths:
        for channel, data in iter_publications(path):
            if channel.startswith(TRADES_PREFIX):
                entry = trades[channel[len(TRADES_PREFIX):]]
                entry["frames"] += 1
                try:
                    entry["prices"].add(Decimal(str(data["price"])))
                    entry["volumes"].add(Decimal(str(data["volume"])))
                except (KeyError, ArithmeticError, ValueError):
                    entry["bad"] += 1
            elif channel.startswith(STATS_PREFIX) and channel != "public:market-stats-all":
                entry = stats[channel[len(STATS_PREFIX):]]
                entry["frames"] += 1
                if "isClosed" in data:
                    entry["isClosed"].add(bool(data["isClosed"]))
    return trades, stats


def report(trades: dict, stats: dict) -> str:
    lines = ["OBSERVED ONLY. Not a rule. Verified values need an official source or operator confirmation."]
    for symbol in sorted(trades):
        t = trades[symbol]
        prices = sorted(t["prices"])
        volumes = sorted(v for v in t["volumes"] if v > 0)
        gaps = [b - a for a, b in zip(prices, prices[1:]) if b > a]
        lines.append(f"{symbol} trades: frames={t['frames']} unparsed={t['bad']} "
                     f"distinct_prices={len(prices)} distinct_volumes={len(volumes)}")
        lines.append(f"  price: smallest_gap={min(gaps) if gaps else None} gcd={gcd_dec(prices)} (tick divides gcd)")
        lines.append(f"  volume: smallest={volumes[0] if volumes else None} gcd={gcd_dec(volumes)} (step divides gcd)")
    for symbol in sorted(stats):
        s = stats[symbol]
        lines.append(f"{symbol} market-stats: frames={s['frames']} "
                     f"isClosed_values={sorted(s['isClosed']) if s['isClosed'] else 'field absent'}")
    return "\n".join(lines)


def main(argv: list[str]) -> int:
    if not argv:
        print(__doc__)
        return 2
    trades, stats = analyse([Path(p) for p in argv])
    print(report(trades, stats))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
