"""Controls wiring for paper sessions: daily realized P&L, failure streaks, gate and audit.

Paper only. Inputs that cannot be determined are passed as None, and decide()
denies on None (fail-closed). Realized P&L is recorded only from closed cycles
(see accounting.classify_realized_pnl); this module does not settle anything.
"""
from __future__ import annotations

import json
import sqlite3
from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path

from luna.cycle_state import CycleState, PaperCycleStore
from luna.risk_controls import AuditLog, ControlConfig, ControlDecision, HaltStore, decide

FAILURE_STATES = frozenset({CycleState.REJECTED, CycleState.CANCELLED})
UNRESOLVED_STATES = frozenset({
    CycleState.CREATED, CycleState.RESERVED, CycleState.RUNNING, CycleState.PARTIALLY_FILLED,
    CycleState.FILLED, CycleState.NEEDS_RECONCILIATION,
})


class PnlLedger:
    """Realized P&L per UTC day and asset. Idempotent per settlement_id."""

    def __init__(self, db_path: str | Path) -> None:
        self.database_path = str(db_path)
        self._db = sqlite3.connect(self.database_path)
        self._db.execute(
            "CREATE TABLE IF NOT EXISTS realized_pnl("
            "settlement_id TEXT PRIMARY KEY, utc_day TEXT NOT NULL, asset TEXT NOT NULL, amount TEXT NOT NULL)"
        )
        self._db.commit()

    def record(self, settlement_id: str, utc_day: str, asset: str, amount: Decimal, *, db: sqlite3.Connection | None = None) -> None:
        if not settlement_id or not utc_day or not asset:
            raise ValueError("settlement_id, utc_day and asset are required")
        if not amount.is_finite():
            raise ValueError("amount must be finite")
        if db is None:
            with self._db:
                self._db.execute("BEGIN IMMEDIATE")
                self.record(settlement_id, utc_day, asset, amount, db=self._db)
            return
        if not db.in_transaction:
            raise ValueError("the supplied SQLite connection must own an active transaction")
        row = db.execute(
            "SELECT utc_day, asset, amount FROM realized_pnl WHERE settlement_id=?", (settlement_id,)
        ).fetchone()
        new = (utc_day, asset, str(amount))
        if row is not None:
            if tuple(row) == new:
                return
            raise ValueError("settlement_id already recorded with different values")
        db.execute("INSERT INTO realized_pnl VALUES(?,?,?,?)", (settlement_id, *new))

    def realized_on(self, utc_day: str, asset: str) -> Decimal:
        rows = self._db.execute(
            "SELECT amount FROM realized_pnl WHERE utc_day=? AND asset=?", (utc_day, asset)
        ).fetchall()
        return sum((Decimal(r[0]) for r in rows), Decimal("0"))

    def close(self) -> None:
        self._db.close()


def consecutive_failures(store: PaperCycleStore, cycle_ids: Sequence[str]) -> int | None:
    """Trailing streak of REJECTED or CANCELLED cycles, in chronological order.

    Returns None if a trailing cycle is unresolved (in progress or needing
    reconciliation), so the gate denies.
    Realized losses on completed cycles are not counted here; the caller must
    account for them in its own input.
    """
    streak = 0
    for cycle_id in reversed(cycle_ids):
        state = store.get(cycle_id).state
        if state in UNRESOLVED_STATES:
            return None
        if state in FAILURE_STATES:
            streak += 1
            continue
        break
    return streak


@dataclass(frozen=True, slots=True)
class RunControls:
    config: ControlConfig
    halts: HaltStore
    audit: AuditLog
    realized_today: Decimal | None
    consecutive_failures: int | None

    def gate(self, cycle_id: str, *, allocated_capital: Decimal, net_profit: Decimal) -> ControlDecision:
        decision = decide(
            cycle_id,
            config=self.config,
            halts=self.halts,
            allocated_capital=allocated_capital,
            net_profit=net_profit,
            realized_today=self.realized_today,
            consecutive_failures=self.consecutive_failures,
        )
        self.audit.write(cycle_id, decision, {
            "allocated_capital": allocated_capital,
            "net_profit": net_profit,
            "realized_today": self.realized_today,
            "consecutive_failures": self.consecutive_failures,
        })
        return decision


def read_audit(path: str | Path) -> list[dict]:
    p = Path(path)
    if not p.exists():
        return []
    return [json.loads(line) for line in p.read_text(encoding="utf-8").splitlines() if line.strip()]
