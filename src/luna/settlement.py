"""Paper settlement of one accepted cycle: reserve, fill, settle, record.

Paper only. Moves balances in SQLite and records state. Sends nothing to any exchange.
Outcome per cycle:
- insufficient balance or reservation conflict -> REJECTED (nothing moved)
- settlement that does not close to the accounting asset -> NEEDS_RECONCILIATION (reservation released)
- otherwise COMPLETED, with the net amount recorded in the realized P&L ledger
"""
from __future__ import annotations

import sqlite3
from contextlib import closing, contextmanager
from dataclasses import dataclass
from pathlib import Path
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


@contextmanager
def _settlement_transaction(portfolio, cycles, ledger):
    # SQLite's super-journal provides atomic commit across attached files in rollback mode.
    stores = (
        (portfolio.database_path, {"balances", "reservations", "reservation_batches",
                                   "reservation_items", "paper_settlements"}),
        (cycles.database_path, {"paper_cycles", "paper_cycle_events"}),
        (ledger.database_path, {"realized_pnl"}),
    )
    expected = {}
    for filename, tables in stores:
        expected.setdefault(Path(filename).resolve(strict=True), set()).update(tables)

    with closing(sqlite3.connect(next(iter(expected)), timeout=10, isolation_level=None)) as db:
        db.execute("PRAGMA foreign_keys = ON")
        schemas = ["main"]
        for index, filename in enumerate(list(expected)[1:], 1):
            schema = f"settlement_{index}"
            db.execute(f"ATTACH DATABASE ? AS {schema}", (str(filename),))
            schemas.append(schema)
        known_tables = set().union(*expected.values())
        with db:
            db.execute("BEGIN IMMEDIATE")
            for schema, tables in zip(schemas, expected.values(), strict=True):
                existing = {row[0] for row in db.execute(
                    f"SELECT name FROM {schema}.sqlite_master WHERE type='table'"
                )}
                if existing & known_tables != tables:
                    raise ValueError("paper settlement tables do not match their configured stores")
                mode = db.execute(f"PRAGMA {schema}.journal_mode").fetchone()[0]
                sync = db.execute(f"PRAGMA {schema}.synchronous").fetchone()[0]
                if mode not in {"delete", "truncate", "persist"} or sync < 2:
                    raise ValueError("paper settlement requires rollback journaling and FULL synchronous")
            yield db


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
    with _settlement_transaction(portfolio, cycles, ledger) as db:
        snap = cycles.create(cycle_id, batch_id, route_id, db=db)
        if snap.state in (CycleState.COMPLETED, CycleState.REJECTED, CycleState.NEEDS_RECONCILIATION,
                          CycleState.CANCELLED, CycleState.RELEASED):
            return SettlementOutcome(cycle_id, snap.state, None, "ALREADY_TERMINAL")

        if snap.state is not CycleState.CREATED:
            cycles.transition(cycle_id, "legacy-reconcile", CycleState.NEEDS_RECONCILIATION,
                              expected_version=snap.version, details={"reason": "LEGACY_INCOMPLETE"}, db=db)
            return SettlementOutcome(cycle_id, CycleState.NEEDS_RECONCILIATION, None, "LEGACY_INCOMPLETE")

        try:
            portfolio.reserve_many(batch_id, {accounting_asset: initial_amount}, db=db)
        except (InsufficientAvailableBalance, ReservationConflict) as exc:
            cycles.transition(cycle_id, "reject", CycleState.REJECTED, expected_version=snap.version,
                              details={"reason": type(exc).__name__}, db=db)
            return SettlementOutcome(cycle_id, CycleState.REJECTED, None, type(exc).__name__)

        v = snap.version
        v = cycles.transition(cycle_id, "reserved", CycleState.RESERVED, expected_version=v, db=db).version
        v = cycles.transition(cycle_id, "running", CycleState.RUNNING, expected_version=v, db=db).version
        v = cycles.transition(cycle_id, "filled", CycleState.FILLED, expected_version=v, db=db).version

        net = final_amount - initial_amount
        deltas = {accounting_asset: net}
        pnl = classify_realized_pnl(deltas, accounting_asset)
        if pnl.status is not PnlStatus.REALIZED:
            portfolio.release_many(batch_id, db=db)
            cycles.transition(cycle_id, "reconcile", CycleState.NEEDS_RECONCILIATION, expected_version=v,
                              details={"reason": pnl.reason}, db=db)
            return SettlementOutcome(cycle_id, CycleState.NEEDS_RECONCILIATION, None, pnl.reason)

        portfolio.settle_many(batch_id, settlement_id, deltas, db=db)
        ledger.record(settlement_id, utc_day, accounting_asset, pnl.realized_pnl, db=db)
        cycles.transition(cycle_id, "complete", CycleState.COMPLETED, expected_version=v,
                          details={"net_profit": str(net)}, db=db)
        return SettlementOutcome(cycle_id, CycleState.COMPLETED, net, "SETTLED")
