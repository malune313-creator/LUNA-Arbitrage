"""SQLite-backed atomic paper portfolio reservations using Decimal text values."""
from __future__ import annotations
import sqlite3
from contextlib import contextmanager
from decimal import Decimal
from pathlib import Path

class ReservationConflict(RuntimeError):
    pass

class InsufficientAvailableBalance(RuntimeError):
    pass

class PaperPortfolio:
    """Durable local paper ledger; never connects to exchange balances."""
    def __init__(self, database_path: str | Path):
        self.database_path = str(database_path)
        with self._connect() as db:
            db.execute("CREATE TABLE IF NOT EXISTS balances (asset TEXT PRIMARY KEY, amount TEXT NOT NULL)")
            db.execute("CREATE TABLE IF NOT EXISTS reservations (reservation_id TEXT PRIMARY KEY, asset TEXT NOT NULL, amount TEXT NOT NULL, state TEXT NOT NULL CHECK(state IN ('ACTIVE','RELEASED')))")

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

    def set_balance(self, asset: str, amount: Decimal) -> None:
        if not asset or not amount.is_finite() or amount < 0:
            raise ValueError("asset and finite non-negative balance are required")
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            rows = db.execute("SELECT amount FROM reservations WHERE asset=? AND state='ACTIVE'", (asset,)).fetchall()
            reserved = sum((Decimal(row[0]) for row in rows), Decimal("0"))
            if amount < reserved:
                db.rollback()
                raise InsufficientAvailableBalance("new balance is below active reservations")
            db.execute("INSERT INTO balances(asset,amount) VALUES(?,?) ON CONFLICT(asset) DO UPDATE SET amount=excluded.amount", (asset, str(amount)))
            db.commit()

    def reserve(self, reservation_id: str, asset: str, amount: Decimal) -> None:
        self._validate(asset, amount)
        if not reservation_id:
            raise ValueError("reservation_id is required")
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            existing = db.execute("SELECT asset,amount,state FROM reservations WHERE reservation_id=?", (reservation_id,)).fetchone()
            if existing:
                db.rollback()
                if existing == (asset, str(amount), "ACTIVE"):
                    return
                raise ReservationConflict("reservation id already exists with different or closed state")
            row = db.execute("SELECT amount FROM balances WHERE asset=?", (asset,)).fetchone()
            if row is None:
                db.rollback()
                raise InsufficientAvailableBalance("asset balance is not configured")
            active = db.execute("SELECT amount FROM reservations WHERE asset=? AND state='ACTIVE'", (asset,)).fetchall()
            available = Decimal(row[0]) - sum((Decimal(item[0]) for item in active), Decimal("0"))
            if amount > available:
                db.rollback()
                raise InsufficientAvailableBalance("insufficient unreserved paper balance")
            db.execute("INSERT INTO reservations VALUES(?,?,?,'ACTIVE')", (reservation_id, asset, str(amount)))
            db.commit()

    def release(self, reservation_id: str) -> None:
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT state FROM reservations WHERE reservation_id=?", (reservation_id,)).fetchone()
            if row is None:
                db.rollback()
                raise KeyError(reservation_id)
            if row[0] == "RELEASED":
                db.commit()
                return
            db.execute("UPDATE reservations SET state='RELEASED' WHERE reservation_id=?", (reservation_id,))
            db.commit()

    def available_balance(self, asset: str) -> Decimal:
        with self._connect() as db:
            row = db.execute("SELECT amount FROM balances WHERE asset=?", (asset,)).fetchone()
            if row is None:
                return Decimal("0")
            active = db.execute("SELECT amount FROM reservations WHERE asset=? AND state='ACTIVE'", (asset,)).fetchall()
            return Decimal(row[0]) - sum((Decimal(item[0]) for item in active), Decimal("0"))
