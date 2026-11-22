"""Enforced paper-mode risk controls: kill switch, halts, loss limits, audit.

Deny by default. Any missing input or invalid limit fails closed. Halts are
persisted and resume only through an explicit manual reset. Paper only: a
halt blocks new paper decisions; it never sends an order.
"""
from __future__ import annotations

import json
import os
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any, Mapping


class ControlConfigError(ValueError):
    pass


@dataclass(frozen=True, slots=True)
class ControlConfig:
    max_cycle_loss_ratio: Decimal      # e.g. 0.005 = 0.5% of allocated capital
    max_daily_loss: Decimal            # positive amount in accounting asset
    max_consecutive_failures: int
    kill_switch_path: str

    def __post_init__(self) -> None:
        if not isinstance(self.max_cycle_loss_ratio, Decimal) or not self.max_cycle_loss_ratio.is_finite():
            raise ControlConfigError("max_cycle_loss_ratio must be a finite Decimal")
        if not (Decimal("0") < self.max_cycle_loss_ratio < Decimal("1")):
            raise ControlConfigError("max_cycle_loss_ratio must be in (0, 1)")
        if not isinstance(self.max_daily_loss, Decimal) or not self.max_daily_loss.is_finite() or self.max_daily_loss <= 0:
            raise ControlConfigError("max_daily_loss must be a positive Decimal")
        if not isinstance(self.max_consecutive_failures, int) or self.max_consecutive_failures < 1:
            raise ControlConfigError("max_consecutive_failures must be an integer >= 1")
        if not self.kill_switch_path:
            raise ControlConfigError("kill_switch_path is required")


@dataclass(frozen=True, slots=True)
class ControlDecision:
    allowed: bool
    rule: str
    reason: str


def rotate_if_over(path: Path, max_bytes: int | None) -> None:
    """Keep one previous file (<name>.1) once path reaches max_bytes. None means no cap."""
    if max_bytes is None or not path.exists() or path.stat().st_size < max_bytes:
        return
    os.replace(path, path.with_name(path.name + ".1"))


class AuditLog:
    """Append-only JSON Lines. Never writes secrets; callers pass only decision data.

    max_bytes caps the live file; the previous file is kept as <name>.1 (older rotations are dropped).
    """

    def __init__(self, path: str | Path, *, max_bytes: int | None = None) -> None:
        self._path = Path(path)
        self._max_bytes = max_bytes

    def write(self, cycle_id: str, decision: ControlDecision, inputs: Mapping[str, Any]) -> None:
        record = {
            "ts": datetime.now(timezone.utc).isoformat(),
            "cycle_id": cycle_id,
            "allowed": decision.allowed,
            "rule": decision.rule,
            "reason": decision.reason,
            "inputs": {k: str(v) for k, v in inputs.items()},
        }
        self._path.parent.mkdir(parents=True, exist_ok=True)
        rotate_if_over(self._path, self._max_bytes)
        with self._path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n")
            fh.flush()
            os.fsync(fh.fileno())


class HaltStore:
    """Persistent manual halt, stored in SQLite; resumes only via reset()."""

    def __init__(self, db_path: str | Path) -> None:
        self._db = sqlite3.connect(str(db_path))
        self._db.execute("CREATE TABLE IF NOT EXISTS halt(id INTEGER PRIMARY KEY CHECK(id=1), reason TEXT NOT NULL, at TEXT NOT NULL)")
        self._db.commit()

    def active(self) -> str | None:
        row = self._db.execute("SELECT reason FROM halt WHERE id=1").fetchone()
        return row[0] if row else None

    def halt(self, reason: str) -> None:
        if not reason:
            raise ValueError("halt reason is required")
        self._db.execute("INSERT OR REPLACE INTO halt(id, reason, at) VALUES(1, ?, ?)",
                         (reason, datetime.now(timezone.utc).isoformat()))
        self._db.commit()

    def reset(self, operator: str) -> None:
        if not operator:
            raise ValueError("a named operator is required to reset a halt")
        self._db.execute("DELETE FROM halt WHERE id=1")
        self._db.commit()

    def close(self) -> None:
        self._db.close()


def cycle_loss_breached(net_profit: Decimal, allocated_capital: Decimal, config: "ControlConfig") -> bool:
    """Pure predicate: modeled loss exceeds the per-cycle ratio. Used for losing candidates,
    which are not audited one by one (a snapshot can hold ~10^5 candidates)."""
    return net_profit < 0 and -net_profit > config.max_cycle_loss_ratio * allocated_capital


def decide(
    cycle_id: str,
    *,
    config: ControlConfig,
    halts: HaltStore,
    allocated_capital: Decimal | None,
    net_profit: Decimal | None,
    realized_today: Decimal | None,
    consecutive_failures: int | None,
) -> ControlDecision:
    """Ordered checks. The first failing rule decides. Missing inputs deny."""
    if Path(config.kill_switch_path).exists():
        return ControlDecision(False, "KILL_SWITCH", "kill switch file present")
    active = halts.active()
    if active is not None:
        return ControlDecision(False, "HALTED", f"manual halt active: {active}")
    if realized_today is None:
        return ControlDecision(False, "DAILY_LOSS_UNKNOWN", "daily P&L unavailable")
    if realized_today <= -config.max_daily_loss:
        halts.halt("daily loss limit reached")
        return ControlDecision(False, "DAILY_LOSS_LIMIT", "daily loss limit reached; halted until manual reset")
    if consecutive_failures is None:
        return ControlDecision(False, "FAILURE_COUNT_UNKNOWN", "consecutive failure count unavailable")
    if consecutive_failures >= config.max_consecutive_failures:
        halts.halt("consecutive failure limit reached")
        return ControlDecision(False, "CONSECUTIVE_FAILURES", "consecutive failure limit reached; halted until manual reset")
    if allocated_capital is None or allocated_capital <= 0:
        return ControlDecision(False, "CAPITAL_UNKNOWN", "allocated capital missing or non-positive")
    if net_profit is None:
        return ControlDecision(False, "PROFIT_UNKNOWN", "net profit unavailable")
    if net_profit < 0 and -net_profit > config.max_cycle_loss_ratio * allocated_capital:
        return ControlDecision(False, "CYCLE_LOSS_LIMIT", "modeled cycle loss exceeds ratio limit")
    return ControlDecision(True, "ALLOWED", "all controls passed")
