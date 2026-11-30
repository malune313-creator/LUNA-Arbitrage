"""Replay harness: recorded snapshots -> gated discovery -> execution evaluation.

Input: JSONL in the recorder format (source, received_ms, payload). Output: per-candidate
verdicts with evidence label RECORDED -> REPLAYED. Fee and constraints are operator inputs
(UNVERIFIED); results are a measurement of the recording, not a profit claim.

Replay uses received_ms as its time base. Books retain exchange and receive timestamps separately.
"""
from __future__ import annotations

import json
from collections import Counter
from dataclasses import dataclass
from decimal import Decimal as D
from pathlib import Path
from typing import Mapping, Sequence

from luna.cycle_pricing import MarketSpec
from luna.cycles import find_cycles
from luna.data_quality import ContentChangeTracker, CrossRateMonitor, filter_for_discovery
from luna.discovery import DiscoveryConfig, discover
from luna.execution_eval import evaluate_execution
from luna.graph_builder import build_conversion_edges
from luna.market_constraints import MarketConstraints
from luna.market_policy import apply_market_policy
from luna.orderbook import BookStatus, Level, OrderBook, books_from_all_payload

HUBS = frozenset({"IRT", "USDT"})
QUOTES = ("USDT", "IRT")


def _split(symbol: str) -> tuple[str, str]:
    for q in QUOTES:
        if symbol.endswith(q):
            return symbol[: -len(q)], q
    raise ValueError(f"unknown quote for {symbol}")


@dataclass(frozen=True, slots=True)
class Snapshot:
    received_ms: int
    books: Mapping[str, OrderBook]


def load_snapshots(path: Path) -> list[Snapshot]:
    """Parse a recording. Books with an empty or crossed side are skipped (counted by the caller)."""
    out: list[Snapshot] = []
    for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        record = json.loads(line)
        raw_time = record["received_ms"]
        if type(raw_time) is not int and not (isinstance(raw_time, str) and raw_time.isascii() and raw_time.isdecimal()):
            raise ValueError(f"line {line_number}: received_ms must be a non-negative integer")
        now = int(raw_time)
        if now < 0:
            raise ValueError(f"line {line_number}: received_ms must be a non-negative integer")
        if out and now < out[-1].received_ms:
            raise ValueError(f"line {line_number}: received_ms precedes the previous snapshot")
        payload = record["payload"]
        books = books_from_all_payload(payload, now)
        out.append(Snapshot(now, books))
    return out


def build_history(snapshots: Sequence[Snapshot]) -> dict[str, list[OrderBook]]:
    history: dict[str, list[OrderBook]] = {}
    for snap in snapshots:
        for sym, book in snap.books.items():
            history.setdefault(sym, []).append(book)
    return history


def _markets_and_constraints(books: Mapping[str, OrderBook], fee: D):
    markets = {s: MarketSpec(s, *_split(s), fee) for s in books}
    rule = MarketConstraints(D("0.00000001"), D("0.00000001"), D("0"), D("0"))  # UNVERIFIED placeholder
    constraints = {s: rule for s in books}
    return markets, constraints


def replay(
    snapshots: Sequence[Snapshot],
    *,
    indices: Sequence[int],
    fee: D,
    top_n: int,
    required_latency_ms: int,
    latency_grid_ms: Sequence[int],
    max_age_ms: int,
    max_unwind_loss_ratio: D,
    max_silence_ms: int = 30_000,
    quarantine_threshold: D = D("0.05"),
) -> list[dict]:
    """Run gated discovery at each index, then evaluate the top_n routes across the whole recording."""
    if any(type(index) is not int or not 0 <= index < len(snapshots) for index in indices):
        raise ValueError("every replay index must identify a snapshot in the recording")
    if any(current.received_ms < prior.received_ms for prior, current in zip(snapshots, snapshots[1:])):
        raise ValueError("replay snapshots must be ordered by received_ms")
    history = build_history(snapshots)
    tracker, monitor = ContentChangeTracker(), CrossRateMonitor()
    results: list[dict] = []
    wanted = set(indices)
    for i, snap in enumerate(snapshots):
        for book in snap.books.values():
            tracker.observe(book, snap.received_ms)
        monitor.observe(snap.books)
        if i not in wanted:
            continue
        markets, constraints = _markets_and_constraints(snap.books, fee)
        fm, fb, gate = filter_for_discovery(
            markets, dict(snap.books), tracker, monitor, now_ms=snap.received_ms,
            max_silence_ms=max_silence_ms, max_unchanged_ms=None,
            quarantine_threshold=quarantine_threshold)
        if not fm:
            results.append({"index": i, "received_ms": snap.received_ms, "note": "no markets passed gates",
                            "gate": dict(Counter(v.split(":")[0] for v in gate.rejected.values()))})
            continue
        cfg = DiscoveryConfig(hubs=HUBS, origins=HUBS)
        res = discover(fm, fb, {s: constraints[s] for s in fb}, cfg, now_ms=snap.received_ms, max_book_age_ms=max_silence_ms)
        priced = sorted(res.priced, key=lambda r: -r.net_profit)[:top_n]
        if not priced:
            results.append({"index": i, "received_ms": snap.received_ms,
                            "note": "no routes priced",
                            "cycles_considered": res.cycles_considered,
                            "discovery_rejections": dict(Counter(r.code for r in res.rejections))})
            continue
        permitted = apply_market_policy(fm.values(), HUBS).permitted
        edges = build_conversion_edges(permitted, hubs=HUBS)
        cycles = {c.route_id: c for c in find_cycles(edges, min_legs=cfg.min_legs, max_legs=cfg.max_legs)
                  if c.origin in cfg.origins}
        for route in priced:
            cycle = cycles.get(route.route_id)
            if cycle is None:
                continue
            verdict = evaluate_execution(
                cycle, route.best_amount, fm, constraints, history,
                source="RECORDED", t0_ms=snap.received_ms,
                required_latency_ms=required_latency_ms, latency_grid_ms=latency_grid_ms,
                max_age_ms=max_age_ms, max_unwind_loss_ratio=max_unwind_loss_ratio)
            results.append({
                "index": i, "route_id": route.route_id, "screen_net_profit": str(route.net_profit),
                "amount": str(route.best_amount), "evidence": verdict.evidence, "accepted": verdict.accepted,
                "reason": verdict.reason,
                "profit_by_latency": [(l, None if p is None else str(p)) for l, p in verdict.profit_by_latency],
                "worst_unwind_loss_ratio": None if verdict.worst_unwind_loss_ratio is None else str(verdict.worst_unwind_loss_ratio),
            })
    return results


def main(argv: list[str] | None = None) -> int:
    import argparse

    p = argparse.ArgumentParser(description="Replay recorded Nobitex snapshots through gates and execution evaluation.")
    p.add_argument("recording", type=Path)
    p.add_argument("--indices", default="15,30,45,59")
    p.add_argument("--fee", default="0.001", help="UNVERIFIED per-leg fee")
    p.add_argument("--top", type=int, default=20)
    p.add_argument("--latency-ms", type=int, default=5000)
    p.add_argument("--max-age-ms", type=int, default=15000)
    p.add_argument("--max-unwind", default="0.05")
    args = p.parse_args(argv)
    snaps = load_snapshots(args.recording)
    grid = (0, args.latency_ms, 2 * args.latency_ms)
    out = replay(snaps, indices=[int(x) for x in args.indices.split(",")], fee=D(args.fee), top_n=args.top,
                 required_latency_ms=args.latency_ms, latency_grid_ms=grid, max_age_ms=args.max_age_ms,
                 max_unwind_loss_ratio=D(args.max_unwind))
    print(json.dumps(out, default=str, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
