"""SQLite-backed paper ledger with atomic single- and multi-asset reservations."""
from __future__ import annotations

import sqlite3
import json
from contextlib import contextmanager
from decimal import Decimal
from pathlib import Path
from typing import Mapping

from luna.risk import RiskDecision, RiskPolicy, evaluate_reservation_risk


class ReservationConflict(RuntimeError):
    pass


class InsufficientAvailableBalance(RuntimeError):
    pass


class RiskAdmissionRejected(RuntimeError):
    pass


class RiskAdmissionHold(RuntimeError):
    pass


class PaperPortfolio:
    """Durable local paper ledger; never connects to exchange balances."""

    def __init__(self, database_path: str | Path):
        self.database_path = str(database_path)
        with self._connect() as db:
            db.execute("CREATE TABLE IF NOT EXISTS balances (asset TEXT PRIMARY KEY, amount TEXT NOT NULL)")
            db.execute("CREATE TABLE IF NOT EXISTS reservations (reservation_id TEXT PRIMARY KEY, asset TEXT NOT NULL, amount TEXT NOT NULL, state TEXT NOT NULL CHECK(state IN ('ACTIVE','RELEASED')))")
            db.execute("CREATE TABLE IF NOT EXISTS reservation_batches (batch_id TEXT PRIMARY KEY, state TEXT NOT NULL CHECK(state IN ('ACTIVE','RELEASED')))")
            db.execute("""CREATE TABLE IF NOT EXISTS reservation_items (
                batch_id TEXT NOT NULL REFERENCES reservation_batches(batch_id),
                asset TEXT NOT NULL,
                amount TEXT NOT NULL,
                PRIMARY KEY(batch_id, asset)
            )""")
            db.execute("""CREATE TABLE IF NOT EXISTS paper_settlements (
                settlement_id TEXT PRIMARY KEY,
                batch_id TEXT NOT NULL UNIQUE,
                entries_json TEXT NOT NULL
            )""")

    @contextmanager
    def _connect(self):
        db = sqlite3.connect(self.database_path, timeout=10, isolation_level=None)
        try:
            db.execute("PRAGMA foreign_keys = ON")
            yield db
        finally:
            db.close()

    @staticmethod
    def _validate(asset: str, amount: Decimal) -> None:
        if not asset or not amount.is_finite() or amount <= 0:
            raise ValueError("asset and finite positive amount are required")

    @staticmethod
    def _active_reserved(db: sqlite3.Connection, asset: str) -> Decimal:
        singles = db.execute(
            "SELECT amount FROM reservations WHERE asset=? AND state='ACTIVE'", (asset,)
        ).fetchall()
        batches = db.execute(
            """SELECT i.amount FROM reservation_items i
               JOIN reservation_batches b ON b.batch_id=i.batch_id
               WHERE i.asset=? AND b.state='ACTIVE'""", (asset,)
        ).fetchall()
        return sum((Decimal(row[0]) for row in singles + batches), Decimal("0"))

    def set_balance(self, asset: str, amount: Decimal) -> None:
        if not asset or not amount.is_finite() or amount < 0:
            raise ValueError("asset and finite non-negative balance are required")
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            if amount < self._active_reserved(db, asset):
                db.rollback()
                raise InsufficientAvailableBalance("new balance is below active reservations")
            db.execute(
                "INSERT INTO balances(asset,amount) VALUES(?,?) "
                "ON CONFLICT(asset) DO UPDATE SET amount=excluded.amount",
                (asset, str(amount)),
            )
            db.commit()

    def reserve(self, reservation_id: str, asset: str, amount: Decimal) -> None:
        self._validate(asset, amount)
        if not reservation_id:
            raise ValueError("reservation_id is required")
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            existing = db.execute(
                "SELECT asset,amount,state FROM reservations WHERE reservation_id=?",
                (reservation_id,),
            ).fetchone()
            if existing:
                db.rollback()
                if existing == (asset, str(amount), "ACTIVE"):
                    return
                raise ReservationConflict(
                    "reservation id already exists with different or closed state"
                )
            row = db.execute("SELECT amount FROM balances WHERE asset=?", (asset,)).fetchone()
            if row is None or amount > Decimal(row[0]) - self._active_reserved(db, asset):
                db.rollback()
                raise InsufficientAvailableBalance("insufficient unreserved paper balance")
            db.execute(
                "INSERT INTO reservations VALUES(?,?,?,'ACTIVE')",
                (reservation_id, asset, str(amount)),
            )
            db.commit()

    def reserve_many(self, batch_id: str, amounts: Mapping[str, Decimal]) -> None:
        """Atomically reserve all requested assets or reserve none.

        Repeating an identical active batch is idempotent. A released batch ID
        or a reused ID with a different asset/amount set is rejected.
        """
        if not batch_id:
            raise ValueError("batch_id is required")
        if not amounts:
            raise ValueError("at least one asset reservation is required")
        normalized = dict(sorted(amounts.items()))
        for asset, amount in normalized.items():
            self._validate(asset, amount)
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            existing = db.execute(
                "SELECT state FROM reservation_batches WHERE batch_id=?", (batch_id,)
            ).fetchone()
            if existing:
                rows = db.execute(
                    "SELECT asset,amount FROM reservation_items WHERE batch_id=? ORDER BY asset",
                    (batch_id,),
                ).fetchall()
                expected = [(asset, str(amount)) for asset, amount in normalized.items()]
                db.rollback()
                if existing[0] == "ACTIVE" and rows == expected:
                    return
                raise ReservationConflict(
                    "batch id already exists with different payload or closed state"
                )

            # Validate every asset before inserting any reservation row.
            for asset, amount in normalized.items():
                row = db.execute(
                    "SELECT amount FROM balances WHERE asset=?", (asset,)
                ).fetchone()
                if row is None or amount > Decimal(row[0]) - self._active_reserved(db, asset):
                    db.rollback()
                    raise InsufficientAvailableBalance(
                        f"insufficient unreserved paper balance: {asset}"
                    )

            db.execute(
                "INSERT INTO reservation_batches(batch_id,state) VALUES(?,'ACTIVE')",
                (batch_id,),
            )
            db.executemany(
                "INSERT INTO reservation_items(batch_id,asset,amount) VALUES(?,?,?)",
                [(batch_id, asset, str(amount)) for asset, amount in normalized.items()],
            )
            db.commit()

    def reserve_many_with_risk(
        self, batch_id: str, amounts: Mapping[str, Decimal], policy: RiskPolicy
    ) -> None:
        """Check risk and reserve the whole batch in the same SQLite write lock."""
        if not batch_id:
            raise ValueError("batch_id is required")
        if not amounts:
            raise ValueError("at least one asset reservation is required")
        normalized = dict(sorted(amounts.items()))
        for asset, amount in normalized.items():
            self._validate(asset, amount)
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            existing = db.execute(
                "SELECT state FROM reservation_batches WHERE batch_id=?", (batch_id,)
            ).fetchone()
            if existing:
                rows = db.execute(
                    "SELECT asset,amount FROM reservation_items WHERE batch_id=? ORDER BY asset",
                    (batch_id,),
                ).fetchall()
                expected = [(asset, str(amount)) for asset, amount in normalized.items()]
                db.rollback()
                if existing[0] == "ACTIVE" and rows == expected:
                    return
                raise ReservationConflict(
                    "batch id already exists with different payload or closed state"
                )

            assets = [row[0] for row in db.execute("SELECT asset FROM balances").fetchall()]
            current = {asset: self._active_reserved(db, asset) for asset in assets}
            active_cycles = db.execute(
                "SELECT COUNT(*) FROM reservation_batches WHERE state='ACTIVE'"
            ).fetchone()[0]
            result = evaluate_reservation_risk(normalized, current, active_cycles, policy)
            if result.decision is RiskDecision.HOLD:
                db.rollback()
                raise RiskAdmissionHold(";".join(result.reason_codes))
            if result.decision is RiskDecision.REJECT:
                db.rollback()
                raise RiskAdmissionRejected(";".join(result.reason_codes))

            for asset, amount in normalized.items():
                row = db.execute(
                    "SELECT amount FROM balances WHERE asset=?", (asset,)
                ).fetchone()
                if row is None or amount > Decimal(row[0]) - self._active_reserved(db, asset):
                    db.rollback()
                    raise InsufficientAvailableBalance(
                        f"insufficient unreserved paper balance: {asset}"
                    )
            db.execute(
                "INSERT INTO reservation_batches(batch_id,state) VALUES(?,'ACTIVE')",
                (batch_id,),
            )
            db.executemany(
                "INSERT INTO reservation_items(batch_id,asset,amount) VALUES(?,?,?)",
                [(batch_id, asset, str(amount)) for asset, amount in normalized.items()],
            )
            db.commit()


    def settle_many(self, batch_id: str, settlement_id: str, deltas: Mapping[str, Decimal]) -> None:
        """Atomically apply signed paper balance deltas and close a reservation batch."""
        if not batch_id or not settlement_id or not deltas:
            raise ValueError("batch_id, settlement_id and non-empty deltas are required")
        normalized = dict(sorted(deltas.items()))
        for asset, delta in normalized.items():
            if not asset or not delta.is_finite():
                raise ValueError("settlement deltas require asset names and finite Decimal values")
        payload = json.dumps({asset: str(delta) for asset, delta in normalized.items()},
                             sort_keys=True, separators=(",", ":"))
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            prior_id = db.execute(
                "SELECT batch_id,entries_json FROM paper_settlements WHERE settlement_id=?",
                (settlement_id,),
            ).fetchone()
            prior_batch = db.execute(
                "SELECT settlement_id,entries_json FROM paper_settlements WHERE batch_id=?",
                (batch_id,),
            ).fetchone()
            if prior_id or prior_batch:
                db.rollback()
                if prior_id == (batch_id, payload) and prior_batch == (settlement_id, payload):
                    return
                raise ReservationConflict("settlement ID or batch already used with another payload")
            batch = db.execute(
                "SELECT state FROM reservation_batches WHERE batch_id=?", (batch_id,)
            ).fetchone()
            if batch is None:
                db.rollback()
                raise KeyError(batch_id)
            if batch[0] != "ACTIVE":
                db.rollback()
                raise ReservationConflict("only an active reservation batch can be settled")
            own_rows = db.execute(
                "SELECT asset,amount FROM reservation_items WHERE batch_id=?", (batch_id,)
            ).fetchall()
            own = {asset: Decimal(amount) for asset, amount in own_rows}
            for asset, delta in normalized.items():
                row = db.execute("SELECT amount FROM balances WHERE asset=?", (asset,)).fetchone()
                if row is None:
                    db.rollback()
                    raise InsufficientAvailableBalance(f"missing paper balance for settlement asset: {asset}")
                other_reserved = self._active_reserved(db, asset) - own.get(asset, Decimal("0"))
                if Decimal(row[0]) + delta < other_reserved:
                    db.rollback()
                    raise InsufficientAvailableBalance(
                        f"settlement would impair other active reservations: {asset}"
                    )
            for asset, delta in normalized.items():
                row = db.execute("SELECT amount FROM balances WHERE asset=?", (asset,)).fetchone()
                db.execute("UPDATE balances SET amount=? WHERE asset=?",
                           (str(Decimal(row[0]) + delta), asset))
            db.execute("INSERT INTO paper_settlements VALUES(?,?,?)",
                       (settlement_id, batch_id, payload))
            db.execute("UPDATE reservation_batches SET state='RELEASED' WHERE batch_id=?",
                       (batch_id,))
            db.commit()

    def release(self, reservation_id: str) -> None:
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute(
                "SELECT state FROM reservations WHERE reservation_id=?", (reservation_id,)
            ).fetchone()
            if row is None:
                db.rollback()
                raise KeyError(reservation_id)
            if row[0] == "RELEASED":
                db.commit()
                return
            db.execute(
                "UPDATE reservations SET state='RELEASED' WHERE reservation_id=?",
                (reservation_id,),
            )
            db.commit()

    def release_many(self, batch_id: str) -> None:
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute(
                "SELECT state FROM reservation_batches WHERE batch_id=?", (batch_id,)
            ).fetchone()
            if row is None:
                db.rollback()
                raise KeyError(batch_id)
            if row[0] == "RELEASED":
                db.commit()
                return
            db.execute(
                "UPDATE reservation_batches SET state='RELEASED' WHERE batch_id=?",
                (batch_id,),
            )
            db.commit()

    def available_balance(self, asset: str) -> Decimal:
        with self._connect() as db:
            row = db.execute("SELECT amount FROM balances WHERE asset=?", (asset,)).fetchone()
            if row is None:
                return Decimal("0")
            return Decimal(row[0]) - self._active_reserved(db, asset)
