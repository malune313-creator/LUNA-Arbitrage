"""Periodic public refresh of the /v2/options rules snapshot. Read-only, paper-only, fail safe.

* One GET to the fixed public URL, no credentials, no request body.
* Stores the snapshot in the state directory and reports what changed since the previous stored one.
  The previous snapshot is reloaded at startup, so the diff survives a restart. A corrupt stored file
  is not used as a baseline; the diff is then reported as unavailable.
* Never raises into the caller. A failure is reported in the summary and changes nothing else.
* Changes no rule and no market. The rules gate still reads only operator-verified rules.
"""
from __future__ import annotations

import json
from decimal import Decimal
from pathlib import Path
from typing import Callable
from urllib.request import Request, urlopen

from luna.mvp.exchange_snapshot import (
    RulesSnapshot,
    SnapshotError,
    diff_snapshots,
    fee_mismatches,
    load_snapshot,
    parse_rules_snapshot,
    save_snapshot,
)

OPTIONS_URL = "https://apiv2.nobitex.ir/v2/options"
DEFAULT_INTERVAL_MS = 6 * 3600 * 1000
DEFAULT_TIMEOUT_S = 10.0
SNAPSHOT_FILE = "options_snapshot.json"


class OptionsRefresher:
    def __init__(self, state_dir: Path, *, clock_ms: Callable[[], int], taker_irt: Decimal, taker_usdt: Decimal,
                 opener: Callable = urlopen, interval_ms: int = DEFAULT_INTERVAL_MS,
                 timeout_s: float = DEFAULT_TIMEOUT_S) -> None:
        self._path = Path(state_dir) / SNAPSHOT_FILE
        self._clock_ms = clock_ms
        self._taker_irt = taker_irt
        self._taker_usdt = taker_usdt
        self._opener = opener
        self._interval_ms = interval_ms
        self._timeout_s = timeout_s
        self._previous: RulesSnapshot | None = self._load_previous()
        self._last_attempt_ms: int | None = None
        self.last_summary: dict | None = None

    def _load_previous(self) -> RulesSnapshot | None:
        try:
            return load_snapshot(self._path)
        except SnapshotError:
            return None

    def due(self, now_ms: int) -> bool:
        return self._last_attempt_ms is None or now_ms - self._last_attempt_ms >= self._interval_ms

    def refresh_if_due(self) -> dict | None:
        """Return a summary when a refresh was attempted, otherwise None. Never raises."""
        now = self._clock_ms()
        if not self.due(now):
            return None
        self._last_attempt_ms = now
        try:
            summary = self._refresh(now)
        except Exception as exc:  # any failure is reported, never propagated
            summary = {"ok": False, "fetched_at_ms": now, "error": type(exc).__name__}
        self.last_summary = summary
        return summary

    def _refresh(self, now: int) -> dict:
        request = Request(OPTIONS_URL, method="GET", headers={"Accept": "application/json"})
        with self._opener(request, timeout=self._timeout_s) as response:
            body = response.read()
        snapshot = parse_rules_snapshot(json.loads(body.decode("utf-8")), endpoint=OPTIONS_URL, fetched_at_ms=now)
        diff = diff_snapshots(self._previous, snapshot) if self._previous is not None else None
        save_snapshot(snapshot, self._path)
        self._previous = snapshot
        return {
            "ok": True,
            "fetched_at_ms": now,
            "content_sha256": snapshot.content_sha256,
            "markets": len(snapshot.markets),
            "diff_since_previous": diff,
            "fee_mismatches": fee_mismatches(snapshot, taker_irt=self._taker_irt, taker_usdt=self._taker_usdt),
        }
