"""Deterministic per-exchange/per-capability path state machine.

No network calls or wall-clock reads occur here. The caller supplies monotonic
timestamps and validated adapter outcomes, keeping policy reproducible.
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
    cooldown_until: dict[str, float]
    p1_success_streak: int
    p1_stable_since: float | None


class PathController:
    def __init__(self, exchange: str, capability: str, paths: Iterable[PathSpec], *,
                 failback_successes: int = 3, failback_stability_seconds: float = 5.0,
                 rate_limit_cooldown_seconds: float = 5.0) -> None:
        if not exchange.strip() or not capability.strip():
            raise ValueError("exchange and capability must be non-empty")
        if failback_successes < 1 or failback_stability_seconds < 0:
            raise ValueError("invalid failback policy")
        if rate_limit_cooldown_seconds <= 0:
            raise ValueError("rate_limit_cooldown_seconds must be > 0")
        eligible = sorted((p for p in paths if p.enabled and capability in p.capabilities),
                          key=lambda p: (p.priority, p.path_id))
        if not eligible:
            raise ValueError(f"no enabled path supports capability: {capability}")
        priorities = [p.priority for p in eligible]
        if len(priorities) != len(set(priorities)):
            raise ValueError("path priorities must be unique per capability")
        self.exchange, self.capability = exchange, capability
        self._paths = {p.path_id: p for p in eligible}
        self._ordered = eligible
        self._states = {p.path_id: PathState.READY for p in eligible}
        self._active_path: str | None = eligible[0].path_id
        self._states[self._active_path] = PathState.ACTIVE
        self._cooldown_until: dict[str, float] = {}
        self._failback_successes = failback_successes
        self._failback_stability_seconds = failback_stability_seconds
        self._rate_limit_cooldown_seconds = rate_limit_cooldown_seconds
        self._p1 = eligible[0].path_id
        self._p1_success_streak = 0
        self._p1_stable_since: float | None = None

    @property
    def active_path(self) -> str | None:
        return self._active_path

    def snapshot(self) -> ControllerSnapshot:
        return ControllerSnapshot(self.exchange, self.capability, self._active_path,
                                  dict(self._states), dict(self._cooldown_until),
                                  self._p1_success_streak, self._p1_stable_since)

    def _transition(self, new_path: str | None, reason: str, now: float) -> Transition | None:
        previous = self._active_path
        if previous == new_path:
            return None
        if previous is not None and self._states.get(previous) == PathState.ACTIVE:
            self._states[previous] = PathState.DEGRADED
        self._active_path = new_path
        if new_path is not None:
            self._states[new_path] = PathState.ACTIVE
        return Transition(self.exchange, self.capability, previous, new_path, reason, now)

    def _expire_cooldowns(self, now: float) -> list[str]:
        expired = []
        for path_id, deadline in tuple(self._cooldown_until.items()):
            if now >= deadline:
                del self._cooldown_until[path_id]
                if self._states[path_id] == PathState.COOLDOWN:
                    self._states[path_id] = PathState.READY
                expired.append(path_id)
        return expired

    def _next_eligible(self, after_priority: int = 0) -> str | None:
        for path in self._ordered:
            if path.priority > after_priority and self._states[path.path_id] in {PathState.READY, PathState.DEGRADED}:
                return path.path_id
        return None

    def _best_ready(self) -> str | None:
        for path in self._ordered:
            if self._states[path.path_id] in {PathState.READY, PathState.DEGRADED}:
                return path.path_id
        return None

    def report_active_result(self, path_id: str, *, valid: bool, now: float,
                             failure: FailureKind | None = None,
                             retry_after_seconds: float | None = None) -> Transition | None:
        """Report an active path result; Retry-After is a duration in seconds."""
        self._expire_cooldowns(now)
        if path_id != self._active_path:
            raise ValueError("result must belong to the currently active path")
        if path_id not in self._paths:
            raise KeyError(path_id)
        if retry_after_seconds is not None and retry_after_seconds < 0:
            raise ValueError("retry_after_seconds must be >= 0")
        if valid:
            self._states[path_id] = PathState.ACTIVE
            return None
        failure = failure or FailureKind.INVALID_DATA
        if failure == FailureKind.POLICY_BLOCKED:
            self._states[path_id] = PathState.POLICY_BLOCKED
        elif failure == FailureKind.UNSUPPORTED:
            self._states[path_id] = PathState.UNSUPPORTED
        elif failure == FailureKind.RATE_LIMITED:
            delay = retry_after_seconds if retry_after_seconds is not None else self._rate_limit_cooldown_seconds
            self._states[path_id] = PathState.COOLDOWN
            self._cooldown_until[path_id] = now + delay
        else:
            self._states[path_id] = PathState.OPEN
            self._cooldown_until.pop(path_id, None)
        next_path = self._next_eligible(self._paths[path_id].priority)
        reason = f"{failure.value}: promote to next eligible priority"
        if next_path is None:
            reason = f"{failure.value}: no eligible fallback; feed unavailable"
        return self._transition(next_path, reason, now)

    def advance_time(self, *, now: float) -> Transition | None:
        """Expire cooldowns and restore a path if the feed currently has no owner."""
        self._expire_cooldowns(now)
        if self._active_path is not None:
            return None
        candidate = self._best_ready()
        return self._transition(candidate, "cooldown expired; best eligible path restored", now) if candidate else None

    def probe_path(self, path_id: str, *, valid: bool, now: float) -> Transition | None:
        """Probe an inactive path after cooldown; policy-blocked paths are never probed."""
        self._expire_cooldowns(now)
        if path_id not in self._paths:
            raise KeyError(path_id)
        if path_id == self._active_path:
            raise ValueError("use report_active_result for the active path")
        if self._states[path_id] in {PathState.POLICY_BLOCKED, PathState.UNSUPPORTED} or path_id in self._cooldown_until:
            return None
        if not valid:
            self._states[path_id] = PathState.OPEN
            if path_id == self._p1:
                self._p1_success_streak, self._p1_stable_since = 0, None
            return None
        self._states[path_id] = PathState.READY
        if path_id == self._p1:
            if self._p1_success_streak == 0:
                self._p1_stable_since = now
            self._p1_success_streak += 1
            stable_since = self._p1_stable_since if self._p1_stable_since is not None else now
            if self._p1_success_streak >= self._failback_successes and now - stable_since >= self._failback_stability_seconds:
                self._p1_success_streak, self._p1_stable_since = 0, None
                return self._transition(self._p1, "P1 recovered and passed failback policy", now)
        if self._active_path is None:
            candidate = self._best_ready()
            if candidate is not None:
                return self._transition(candidate, "recovery probe succeeded; path eligible", now)
        return None

    def probe_primary(self, *, valid: bool, now: float) -> Transition | None:
        """Backward-compatible P1 probe API."""
        if self._active_path == self._p1:
            return None
        return self.probe_path(self._p1, valid=valid, now=now)
