"""Offline paper-trading session: admit, price, decide and report per origin.

Paper only. No orders, no credentials. Every decision carries a reason code.
Profit is grouped by origin anchor so IRT and USDT are never mixed.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from typing import Mapping, Sequence

from luna.cycle_pricing import CycleQuote, MarketSpec
from luna.cycles import ArbitrageCycle
from luna.liquidity import LiquidityPolicy, validate_liquidity
from luna.market_constraints import MarketConstraints
from luna.market_data_validation import BookFreshnessPolicy, validate_book_freshness
from luna.orderbook import OrderBook
from luna.stepped_pricing import price_cycle_stepped
from luna.leg_depth import leg_depth_ratios, thin_legs
from luna.risk_controls import cycle_loss_breached


@dataclass(frozen=True, slots=True)
class Decision:
    route_id: str
    origin: str
    accepted: bool
    reason: str
    quote: CycleQuote | None = None
    residuals: Mapping[str, Decimal] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class OriginSummary:
    origin: str
    candidates: int
    accepted: int
    net_profit: Decimal
    mean_roi: Decimal | None
    best_roi: Decimal | None


@dataclass(frozen=True, slots=True)
class PaperReport:
    decisions: tuple[Decision, ...]
    by_origin: tuple[OriginSummary, ...]
    reject_reasons: Mapping[str, int]
    residuals: Mapping[str, Decimal]

    def to_markdown(self) -> str:
        lines = [
            "| Origin | Candidates | Accepted | Net P&L | Mean ROI | Best ROI |",
            "|---|---|---|---|---|---|",
        ]
        for s in self.by_origin:
            mean = "-" if s.mean_roi is None else f"{(s.mean_roi * 100):.4f}%"
            best = "-" if s.best_roi is None else f"{(s.best_roi * 100):.4f}%"
            lines.append(f"| {s.origin} | {s.candidates} | {s.accepted} | {s.net_profit} | {mean} | {best} |")
        lines.append("")
        lines.append("Reject reasons: " + ", ".join(f"{k}={v}" for k, v in sorted(self.reject_reasons.items())) if self.reject_reasons else "Reject reasons: none")
        lines.append("Residual inventory (not profit): " + (", ".join(f"{k}={v}" for k, v in sorted(self.residuals.items())) or "none"))
        lines.append("Simulated, fee assumption UNVERIFIED unless configured from an official source.")
        return "\n".join(lines)


def run_paper_session(
    cycles: Sequence[ArbitrageCycle],
    markets: Mapping[str, MarketSpec],
    books: Mapping[str, OrderBook],
    constraints: Mapping[str, MarketConstraints],
    *,
    initial_amounts: Mapping[str, Decimal],
    freshness_policy: BookFreshnessPolicy,
    liquidity_policy: LiquidityPolicy,
    now_ms: int,
    controls=None,
    min_leg_depth_ratio: Decimal | None = None,
    execution_check=None,
    feed_gate=None,
    ungated: bool = False,
) -> PaperReport:
    """execution_check(cycle, amount) -> reject reason string, or None to accept.
    Opt-in: when None, behavior is unchanged.

    feed_gate (S4): a MarketFeedGate fed with every snapshot. Required unless
    ungated=True is passed explicitly (opt-out, for synthetic tests only).

    controls (R-1): RunControls with the kill switch, halts, loss limits and audit. Required
    unless ungated=True (same explicit opt-out). Losing candidates beyond the cycle-loss ratio
    are denied with CYCLE_LOSS_LIMIT; other losing candidates stay UNPROFITABLE.
    """
    if feed_gate is None and not ungated:
        raise ValueError("run_paper_session requires a MarketFeedGate; pass ungated=True to opt out explicitly")
    if controls is None and not ungated:
        raise ValueError("run_paper_session requires RunControls; pass ungated=True to opt out explicitly")
    gate_rejected: dict[str, str] = {}
    if feed_gate is not None:
        markets, books, gate_report = feed_gate.admit(markets, books, now_ms)
        gate_rejected = dict(gate_report.rejected)
    decisions: list[Decision] = []
    residual_totals: dict[str, Decimal] = {}

    for cycle in cycles:
        origin = cycle.origin
        amount = initial_amounts.get(origin)
        if amount is None:
            decisions.append(Decision(cycle.route_id, origin, False, "NO_INITIAL_AMOUNT"))
            continue
        required = {e.market for e in cycle.edges}
        blocked = sorted(m for m in required if m in gate_rejected)
        if blocked:
            decisions.append(Decision(cycle.route_id, origin, False, f"GATE:{gate_rejected[blocked[0]]}"))
            continue
        if not required <= books.keys() or not required <= constraints.keys():
            decisions.append(Decision(cycle.route_id, origin, False, "MISSING_BOOK_OR_CONSTRAINTS"))
            continue
        cycle_books = {m: books[m] for m in sorted(required)}
        fresh = validate_book_freshness(cycle_books, freshness_policy, now_ms=now_ms)
        if not fresh.accepted:
            decisions.append(Decision(cycle.route_id, origin, False, "STALE_OR_SKEWED"))
            continue
        liq = validate_liquidity(cycle_books, liquidity_policy)
        if not liq.accepted:
            decisions.append(Decision(cycle.route_id, origin, False, "ILLIQUID"))
            continue
        try:
            stepped = price_cycle_stepped(cycle, amount, markets, cycle_books, constraints)
        except ValueError as exc:
            decisions.append(Decision(cycle.route_id, origin, False, _reason(str(exc))))
            continue
        for asset, qty in stepped.residuals.items():
            residual_totals[asset] = residual_totals.get(asset, Decimal("0")) + qty
        if stepped.quote.net_profit <= 0:
            if controls is not None and cycle_loss_breached(stepped.quote.net_profit, amount, controls.config):
                reason = "CYCLE_LOSS_LIMIT"
            else:
                reason = "UNPROFITABLE"
            decisions.append(Decision(cycle.route_id, origin, False, reason, stepped.quote, stepped.residuals))
            continue
        if min_leg_depth_ratio is not None:
            ratios = leg_depth_ratios(stepped.quote, markets, cycle_books)
            if thin_legs(ratios, min_leg_depth_ratio):
                decisions.append(Decision(cycle.route_id, origin, False, "THIN_LEG_DEPTH", stepped.quote, stepped.residuals))
                continue
        if execution_check is not None:
            exec_reason = execution_check(cycle, amount)
            if exec_reason is not None:
                decisions.append(Decision(cycle.route_id, origin, False, exec_reason, stepped.quote, stepped.residuals))
                continue
        if controls is not None:
            gate = controls.gate(cycle.route_id, allocated_capital=amount, net_profit=stepped.quote.net_profit)
            if not gate.allowed:
                decisions.append(Decision(cycle.route_id, origin, False, gate.rule, stepped.quote, stepped.residuals))
                continue
        decisions.append(Decision(cycle.route_id, origin, True, "ACCEPTED", stepped.quote, stepped.residuals))

    reject_reasons: dict[str, int] = {}
    for d in decisions:
        if not d.accepted:
            reject_reasons[d.reason] = reject_reasons.get(d.reason, 0) + 1

    summaries = []
    for origin in sorted({d.origin for d in decisions}):
        group = [d for d in decisions if d.origin == origin]
        acc = [d for d in group if d.accepted and d.quote is not None]
        rois = [d.quote.roi for d in acc]
        summaries.append(OriginSummary(
            origin=origin,
            candidates=len(group),
            accepted=len(acc),
            net_profit=sum((d.quote.net_profit for d in acc), Decimal("0")),
            mean_roi=(sum(rois, Decimal("0")) / len(rois)) if rois else None,
            best_roi=max(rois) if rois else None,
        ))
    return PaperReport(tuple(decisions), tuple(summaries), reject_reasons, dict(sorted(residual_totals.items())))


def _reason(message: str) -> str:
    text = message.lower()
    if "depth" in text:
        return "INSUFFICIENT_DEPTH"
    if "minimum" in text or "notional" in text:
        return "BELOW_MINIMUM"
    if "not valid" in text:
        return "INVALID_BOOK"
    if "direction" in text:
        return "DIRECTION_MISMATCH"
    if "non-positive" in text:
        return "NON_POSITIVE_OUTPUT"
    return "PRICING_REJECTED"
