"""Paper-trading simulation on SYNTHETIC books, with two pipelines run on identical snapshots.

  BASELINE  the paper service as it runs today (LunaService.step_books): feed gate, hunter,
            depth tracking, market cooldown, daily and cycle loss controls, atomic ledger.
  GATED     the same service, plus two gates the live path does NOT have yet:
            (1) per-leg slippage: the VWAP deviation from mid on the visible depth must not
                exceed MAX_SLIPPAGE_BPS for any leg;
            (2) recurrence: a route may complete at most MAX_REPEATS times and must wait
                RECURRENCE_COOLDOWN_MS after each completion.

Everything here is a simulation:
  * books are generated (seeded random walks), not Nobitex data;
  * the market rules are SYNTHETIC constraints, not verified rules, and are never written to
    LUNA_MARKET_RULES_PATH or any live file;
  * MAX_SLIPPAGE_BPS and the recurrence values are SIMULATION INPUTS, not owner-approved limits;
  * results are not profit evidence.

No network, no environment reads, no keys, no orders. Output is written to --out only.
Usage: python run_simulation.py --out <dir> [--snapshots 2000] [--seed 7]
"""
from __future__ import annotations

import argparse
import contextlib
import io
import json
import math
import random
import sys
import tempfile
from dataclasses import dataclass, field
from decimal import Decimal, ROUND_HALF_EVEN
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

import luna.mvp.service as service_mod  # noqa: E402
from luna.hunt_session import HuntReport  # noqa: E402
from luna.market_constraints import MarketConstraints  # noqa: E402
from luna.market_registry import MarketMetadata, MarketRegistry  # noqa: E402
from luna.mvp.config import MvpConfig  # noqa: E402
from luna.mvp.service import LunaService  # noqa: E402
from luna.orderbook import BookStatus, Level, OrderBook  # noqa: E402
from luna.slippage import ExecutionSide, estimate_slippage  # noqa: E402

SIMULATION_LABEL = "SYNTHETIC SIMULATION. Generated books, synthetic rules, simulation-only limits. Not profit evidence."

# SYNTHETIC rules: each value is an invented simulation input, not a Nobitex rule.
SYNTHETIC_RULES = {
    "BTCIRT": MarketConstraints(Decimal("10"), Decimal("0.000001"), Decimal("0.000001"), Decimal("3000000")),
    "BTCUSDT": MarketConstraints(Decimal("0.01"), Decimal("0.000001"), Decimal("0.000001"), Decimal("11")),
    "USDTIRT": MarketConstraints(Decimal("10"), Decimal("0.01"), Decimal("0.01"), Decimal("3000000")),
    "ETHIRT": MarketConstraints(Decimal("10"), Decimal("0.00001"), Decimal("0.00001"), Decimal("3000000")),
    "ETHUSDT": MarketConstraints(Decimal("0.01"), Decimal("0.00001"), Decimal("0.00001"), Decimal("11")),
    "ADAIRT": MarketConstraints(Decimal("10"), Decimal("0.1"), Decimal("0.1"), Decimal("3000000")),
    "ADAUSDT": MarketConstraints(Decimal("0.0001"), Decimal("0.1"), Decimal("0.1"), Decimal("11")),
}

# Simulation inputs for the GATED run only. Not owner-approved; the live path has no such gate.
MAX_SLIPPAGE_BPS = Decimal("10")
MAX_REPEATS_PER_ROUTE = 3
RECURRENCE_COOLDOWN_MS = 60_000

# Fair values at t0 (synthetic). Rial per unit; USDT quotes in USDT.
START_PRICE = {"BTC_USD": Decimal("60000"), "ETH_USD": Decimal("3000"), "ADA_USD": Decimal("0.6"), "USD_IRT": Decimal("1000000")}
ASSET_OF = {"BTCIRT": "BTC", "BTCUSDT": "BTC", "ETHIRT": "ETH", "ETHUSDT": "ETH", "ADAIRT": "ADA", "ADAUSDT": "ADA", "USDTIRT": "USD"}


def _q(value: Decimal, step: Decimal) -> Decimal:
    return (value / step).quantize(Decimal("1"), rounding=ROUND_HALF_EVEN) * step


@dataclass
class SyntheticMarket:
    """Generator for one market. Mispricing is independent per market, so triangles appear sometimes."""
    symbol: str
    vol: float            # per-update log-noise std, e.g. 0.0012 = 0.12%
    spread_bps: Decimal
    depth_scale: Decimal  # base quantity of the top level
    rng: random.Random
    last: Decimal | None = None
    book_ts: int = 0

    def fair(self, drift: dict) -> Decimal:
        if self.symbol == "USDTIRT":
            return START_PRICE["USD_IRT"] * Decimal(str(math.exp(drift["USD_IRT"])))
        usd = START_PRICE[f"{ASSET_OF[self.symbol]}_USD"] * Decimal(str(math.exp(drift[ASSET_OF[self.symbol]])))
        if self.symbol.endswith("USDT"):
            return usd
        return usd * START_PRICE["USD_IRT"] * Decimal(str(math.exp(drift["USD_IRT"])))

    def quote(self, drift: dict, now_ms: int, tick: Decimal, step: Decimal) -> OrderBook:
        noise = self.rng.gauss(0.0, self.vol)
        mid = self.fair(drift) * Decimal(str(math.exp(noise)))
        self.last = mid
        half = mid * self.spread_bps / Decimal("20000")
        asks: dict[Decimal, Decimal] = {}
        bids: dict[Decimal, Decimal] = {}
        for i in range(8):
            off = mid * Decimal(i) * Decimal("0.0002")
            qty = max(_q(self.depth_scale * Decimal(str(round(self.rng.uniform(0.4, 1.6) / (1 + 0.6 * i), 6))), step), step)
            asks[_q(mid + half + off, tick)] = qty
            bids[_q(mid - half - off, tick)] = qty
        ask_levels = tuple(Level(p, asks[p]) for p in sorted(asks))
        bid_levels = tuple(Level(p, bids[p]) for p in sorted(bids, reverse=True))
        return OrderBook(self.symbol, bid_levels, ask_levels, now_ms - 150, now_ms, BookStatus.VALID)


def build_snapshots(n: int, seed: int, start_ms: int, interval_ms: int, update_prob: float, vol_scale: float):
    """Yield (received_ms, books) per snapshot. Markets not updated keep their last book (quiet market)."""
    rng = random.Random(seed)
    specs = {
        "BTCIRT": (0.0012, Decimal("8"), Decimal("0.05")), "BTCUSDT": (0.0012, Decimal("6"), Decimal("0.05")),
        "USDTIRT": (0.0008, Decimal("5"), Decimal("20000")), "ETHIRT": (0.0015, Decimal("12"), Decimal("0.5")),
        "ETHUSDT": (0.0015, Decimal("10"), Decimal("0.5")), "ADAIRT": (0.0020, Decimal("25"), Decimal("500")),
        "ADAUSDT": (0.0020, Decimal("20"), Decimal("500")),
    }
    gens = {s: SyntheticMarket(s, v * vol_scale, sp, d, random.Random(seed * 31 + i))
            for i, (s, (v, sp, d)) in enumerate(specs.items())}
    drift = {"BTC": 0.0, "ETH": 0.0, "ADA": 0.0, "USD_IRT": 0.0}
    books: dict[str, OrderBook] = {}
    for k in range(n):
        ts = start_ms + k * interval_ms
        for a in drift:  # slow common drift, same for every market of an asset
            drift[a] += rng.gauss(0.0, 0.0001)
        for sym, gen in gens.items():
            if k == 0 or rng.random() < update_prob:
                books[sym] = gen.quote(drift, ts, SYNTHETIC_RULES[sym].price_tick, SYNTHETIC_RULES[sym].quantity_step)
        yield ts, dict(books)


@dataclass
class Gates:
    """Slippage and recurrence for the GATED run. Both use the visible depth in the hunt books."""
    max_bps: Decimal
    max_repeats: int
    cooldown_ms: int
    completions: dict = field(default_factory=dict)   # route_id -> count
    last_ms: dict = field(default_factory=dict)       # route_id -> ms of last completion
    rejected: dict = field(default_factory=dict)      # reason -> count

    def check(self, route, books, now_ms: int) -> str | None:
        if self.completions.get(route.route_id, 0) >= self.max_repeats:
            return "REPEAT_LIMIT"
        last = self.last_ms.get(route.route_id)
        if last is not None and now_ms - last < self.cooldown_ms:
            return "RECURRENCE_COOLDOWN"
        for market, side, qty in route.leg_fills:
            book = books.get(market)
            if book is None:
                return "MISSING_BOOK"
            s = ExecutionSide.BUY_BASE if side == "ask" else ExecutionSide.SELL_BASE
            try:
                est = estimate_slippage(book, s, qty)
            except ValueError:
                return "INSUFFICIENT_DEPTH_FOR_SLIPPAGE"
            if est.slippage_bps > self.max_bps:
                return "SLIPPAGE_LIMIT"
        return None

    def note_completions(self, trades: list, now_ms: int) -> None:
        for t in trades:
            rid = t["route_id"]
            self.completions[rid] = self.completions.get(rid, 0) + 1
            self.last_ms[rid] = now_ms


def run(snapshots, cfg_dir: Path, *, gated: Gates | None, clock: dict, caps: dict) -> dict:
    cfg = MvpConfig(state_dir=cfg_dir, **caps)
    synthetic_markets = []
    for symbol, rule in SYNTHETIC_RULES.items():
        quote = "USDT" if symbol.endswith("USDT") else "IRT"
        base = symbol[:-len(quote)]
        synthetic_markets.append(MarketMetadata(
            symbol=symbol, base_asset=base, quote_asset=quote,
            is_spot=True, is_active=True,
            fee_rate=Decimal("0.0013") if quote == "USDT" else Decimal("0.0025"),
            price_tick=rule.price_tick, quantity_step=rule.quantity_step,
            min_quantity=rule.min_quantity, min_notional=rule.min_notional,
            source="SYNTHETIC SIMULATION ONLY",
            fee_asset="OUTPUT", fee_source="SYNTHETIC SIMULATION ONLY",
            fee_observed_ms=1, fee_profile_id="synthetic",
            quote_unit="RLS" if quote == "IRT" else "USDT",
        ))
    registry = MarketRegistry(synthetic_markets)
    svc = LunaService(cfg, rules=dict(SYNTHETIC_RULES), market_registry=registry,
                      clock_ms=lambda: clock["now"])
    original = service_mod.run_paper_hunt
    seen = {"trades": 0}

    if gated is not None:
        def gated_hunt(markets, books, constraints, feed_gate, **kw):
            report = original(markets, books, constraints, feed_gate, **kw)
            kept, reasons = [], {}
            for r in report.routes:
                why = gated.check(r, books, kw["now_ms"])
                if why is None:
                    kept.append(r)
                else:
                    reasons[why] = reasons.get(why, 0) + 1
                    gated.rejected[why] = gated.rejected.get(why, 0) + 1
            return HuntReport(report.ts, tuple(kept), dict(report.gate_rejections), dict(report.diagnostics))
        service_mod.run_paper_hunt = gated_hunt

    snapshots_run = 0
    routes_seen = 0
    applied_routes = 0
    try:
        for ts, books in snapshots:
            clock["now"] = ts
            with contextlib.redirect_stdout(io.StringIO()):  # the service prints one evidence line per snapshot
                svc.step_books(books, ts)
            snapshots_run += 1
            new = svc.ledger.trades[seen["trades"]:]
            seen["trades"] = len(svc.ledger.trades)
            applied_routes += len(new)
            if gated is not None:
                gated.note_completions(new, ts)
    finally:
        service_mod.run_paper_hunt = original

    final = {o: str(svc.ledger.balance(o)) for o in ("IRT", "USDT")}
    realized = {o: str(svc.ledger.realized(o)) for o in ("IRT", "USDT")}
    rules = dict(svc._rule_totals)
    return {
        "snapshots": snapshots_run,
        "trades_applied": applied_routes,
        "trades_by_origin": {o: sum(1 for t in svc.ledger.trades if t["origin"] == o) for o in ("IRT", "USDT")},
        "realized_by_origin": realized,
        "final_balance_by_origin": final,
        "decision_rules": rules,
        "gate_rejections_added": dict(gated.rejected) if gated is not None else {},
    }


def main() -> None:
    ap = argparse.ArgumentParser(description=SIMULATION_LABEL)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--snapshots", type=int, default=2000)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--interval-ms", type=int, default=5000)
    ap.add_argument("--update-prob", type=float, default=0.85)
    ap.add_argument("--vol-scale", type=float, default=1.0)
    # SIMULATION-ONLY overrides of the per-trade caps. Defaults are the service defaults (blocked case).
    ap.add_argument("--max-trade-irt", type=str, default=None)
    ap.add_argument("--max-trade-usdt", type=str, default=None)
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    start_ms = 1_800_000_000_000

    caps = {}
    if args.max_trade_irt is not None:
        caps["max_trade_irt"] = Decimal(args.max_trade_irt)
    if args.max_trade_usdt is not None:
        caps["max_trade_usdt"] = Decimal(args.max_trade_usdt)
    results = {}
    for name, gated in (("baseline", None), ("gated", Gates(MAX_SLIPPAGE_BPS, MAX_REPEATS_PER_ROUTE, RECURRENCE_COOLDOWN_MS))):
        clock = {"now": start_ms}
        snaps = build_snapshots(args.snapshots, args.seed, start_ms, args.interval_ms, args.update_prob, args.vol_scale)
        with tempfile.TemporaryDirectory(prefix=f"luna-sim-{name}-") as d:
            results[name] = run(snaps, Path(d), gated=gated, clock=clock, caps=caps)

    doc = {
        "label": SIMULATION_LABEL,
        "parameters": {
            "snapshots": args.snapshots, "seed": args.seed, "interval_ms": args.interval_ms,
            "update_prob": args.update_prob, "vol_scale": args.vol_scale,
            "gated_max_slippage_bps": str(MAX_SLIPPAGE_BPS), "gated_max_repeats": MAX_REPEATS_PER_ROUTE,
            "gated_recurrence_cooldown_ms": RECURRENCE_COOLDOWN_MS,
            "fees": {"taker_irt": "0.0025", "taker_usdt": "0.0013"},
            "rules": "SYNTHETIC (see SYNTHETIC_RULES)",
            "per_trade_caps": {"max_trade_irt": str(caps.get("max_trade_irt", "service default 10000000")),
                               "max_trade_usdt": str(caps.get("max_trade_usdt", "service default 10"))},
            "synthetic_usd_irt_rate": str(START_PRICE["USD_IRT"]),
        },
        "results": results,
    }
    (args.out / "simulation_summary.json").write_text(json.dumps(doc, indent=2, ensure_ascii=False), encoding="utf-8")
    print(SIMULATION_LABEL)
    print(json.dumps(results, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
