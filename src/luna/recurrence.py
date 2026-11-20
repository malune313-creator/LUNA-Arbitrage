"""Gate for re-using a route after it completed, on fresh evidence only.

A completed route may be evaluated again, but recurrence is not a shortcut:
the full pipeline (freshness, liquidity, pricing, risk controls) still runs on
the new evaluation. This module only decides whether a re-evaluation is
allowed to start at all.

Denied when: the route is unreconciled, the snapshot is the same one that
completed the route (no new evidence), the cooldown has not elapsed, or the
per-route repeat limit is reached.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from luna.opportunities import OpportunityAdmission


@dataclass(frozen=True, slots=True)
class RecurrencePolicy:
    max_repeats_per_route: int
    cooldown_ms: int

    def __post_init__(self) -> None:
        if self.max_repeats_per_route < 1:
            raise ValueError("max_repeats_per_route must be >= 1")
        if self.cooldown_ms < 0:
            raise ValueError("cooldown_ms must be non-negative")


@dataclass(slots=True)
class _RouteHistory:
    completions: int = 0
    last_snapshot: str | None = None
    last_completed_ms: int | None = None


@dataclass(slots=True)
class RecurrenceTracker:
    policy: RecurrencePolicy
    _history: dict[str, _RouteHistory] = field(default_factory=dict)

    def record_completion(self, route_id: str, snapshot_fingerprint: str, completed_ms: int) -> None:
        if not route_id or not snapshot_fingerprint:
            raise ValueError("route_id and snapshot_fingerprint are required")
        h = self._history.setdefault(route_id, _RouteHistory())
        h.completions += 1
        h.last_snapshot = snapshot_fingerprint
        h.last_completed_ms = completed_ms

    def may_reevaluate(
        self,
        route_id: str,
        snapshot_fingerprint: str,
        now_ms: int,
        admission: OpportunityAdmission,
    ) -> tuple[bool, str]:
        if not route_id or not snapshot_fingerprint:
            return False, "IDENTITY_MISSING"
        if route_id in admission._unreconciled_routes:  # noqa: SLF001 - shared gate state
            return False, "ROUTE_UNRECONCILED"
        h = self._history.get(route_id)
        if h is None:
            return True, "FIRST_EVALUATION"
        if h.completions >= self.policy.max_repeats_per_route:
            return False, "REPEAT_LIMIT_REACHED"
        if snapshot_fingerprint == h.last_snapshot:
            return False, "SAME_SNAPSHOT_NO_NEW_EVIDENCE"
        if h.last_completed_ms is not None and now_ms - h.last_completed_ms < self.policy.cooldown_ms:
            return False, "COOLDOWN"
        return True, "NEW_EVIDENCE"
