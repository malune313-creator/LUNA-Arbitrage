#!/usr/bin/env python3
"""Which rule fields does the public options payload give for each market? (read-only, measurement)

Parses coverage_out/options.json with the service's own parser (luna.mvp.exchange_snapshot) and
compares it with the market list in coverage_out/symbols.csv. It reports presence only. It does not
infer any rule from decimal precision, and it does not map minOrders keys to markets (the service
keeps them raw for the same reason).

Usage (from repo root, with PYTHONPATH=src):
  python3 tools/market_coverage/options_coverage.py --coverage coverage_out --options coverage_out/options.json
"""
from __future__ import annotations

import argparse
import csv
import json
import time
from collections import Counter
from pathlib import Path

from luna.mvp.exchange_snapshot import MIN_ORDER_KEY_BY_QUOTE, parse_rules_snapshot

OPTIONS_URL = "https://apiv2.nobitex.ir/v2/options"


def main() -> int:
    ap = argparse.ArgumentParser(description="Rule-field presence per market (read-only)")
    ap.add_argument("--coverage", type=Path, default=Path("coverage_out"))
    ap.add_argument("--options", type=Path, default=Path("coverage_out/options.json"))
    args = ap.parse_args()

    doc = json.loads(args.options.read_text(encoding="utf-8"))
    snap = parse_rules_snapshot(doc, endpoint=OPTIONS_URL, fetched_at_ms=int(time.time() * 1000))

    with (args.coverage / "symbols.csv").open(encoding="utf-8") as fh:
        market_rows = list(csv.DictReader(fh))
    feed = {r["symbol"]: r["quote"] for r in market_rows}

    have_tick = {s for s, m in snap.markets.items() if m.price_precision_raw is not None}
    have_step = {s for s, m in snap.markets.items() if m.amount_precision_raw is not None}
    have_both = have_tick & have_step

    per_quote = {}
    for quote in ("IRT", "USDT"):
        feed_q = {s for s, q in feed.items() if q == quote}
        per_quote[quote] = {
            "feed_markets": len(feed_q),
            "tick_raw_present": len(feed_q & have_tick),
            "step_raw_present": len(feed_q & have_step),
            "tick_and_step_raw_present": len(feed_q & have_both),
            "missing_from_options": sorted(feed_q - set(snap.markets))[:50],
        }

    out = {
        "options_content_sha256": snap.content_sha256,
        "options_markets": len(snap.markets),
        "feed_markets": len(feed),
        "in_feed_not_in_options": len(set(feed) - set(snap.markets)),
        "in_options_not_in_feed": len(set(snap.markets) - set(feed)),
        "per_quote": per_quote,
        "min_order_keys_raw": sorted(snap.raw_min_orders),
        "min_order_key_by_quote_mapping": MIN_ORDER_KEY_BY_QUOTE,
        "min_order_quote_entry_present": {
            q: MIN_ORDER_KEY_BY_QUOTE.get(q) in snap.raw_min_orders for q in ("IRT", "USDT")
        },
        "fees": {"raw": str(snap.fees)} if snap.fees is not None else None,
        "status": "PRESENCE ONLY. Rule meaning and minimum-per-market are NOT verified.",
    }
    (args.coverage / "options_coverage.json").write_text(
        json.dumps(out, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    print(json.dumps(out, indent=2, ensure_ascii=False, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
