"""Append-only SQLite event store for deterministic market-data replay."""
import json
import sqlite3
from pathlib import Path
from typing import Any, Dict, Iterable, Optional


SCHEMA_VERSION = 1


class SQLiteEventStore:
    """Persist raw normalized events with optional idempotency keys.

    Payloads are serialized as canonical JSON. Decimal values should be passed
    as strings by adapters; this layer intentionally does not coerce numbers.
    """

    def __init__(self, database_path):
        self.database_path = str(database_path)
        self._memory_connection = None
        if self.database_path == ":memory:":
            # A single persistent connection is required: each new SQLite
            # :memory: connection otherwise creates a different empty database.
            self._memory_connection = sqlite3.connect(":memory:", timeout=10)
        else:
            Path(self.database_path).parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def _connect(self):
        connection = self._memory_connection
        if connection is None:
            connection = sqlite3.connect(self.database_path, timeout=10)
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA busy_timeout = 10000")
        return connection

    def close(self):
        """Close the persistent in-memory connection, if this store owns one."""
        if self._memory_connection is not None:
            self._memory_connection.close()
            self._memory_connection = None

    def _initialize(self):
        with self._connect() as conn:
            conn.execute("PRAGMA journal_mode = WAL")
            conn.execute("""
                CREATE TABLE IF NOT EXISTS schema_metadata (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                )
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS market_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    event_type TEXT NOT NULL,
                    venue TEXT NOT NULL,
                    symbol TEXT NOT NULL,
                    event_timestamp_ms INTEGER NOT NULL,
                    received_timestamp_ms INTEGER NOT NULL,
                    event_key TEXT UNIQUE,
                    payload_json TEXT NOT NULL
                )
            """)
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_market_events_lookup
                ON market_events (venue, symbol, event_timestamp_ms, id)
            """)
            row = conn.execute(
                "SELECT value FROM schema_metadata WHERE key = 'schema_version'"
            ).fetchone()
            if row is None:
                conn.execute(
                    "INSERT INTO schema_metadata(key, value) VALUES('schema_version', ?)",
                    (str(SCHEMA_VERSION),),
                )
            elif int(row[0]) != SCHEMA_VERSION:
                raise RuntimeError(
                    f"unsupported database schema version: {row[0]}"
                )

    @staticmethod
    def _validate_text(value, field):
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"{field} must be a non-empty string")

    def append_event(
        self,
        event_type: str,
        venue: str,
        symbol: str,
        event_timestamp_ms: int,
        received_timestamp_ms: int,
        payload: Dict[str, Any],
        event_key: Optional[str] = None,
    ) -> bool:
        for value, field in (
            (event_type, "event_type"),
            (venue, "venue"),
            (symbol, "symbol"),
        ):
            self._validate_text(value, field)
        for value, field in (
            (event_timestamp_ms, "event_timestamp_ms"),
            (received_timestamp_ms, "received_timestamp_ms"),
        ):
            if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
                raise ValueError(f"{field} must be a positive integer")
        if not isinstance(payload, dict):
            raise ValueError("payload must be a dictionary")
        if event_key is not None:
            self._validate_text(event_key, "event_key")

        try:
            payload_json = json.dumps(
                payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
                allow_nan=False,
            )
        except (TypeError, ValueError) as exc:
            raise ValueError("payload must be JSON-serializable and finite") from exc

        with self._connect() as conn:
            cursor = conn.execute(
                """INSERT OR IGNORE INTO market_events
                (event_type, venue, symbol, event_timestamp_ms,
                 received_timestamp_ms, event_key, payload_json)
                VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (
                    event_type, venue, symbol, event_timestamp_ms,
                    received_timestamp_ms, event_key, payload_json,
                ),
            )
            return cursor.rowcount == 1

    def read_events(
        self,
        venue: str,
        symbol: str,
        start_timestamp_ms: Optional[int] = None,
        end_timestamp_ms: Optional[int] = None,
    ) -> Iterable[Dict[str, Any]]:
        self._validate_text(venue, "venue")
        self._validate_text(symbol, "symbol")
        if start_timestamp_ms is not None and (
            isinstance(start_timestamp_ms, bool)
            or not isinstance(start_timestamp_ms, int)
            or start_timestamp_ms <= 0
        ):
            raise ValueError("start_timestamp_ms must be a positive integer")
        if end_timestamp_ms is not None and (
            isinstance(end_timestamp_ms, bool)
            or not isinstance(end_timestamp_ms, int)
            or end_timestamp_ms <= 0
        ):
            raise ValueError("end_timestamp_ms must be a positive integer")
        if (start_timestamp_ms is not None and end_timestamp_ms is not None
                and start_timestamp_ms > end_timestamp_ms):
            raise ValueError("start timestamp cannot exceed end timestamp")

        clauses = ["venue = ?", "symbol = ?"]
        params = [venue, symbol]
        if start_timestamp_ms is not None:
            clauses.append("event_timestamp_ms >= ?")
            params.append(start_timestamp_ms)
        if end_timestamp_ms is not None:
            clauses.append("event_timestamp_ms <= ?")
            params.append(end_timestamp_ms)
        query = (
            "SELECT id, event_type, venue, symbol, event_timestamp_ms, "
            "received_timestamp_ms, event_key, payload_json "
            "FROM market_events WHERE " + " AND ".join(clauses)
            + " ORDER BY event_timestamp_ms ASC, id ASC"
        )
        with self._connect() as conn:
            rows = conn.execute(query, params).fetchall()
        return [
            {
                "id": row[0], "event_type": row[1], "venue": row[2],
                "symbol": row[3], "event_timestamp_ms": row[4],
                "received_timestamp_ms": row[5], "event_key": row[6],
                "payload": json.loads(row[7]),
            }
            for row in rows
        ]
