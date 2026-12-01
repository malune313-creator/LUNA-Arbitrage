"""Hunt session: feed gate -> opportunity hunter -> append-only record, per snapshot.

Fail closed: a MarketFeedGate is required (warm-up, liveness and quarantine apply). Paper only.
The record stores what was found per snapshot; it is evidence of what the engine saw, not a profit claim.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path
from typing import Iterable, Mapping

from luna.cycle_pricing import MarketSpec
from luna.discovery import PricedRoute
from luna.hunter import hunt_opportunities
from luna.paper_config import HUNT_MAX_BOOK_AGE_MS
from luna.market_constraints import MarketConstraints
from luna.orderbook import OrderBook
from luna.risk_controls import rotate_if_over


@dataclass(frozen=True, slots=True)
class HuntReport:
    ts: int
    routes: tuple[PricedRoute, ...]
    gate_rejections: Mapping[str, str] = field(default_factory=dict)
    diagnostics: Mapping[str, int] = field(default_factory=dict)


class OpportunityRecorder:
    """Append-only JSON Lines record: one line per snapshot."""

    def __init__(self, path: str | Path, *, max_bytes: int | None = None) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._max_bytes = max_bytes

    def write(self, report: HuntReport) -> None:
        line = {
            "ts": report.ts,
            "routes": [
                {
                    "route_id": r.route_id,
                    "origin": r.origin,
                    "best_amount": str(r.best_amount),
                    "net_profit": str(r.net_profit),
                    "return": str(r.net_profit / r.best_amount),
                    "capacity": str(r.capacity),
                    "markets": sorted(r.markets),
                }
                for r in report.routes
            ],
            "gate_rejected": len(report.gate_rejections),
            "diagnostics": dict(report.diagnostics),
        }
        rotate_if_over(self.path, self._max_bytes)
        with self.path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(line, sort_keys=True) + "\n")


def run_paper_hunt(
    markets: Mapping[str, MarketSpec],
    books: Mapping[str, OrderBook],
    constraints: Mapping[str, MarketConstraints],
    feed_gate,
    *,
    now_ms: int,
    capital: Mapping[str, Decimal],
    min_entry: Mapping[str, Decimal],
    max_per_origin: int = 2,
    max_trade_by_origin: Mapping[str, Decimal] | None = None,
    max_cross_deviation: Decimal | None = Decimal("0.05"),
    max_spread: Decimal | None = None,
    max_book_age_ms: int = HUNT_MAX_BOOK_AGE_MS,
    pool: int = 60,
    recorder: OpportunityRecorder | None = None,
    min_legs: int = 3,
) -> HuntReport:
    if feed_gate is None:
        raise ValueError("run_paper_hunt requires a MarketFeedGate (fed with every snapshot)")
    kept_markets, kept_books, gate_report = feed_gate.admit(markets, books, now_ms)
    plan = hunt_opportunities(
        kept_markets, kept_books, constraints,
        capital=capital, min_entry=min_entry, max_per_origin=max_per_origin,
        max_trade_by_origin=max_trade_by_origin,
        max_cross_deviation=max_cross_deviation, max_spread=max_spread, pool=pool,
        now_ms=now_ms, max_book_age_ms=max_book_age_ms, min_legs=min_legs,
    )
    report = HuntReport(now_ms, plan.routes, dict(gate_report.rejected), plan.diagnostics)
    if recorder is not None:
        recorder.write(report)
    return report


def run_hunt_session(
    snapshots: Iterable[tuple[int, Mapping[str, OrderBook]]],
    markets: Mapping[str, MarketSpec],
    constraints: Mapping[str, MarketConstraints],
    feed_gate,
    *,
    capital: Mapping[str, Decimal],
    min_entry: Mapping[str, Decimal],
    out_path: str | Path | None = None,
    **hunt_kwargs,
) -> dict:
    """Feed every snapshot in order, hunt, and record. Returns a summary of the run."""
    recorder = OpportunityRecorder(out_path) if out_path is not None else None
    count = 0
    with_routes = 0
    best_return: dict[str, Decimal] = {}
    for ts, books in snapshots:
        feed_gate.observe(books, ts)
        report = run_paper_hunt(markets, books, constraints, feed_gate, now_ms=ts,
                                capital=capital, min_entry=min_entry, recorder=recorder, **hunt_kwargs)
        count += 1
        if report.routes:
            with_routes += 1
        for r in report.routes:
            ret = r.net_profit / r.best_amount
            if r.origin not in best_return or ret > best_return[r.origin]:
                best_return[r.origin] = ret
    return {"snapshots": count, "snapshots_with_routes": with_routes,
            "best_return_by_origin": {k: str(v) for k, v in sorted(best_return.items())}}
