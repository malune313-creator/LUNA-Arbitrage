"""Write a funnel log (one JSON line per snapshot per pass) from a REST recording.

Input : recorder JSONL (fields: received_ms, payload) written by src/luna/recorder.py.
Output: funnel JSONL (one line per snapshot per evidence pass).

Two passes per snapshot, both measurement only:
  EXECUTABLE  universe = markets with verified rules (same rule as the live path). With no
              verified rules the universe is empty and the record says so.
  SCREEN_ONLY universe = every IRT/USDT market in the feed, priced with PLACEHOLDER constraints
              (tick and step 1e-8, no minimum). Its numbers are a screen, never an executable result.

Fees are the base-tier taker fees used by the service (IRT 0.25 %, USDT 0.13 %); they are
UNVERIFIED for this account and are recorded in the output header.

Usage:
  PYTHONPATH=src python3 tools/funnel_log/run_funnel.py \
      --recording recordings/nobitex/rest/<file>.jsonl \
      --rules analysis/nobitex_options/owner_rules_2026-11-27.json \
      --out funnel/run.jsonl
"""
from __future__ import annotations

import argparse
import json
import sys
from decimal import Decimal as D
from pathlib import Path

from luna.cycle_pricing import MarketSpec
from luna.discovery import DiscoveryConfig, discover
from luna.funnel_log import EVIDENCE_EXECUTABLE, EVIDENCE_SCREEN_ONLY, FunnelInput, append_jsonl, funnel_record
from luna.market_constraints import MarketConstraints
from luna.mvp.feed import markets_for
from luna.mvp.rules import load_verified_rules
from luna.orderbook import books_from_all_payload

FEE_IRT = D("0.0025")
FEE_USDT = D("0.0013")
MAX_BOOK_AGE_MS = 5_000
PLACEHOLDER = MarketConstraints(D("0.00000001"), D("0.00000001"), D("0"), D("0"))  # UNVERIFIED, screen only


def _header(out: Path, args: argparse.Namespace) -> None:
    header = {
        "type": "header",
        "recording": str(args.recording),
        "rules_file": None if args.rules is None else str(args.rules),
        "fee_irt": str(FEE_IRT), "fee_usdt": str(FEE_USDT), "fee_status": "UNVERIFIED (base tier)",
        "max_book_age_ms": MAX_BOOK_AGE_MS,
        "placeholder_constraints": "SCREEN_ONLY: tick/step 1e-8, no minimum (UNVERIFIED)",
    }
    append_jsonl(out, header)


def _run_pass(ts: int, books, universe_markets, constraints, cfg):
    return discover(universe_markets, books, constraints, cfg, now_ms=ts, max_book_age_ms=MAX_BOOK_AGE_MS)


def _inventory(ts: int, books) -> dict:
    """Whole-feed inventory of the first snapshot: every symbol the feed delivered, by quote."""
    by_quote: dict[str, list[str]] = {}
    for sym in sorted(books):
        quote = "USDT" if sym.endswith("USDT") else "IRT" if sym.endswith("IRT") else "OTHER"
        by_quote.setdefault(quote, []).append(sym)
    return {
        "type": "inventory",
        "ts_ms": ts,
        "symbols_total": len(books),
        "symbols_by_quote": {q: len(v) for q, v in sorted(by_quote.items())},
        "symbols": {q: v for q, v in sorted(by_quote.items())},
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Funnel log from a REST recording (measurement only)")
    ap.add_argument("--recording", required=True, type=Path)
    ap.add_argument("--rules", type=Path, default=None, help="operator rules file (verified fields only)")
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--max-snapshots", type=int, default=0, help="0 = all")
    args = ap.parse_args(argv)

    if args.out.exists():
        args.out.unlink()
    _header(args.out, args)
    cfg = DiscoveryConfig()

    verified = load_verified_rules(args.rules, now_ms=None, max_reference_age_ms=None) if args.rules else {}
    written = 0
    with args.recording.open(encoding="utf-8") as fh:
        for line in fh:
            if not line.strip():
                continue
            if args.max_snapshots and written >= args.max_snapshots:
                break
            record = json.loads(line)
            ts = int(record["received_ms"])
            books = books_from_all_payload(record["payload"], ts)

            # EXECUTABLE pass: same market rule as the live path.
            exec_markets, exec_constraints = markets_for(books, FEE_IRT, FEE_USDT, verified)
            exec_result = _run_pass(ts, books, exec_markets, exec_constraints, cfg)
            append_jsonl(args.out, funnel_record(
                FunnelInput(ts, EVIDENCE_EXECUTABLE, books, frozenset(exec_markets), frozenset(verified)),
                exec_result,
            ) | {"type": "snapshot"})

            # SCREEN pass: every IRT/USDT market, placeholder constraints, clearly labelled.
            screen_markets = {}
            for sym in books:
                if sym.endswith("USDT") and len(sym) > 4:
                    screen_markets[sym] = MarketSpec(sym, sym[:-4], "USDT", FEE_USDT)
                elif sym.endswith("IRT") and len(sym) > 3:
                    screen_markets[sym] = MarketSpec(sym, sym[:-3], "IRT", FEE_IRT)
            screen_constraints = {s: PLACEHOLDER for s in screen_markets}
            screen_result = _run_pass(ts, books, screen_markets, screen_constraints, cfg)
            append_jsonl(args.out, funnel_record(
                FunnelInput(ts, EVIDENCE_SCREEN_ONLY, books, frozenset(screen_markets), frozenset()),
                screen_result,
            ) | {"type": "snapshot"})
            if written == 0:
                append_jsonl(args.out, _inventory(ts, books))
            written += 1

    print(json.dumps({"snapshots": written, "out": str(args.out)}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
