"""Measurement-only funnel log for one discovery pass.

Reads a finished DiscoveryResult and the books it was run on, and returns one JSON-serialisable
record that says where candidate cycles were lost and why. It never changes a decision: it is
called after discover() returns and its output is only written to a file.

Every record carries an `evidence` label:
  - EXECUTABLE: the universe used only markets with verified rules (the live path).
  - SCREEN_ONLY: the universe included markets without verified rules, priced with the
    constraints the caller supplied. Such numbers are a screen, not an executable result.
"""
from __future__ import annotations

import json
from collections import Counter
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from statistics import median
from typing import Mapping

from luna.discovery import DiscoveryResult
from luna.orderbook import BookStatus, OrderBook

EVIDENCE_EXECUTABLE = "EXECUTABLE"
EVIDENCE_SCREEN_ONLY = "SCREEN_ONLY"
AGE_BUCKETS_MS = (1_000, 2_000, 5_000, 8_000, 15_000)  # upper bounds; the last bucket is open-ended
REFERENCE_SYMBOL = "USDTIRT"
MAX_EXAMPLES = 5


def _age_bucket(age_ms: int) -> str:
    for bound in AGE_BUCKETS_MS:
        if age_ms <= bound:
            return f"<={bound}"
    return f">{AGE_BUCKETS_MS[-1]}"


def _quote_of(symbol: str) -> str:
    if symbol.endswith("USDT"):
        return "USDT"
    if symbol.endswith("IRT"):
        return "IRT"
    return "OTHER"


def _decimal_stats(values: list[Decimal]) -> dict[str, str | None]:
    if not values:
        return {"min": None, "median": None, "max": None}
    ordered = sorted(values)
    return {"min": str(ordered[0]), "median": str(median(ordered)), "max": str(ordered[-1])}


@dataclass(frozen=True, slots=True)
class FunnelInput:
    ts_ms: int
    evidence: str
    feed_books: Mapping[str, OrderBook]          # every book the feed delivered in this poll
    universe_symbols: frozenset[str]             # markets that entered discovery
    verified_symbols: frozenset[str]             # markets with verified rules (subset of universe when EXECUTABLE)


def funnel_record(inp: FunnelInput, result: DiscoveryResult) -> dict:
    if inp.evidence not in (EVIDENCE_EXECUTABLE, EVIDENCE_SCREEN_ONLY):
        raise ValueError(f"unknown evidence label {inp.evidence!r}")

    feed_status = Counter(book.status.value if isinstance(book.status, BookStatus) else str(book.status)
                          for book in inp.feed_books.values())
    feed_quotes = Counter(_quote_of(sym) for sym in inp.feed_books)

    # Book ages at the decision time, taken from the local receive timestamp.
    ages_all = [max(0, inp.ts_ms - b.received_timestamp_ms) for b in inp.feed_books.values()]
    ref_book = inp.feed_books.get(REFERENCE_SYMBOL)
    ref_age = None if ref_book is None else max(0, inp.ts_ms - ref_book.received_timestamp_ms)

    rejection_codes = Counter(r.code for r in result.rejections)
    rejection_by_origin: dict[str, Counter] = {}
    for r in result.rejections:
        rejection_by_origin.setdefault(r.origin, Counter())[r.code] += 1

    net_profits = [p.net_profit for p in result.priced]
    best_returns = [p.net_profit / p.best_amount for p in result.priced if p.best_amount > 0]

    examples = [
        {"route_id": r.route_id, "origin": r.origin, "code": r.code, "detail": r.detail}
        for r in result.rejections[:MAX_EXAMPLES]
    ]

    return {
        "ts_ms": inp.ts_ms,
        "evidence": inp.evidence,
        "feed": {
            "books_total": len(inp.feed_books),
            "books_by_status": dict(sorted(feed_status.items())),
            "books_by_quote": dict(sorted(feed_quotes.items())),
            "book_age_buckets": dict(sorted(Counter(_age_bucket(a) for a in ages_all).items())),
            "reference_symbol": REFERENCE_SYMBOL,
            "reference_present": ref_book is not None,
            "reference_age_ms": ref_age,
        },
        "universe": {
            "entered_discovery": len(inp.universe_symbols),
            "with_verified_rules": len(inp.verified_symbols),
            "policy_rejected": result.diagnostics.get("policy_rejected_markets", 0),
        },
        "discovery": {
            "cycles_considered": result.cycles_considered,
            "rejected_total": len(result.rejections),
            "rejected_by_code": dict(sorted(rejection_codes.items())),
            "rejected_by_origin": {o: dict(sorted(c.items())) for o, c in sorted(rejection_by_origin.items())},
            "priced": len(result.priced),
            "selected": len(result.selected),
        },
        "profit_screen": {
            "net_profit": _decimal_stats(net_profits),
            "net_return": _decimal_stats(best_returns),
            "positive": sum(1 for p in net_profits if p > 0),
        },
        "examples_rejected": examples,
    }


def append_jsonl(path: Path, record: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(record, sort_keys=True, ensure_ascii=False) + "\n")
