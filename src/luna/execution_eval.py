"""Execution-realism evaluation of a cycle: latency, unwind risk, slippage, persistence.

Screening (stepped_pricing) answers: does this cycle show profit on one snapshot?
This module answers: would the same cycle still be profitable if its legs are
sent one after another, each priced on the book visible when that leg is sent?

Rules:
- No lookahead: a leg priced at time t only uses snapshots with timestamp <= t.
- Stale snapshots (older than max_age_ms) are rejected, never silently used.
- Evidence tier: RECORDED history -> REPLAYED; synthetic history -> SIMULATED.
  Only REPLAYED results may be reported as evidence of profitability.
- Latency, age limits and unwind assumptions are operator inputs and are
  UNVERIFIED until measured (see docs/UNVERIFIED.md).
"""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, ROUND_DOWN
from typing import Mapping, Sequence

from luna.conversion import buy_base_with_quote, sell_base_for_quote
from luna.cycle_pricing import MarketSpec
from luna.cycles import ArbitrageCycle
from luna.market_constraints import MarketConstraints
from luna.orderbook import OrderBook
from luna.slippage import ExecutionSide, estimate_slippage
from luna.stepped_pricing import SteppedQuote, price_cycle_stepped

ZERO = Decimal("0")
ONE = Decimal("1")
BPS = Decimal("10000")
SOURCES = {"RECORDED": "REPLAYED", "SYNTHETIC": "SIMULATED"}


def book_at(history: Mapping[str, Sequence[OrderBook]], market: str, t_ms: int, max_age_ms: int) -> OrderBook:
    """Latest snapshot with exchange timestamp <= t_ms. History must be sorted ascending."""
    if max_age_ms < 0:
        raise ValueError("max_age_ms must be non-negative")
    books = history.get(market)
    if not books:
        raise ValueError(f"no history for {market}")
    chosen: OrderBook | None = None
    for book in books:
        if book.exchange_timestamp_ms <= t_ms:
            chosen = book
        else:
            break
    if chosen is None:
        raise ValueError(f"no snapshot at or before t for {market}")
    if t_ms - chosen.exchange_timestamp_ms > max_age_ms:
        raise ValueError(f"stale snapshot: {market}")
    return chosen


def priced_with_latency(
    cycle: ArbitrageCycle,
    amount: Decimal,
    markets: Mapping[str, MarketSpec],
    constraints: Mapping[str, MarketConstraints],
    history: Mapping[str, Sequence[OrderBook]],
    *,
    t0_ms: int,
    latency_ms: int,
    max_age_ms: int,
) -> SteppedQuote:
    """Leg i is sent at t0 + i * latency_ms and priced on the book visible then."""
    if latency_ms < 0:
        raise ValueError("latency_ms must be non-negative")
    base_books = {e.market: book_at(history, e.market, t0_ms, max_age_ms) for e in cycle.edges}

    def book_for_leg(leg_index: int, market: str) -> OrderBook:
        return book_at(history, market, t0_ms + leg_index * latency_ms, max_age_ms)

    return price_cycle_stepped(
        cycle, amount, markets, base_books, constraints,
        accounting_asset=cycle.origin, book_for_leg=book_for_leg,
    )


def _floor_step(value: Decimal, step: Decimal) -> Decimal:
    return (value / step).to_integral_value(rounding=ROUND_DOWN) * step


def direct_unwind_market(held: str, origin: str, markets: Mapping[str, MarketSpec]) -> str | None:
    """Single market that converts `held` back to `origin`, if one exists (sorted, deterministic)."""
    for name in sorted(markets):
        spec = markets[name]
        if {spec.base_asset, spec.quote_asset} == {held, origin}:
            return name
    return None


@dataclass(frozen=True, slots=True)
class UnwindResult:
    after_legs: int
    held_asset: str
    held_amount: Decimal
    recovered_origin: Decimal | None
    loss: Decimal | None


def unwind_after_failure(
    cycle: ArbitrageCycle,
    stepped: SteppedQuote,
    initial_amount: Decimal,
    markets: Mapping[str, MarketSpec],
    constraints: Mapping[str, MarketConstraints],
    history: Mapping[str, Sequence[OrderBook]],
    *,
    t0_ms: int,
    latency_ms: int,
    max_age_ms: int,
) -> list[UnwindResult]:
    """Loss if the cycle stops after k filled legs and the held asset is sold back to origin.

    Conservative: unspent residue of a leg is counted as zero recovery; the unwind
    is one direct market only. No direct market or insufficient depth -> recovered None.
    """
    origin = cycle.origin
    results: list[UnwindResult] = []
    for k in range(1, len(cycle.edges)):
        held_leg = stepped.quote.legs[k - 1]
        held_asset, held_amount = held_leg.output_asset, held_leg.net_output
        t_ms = t0_ms + k * latency_ms
        recovered = _recover(held_asset, held_amount, origin, markets, constraints, history, t_ms, max_age_ms)
        loss = None if recovered is None else initial_amount - recovered
        results.append(UnwindResult(k, held_asset, held_amount, recovered, loss))
    return results


def _recover(held, amount, origin, markets, constraints, history, t_ms, max_age_ms) -> Decimal | None:
    name = direct_unwind_market(held, origin, markets)
    if name is None:
        return None
    spec = markets[name]
    rule = constraints.get(name)
    if rule is None:
        return None
    book = book_at(history, name, t_ms, max_age_ms)
    fee = spec.fee_rate
    if spec.base_asset == held:  # sell held for origin
        sold = _floor_step(amount, rule.quantity_step)
        if sold < rule.min_quantity or sold <= 0:
            return None
        conv = sell_base_for_quote(book, sold)
        if not conv.fully_executable:
            return None
        return conv.gross_output * (ONE - fee)
    conv = buy_base_with_quote(book, amount)  # spend held to buy origin
    if not conv.fully_executable:
        return None
    base = _floor_step(conv.gross_output, rule.quantity_step)
    if base < rule.min_quantity or base <= 0:
        return None
    return base * (ONE - fee)


@dataclass(frozen=True, slots=True)
class ExecutionVerdict:
    route_id: str
    evidence: str
    profit_by_latency: tuple[tuple[int, Decimal | None], ...]
    required_latency_ms: int
    required_latency_profit: Decimal | None
    worst_unwind_loss_ratio: Decimal | None
    max_leg_slippage_bps: Decimal | None
    accepted: bool
    reason: str


def evaluate_execution(
    cycle: ArbitrageCycle,
    amount: Decimal,
    markets: Mapping[str, MarketSpec],
    constraints: Mapping[str, MarketConstraints],
    history: Mapping[str, Sequence[OrderBook]],
    *,
    source: str,
    t0_ms: int,
    required_latency_ms: int,
    latency_grid_ms: Sequence[int],
    max_age_ms: int,
    max_unwind_loss_ratio: Decimal,
    max_slippage_bps: Decimal | None = None,
) -> ExecutionVerdict:
    """Accept a cycle only if it stays profitable at the required latency, its worst
    single-failure unwind loss is within limit, and (optionally) leg slippage is within limit.
    Every rejection carries a reason; missing data rejects.
    """
    if source not in SOURCES:
        raise ValueError("source must be RECORDED or SYNTHETIC")
    if not (ZERO <= max_unwind_loss_ratio < ONE):
        raise ValueError("max_unwind_loss_ratio must be in [0, 1)")
    if max_slippage_bps is not None and max_slippage_bps < 0:
        raise ValueError("max_slippage_bps must be non-negative")
    grid = sorted(set(latency_grid_ms) | {required_latency_ms})
    evidence = SOURCES[source]

    profit_by_latency: list[tuple[int, Decimal | None]] = []
    for latency in grid:
        try:
            q = priced_with_latency(cycle, amount, markets, constraints, history,
                                    t0_ms=t0_ms, latency_ms=latency, max_age_ms=max_age_ms)
            profit_by_latency.append((latency, q.quote.net_profit))
        except ValueError:
            profit_by_latency.append((latency, None))
    table = tuple(profit_by_latency)

    def done(reason, accepted, req_profit=None, worst=None, slip=None):
        return ExecutionVerdict(cycle.route_id, evidence, table, required_latency_ms,
                                req_profit, worst, slip, accepted, reason)

    required = dict(table)[required_latency_ms]
    if required is None:
        return done("INFEASIBLE_AT_REQUIRED_LATENCY", False)
    if required <= 0:
        return done("UNPROFITABLE_AT_LATENCY", False, required)

    stepped = priced_with_latency(cycle, amount, markets, constraints, history,
                                  t0_ms=t0_ms, latency_ms=required_latency_ms, max_age_ms=max_age_ms)
    unwinds = unwind_after_failure(cycle, stepped, amount, markets, constraints, history,
                                   t0_ms=t0_ms, latency_ms=required_latency_ms, max_age_ms=max_age_ms)
    if any(u.loss is None for u in unwinds):
        return done("UNWIND_UNAVAILABLE", False, required)
    worst_loss = max((u.loss for u in unwinds), default=ZERO)
    worst_ratio = max(ZERO, worst_loss) / amount
    if worst_ratio > max_unwind_loss_ratio:
        return done("UNWIND_RISK_EXCEEDED", False, required, worst_ratio)

    max_slip = None
    if max_slippage_bps is not None:
        worst_bps = ZERO
        for i, leg in enumerate(stepped.quote.legs):
            market = markets[leg.market]
            buying_base = leg.input_asset == market.quote_asset and leg.output_asset == market.base_asset
            side = ExecutionSide.BUY_BASE if buying_base else ExecutionSide.SELL_BASE
            qty = leg.gross_output if buying_base else leg.input_amount
            try:
                book = book_at(history, leg.market, t0_ms + i * required_latency_ms, max_age_ms)
                est = estimate_slippage(book, side, qty)
            except ValueError:
                return done("SLIPPAGE_UNMEASURABLE", False, required, worst_ratio)
            worst_bps = max(worst_bps, est.slippage_bps)
        max_slip = worst_bps
        if max_slip > max_slippage_bps:
            return done("SLIPPAGE_EXCEEDED", False, required, worst_ratio, max_slip)

    return done("ACCEPTED", True, required, worst_ratio, max_slip)


@dataclass(frozen=True, slots=True)
class PersistenceReport:
    samples: int
    profitable_samples: int
    profitable_fraction: Decimal
    profitable_run_ms: tuple[int, ...]
    censored_runs: int
    median_profitable_run_ms: int | None


def persistence(
    cycle: ArbitrageCycle,
    amount: Decimal,
    markets: Mapping[str, MarketSpec],
    constraints: Mapping[str, MarketConstraints],
    history: Mapping[str, Sequence[OrderBook]],
    *,
    times_ms: Sequence[int],
    latency_ms: int,
    max_age_ms: int,
) -> PersistenceReport:
    """How long a profitable state lasts at a given latency.

    A profitable run starts at its first profitable sample and ends at the first
    unprofitable sample after it. A run that reaches the last sample is censored
    and excluded from the median. The median is the upper median of uncensored runs.
    """
    times = sorted(set(times_ms))
    flags: list[bool] = []
    for t in times:
        try:
            q = priced_with_latency(cycle, amount, markets, constraints, history,
                                    t0_ms=t, latency_ms=latency_ms, max_age_ms=max_age_ms)
            flags.append(q.quote.net_profit > 0)
        except ValueError:
            flags.append(False)

    runs: list[int] = []
    censored = 0
    i = 0
    while i < len(times):
        if not flags[i]:
            i += 1
            continue
        start = times[i]
        j = i
        while j < len(times) and flags[j]:
            j += 1
        if j < len(times):
            runs.append(times[j] - start)
        else:
            censored += 1
        i = j

    total = len(times)
    profitable = sum(flags)
    fraction = Decimal(profitable) / Decimal(total) if total else ZERO
    median = None
    if runs:
        ordered = sorted(runs)
        median = ordered[len(ordered) // 2]
    return PersistenceReport(total, profitable, fraction, tuple(runs), censored, median)
