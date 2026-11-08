"""Deterministic per-exchange/per-capability P1 -> P2 -> P3 controller.

The controller contains no network code. Adapters report outcomes; this class
selects the next eligible documented path. Instantiate one controller for each
(exchange, capability) pair to guarantee fault isolation.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

from .models import FailureKind, PathSpec, PathState, Transition


@dataclass(frozen=True, slots=True)
class ControllerSnapshot:
    exchange: str
    capability: str
    active_path: str | None
    states: dict[str, PathState]
    p1_success_streak: int
    p1_stable_since: float | None


class PathController:
    def __init__(
        self,
        exchange: str,
        capability: str,
        paths: Iterable[PathSpec],
        *,
        failback_successes: int = 3,
        failback_stability_seconds: float = 5.0,
    ) -> None:
        if not exchange.strip() or not capability.strip():
            raise ValueError("exchange and capability must be non-empty")
        if failback_successes < 1 or failback_stability_seconds < 0:
            raise ValueError("invalid failback policy")

        eligible = sorted(
            (p for p in paths if p.enabled and capability in p.capabilities),
            key=lambda p: (p.priority, p.path_id),
        )
        if not eligible:
            raise ValueError(f"no enabled path supports capability: {capability}")
        priorities = [p.priority for p in eligible]
        if len(priorities) != len(set(priorities)):
            raise ValueError("path priorities must be unique per capability")

        self.exchange = exchange
        self.capability = capability
        self._paths = {p.path_id: p for p in eligible}
        self._ordered = eligible
        self._states = {p.path_id: PathState.READY for p in eligible}
        self._active_path = eligible[0].path_id
        self._states[self._active_path] = PathState.ACTIVE
        self._failback_successes = failback_successes
        self._failback_stability_seconds = failback_stability_seconds
        self._p1 = eligible[0].path_id
        self._p1_success_streak = 0
        self._p1_stable_since: float | None = None

    @property
    def active_path(self) -> str | None:
        return self._active_path

    def snapshot(self) -> ControllerSnapshot:
        return ControllerSnapshot(
            exchange=self.exchange,
            capability=self.capability,
            active_path=self._active_path,
            states=dict(self._states),
            p1_success_streak=self._p1_success_streak,
            p1_stable_since=self._p1_stable_since,
        )

    def _transition(
        self, new_path: str | None, reason: str, now: float
    ) -> Transition | None:
        previous = self._active_path
        if previous == new_path:
            return None
        if previous is not None and self._states.get(previous) == PathState.ACTIVE:
            self._states[previous] = PathState.DEGRADED
        self._active_path = new_path
        if new_path is not None:
            self._states[new_path] = PathState.ACTIVE
        return Transition(
            exchange=self.exchange,
            capability=self.capability,
            previous_path=previous,
            current_path=new_path,
            reason=reason,
            at_monotonic=now,
        )

    def _next_eligible(self, after_priority: int) -> str | None:
        for path in self._ordered:
            if path.priority <= after_priority:
                continue
            if self._states[path.path_id] not in {
                PathState.POLICY_BLOCKED,
                PathState.UNSUPPORTED,
                PathState.OPEN,
                PathState.COOLDOWN,
            }:
                return path.path_id
        return None

    def report_active_result(
        self,
        path_id: str,
        *,
        valid: bool,
        now: float,
        failure: FailureKind | None = None,
    ) -> Transition | None:
        """Report the selected path's latest session/data validation result."""
        if path_id != self._active_path:
            raise ValueError("result must belong to the currently active path")
        if path_id not in self._paths:
            raise KeyError(path_id)

        if valid:
            self._states[path_id] = PathState.ACTIVE
            return None

        failure = failure or FailureKind.INVALID_DATA
        if failure == FailureKind.POLICY_BLOCKED:
            self._states[path_id] = PathState.POLICY_BLOCKED
        elif failure == FailureKind.UNSUPPORTED:
            self._states[path_id] = PathState.UNSUPPORTED
        elif failure == FailureKind.RATE_LIMITED:
            self._states[path_id] = PathState.COOLDOWN
        else:
            self._states[path_id] = PathState.OPEN

        current_priority = self._paths[path_id].priority
        next_path = self._next_eligible(current_priority)
        reason = f"{failure.value}: promote to next eligible priority"
        if next_path is None:
            reason = f"{failure.value}: no eligible fallback; feed unavailable"
        return self._transition(next_path, reason, now)

    def probe_primary(self, *, valid: bool, now: float) -> Transition | None:
        """Record an allowed, lightweight P1 recovery probe while on fallback."""
        if self._active_path == self._p1:
            return None

        if not valid:
            self._p1_success_streak = 0
            self._p1_stable_since = None
            if self._states[self._p1] not in {
                PathState.POLICY_BLOCKED,
                PathState.UNSUPPORTED,
            }:
                self._states[self._p1] = PathState.OPEN
            return None

        if self._states[self._p1] in {
            PathState.POLICY_BLOCKED,
            PathState.UNSUPPORTED,
        }:
            return None

        if self._p1_success_streak == 0:
            self._p1_stable_since = now
        self._p1_success_streak += 1

        stable_since = self._p1_stable_since if self._p1_stable_since is not None else now
        stable_for = now - stable_since
        if (
            self._p1_success_streak >= self._failback_successes
            and stable_for >= self._failback_stability_seconds
        ):
            self._states[self._p1] = PathState.READY
            self._p1_success_streak = 0
            self._p1_stable_since = None
            return self._transition(self._p1, "P1 recovered and passed failback policy", now)
        return None
