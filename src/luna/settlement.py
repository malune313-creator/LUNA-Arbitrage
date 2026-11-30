"""Paper settlement of one accepted cycle: reserve, fill, settle, record.

Paper only. Moves balances in SQLite and records state. Sends nothing to any exchange.
Outcome per cycle:
- insufficient balance or reservation conflict -> REJECTED (nothing moved)
- settlement that does not close to the accounting asset -> NEEDS_RECONCILIATION (reservation released)
- otherwise COMPLETED, with the net amount recorded in the realized P&L ledger
"""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from luna.accounting import PnlStatus, classify_realized_pnl
from luna.controls import PnlLedger
from luna.cycle_state import CycleState, PaperCycleStore
from luna.portfolio import InsufficientAvailableBalance, PaperPortfolio, ReservationConflict


@dataclass(frozen=True, slots=True)
class SettlementOutcome:
    cycle_id: str
    state: CycleState
    net_profit: Decimal | None
    reason: str


def settle_paper_cycle(
    *,
    cycle_id: str,
    route_id: str,
    accounting_asset: str,
    initial_amount: Decimal,
    final_amount: Decimal,
    utc_day: str,
    portfolio: PaperPortfolio,
    cycles: PaperCycleStore,
    ledger: PnlLedger,
) -> SettlementOutcome:
    if not (initial_amount.is_finite() and final_amount.is_finite() and initial_amount > 0):
        raise ValueError("amounts must be finite and initial_amount positive")
    batch_id = f"batch:{cycle_id}"
    settlement_id = f"settle:{cycle_id}"
    snap = cycles.create(cycle_id, batch_id, route_id)
    if snap.state in (CycleState.COMPLETED, CycleState.REJECTED, CycleState.NEEDS_RECONCILIATION):
        return SettlementOutcome(cycle_id, snap.state, None, "ALREADY_TERMINAL")

    try:
        portfolio.reserve_many(batch_id, {accounting_asset: initial_amount})
    except (InsufficientAvailableBalance, ReservationConflict) as exc:
        cycles.transition(cycle_id, "reject", CycleState.REJECTED, expected_version=snap.version,
                          details={"reason": type(exc).__name__})
        return SettlementOutcome(cycle_id, CycleState.REJECTED, None, type(exc).__name__)

    v = snap.version
    v = cycles.transition(cycle_id, "reserved", CycleState.RESERVED, expected_version=v).version
    v = cycles.transition(cycle_id, "running", CycleState.RUNNING, expected_version=v).version
    v = cycles.transition(cycle_id, "filled", CycleState.FILLED, expected_version=v).version

    net = final_amount - initial_amount
    deltas = {accounting_asset: net}
    pnl = classify_realized_pnl(deltas, accounting_asset)
    if pnl.status is not PnlStatus.REALIZED:
        portfolio.release_many(batch_id)
        cycles.transition(cycle_id, "reconcile", CycleState.NEEDS_RECONCILIATION, expected_version=v,
                          details={"reason": pnl.reason})
        return SettlementOutcome(cycle_id, CycleState.NEEDS_RECONCILIATION, None, pnl.reason)

    portfolio.settle_many(batch_id, settlement_id, deltas)
    ledger.record(settlement_id, utc_day, accounting_asset, pnl.realized_pnl)
    cycles.transition(cycle_id, "complete", CycleState.COMPLETED, expected_version=v,
                      details={"net_profit": str(net)})
    return SettlementOutcome(cycle_id, CycleState.COMPLETED, net, "SETTLED")
