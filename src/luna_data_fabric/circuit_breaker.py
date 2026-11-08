from __future__ import annotations

from enum import StrEnum


class BreakerState(StrEnum):
    CLOSED = "CLOSED"
    OPEN = "OPEN"
    HALF_OPEN = "HALF_OPEN"


class CircuitBreaker:
    """Small deterministic circuit breaker driven by caller-supplied monotonic time."""

    def __init__(self, *, failure_threshold: int = 3, reset_after_seconds: float = 15.0) -> None:
        if failure_threshold < 1:
            raise ValueError("failure_threshold must be >= 1")
        if reset_after_seconds <= 0:
            raise ValueError("reset_after_seconds must be > 0")
        self.failure_threshold = failure_threshold
        self.reset_after_seconds = reset_after_seconds
        self.state = BreakerState.CLOSED
        self.consecutive_failures = 0
        self.opened_at: float | None = None
        self._probe_in_flight = False

    def allow_request(self, now: float) -> bool:
        if self.state == BreakerState.CLOSED:
            return True
        if self.state == BreakerState.OPEN:
            if self.opened_at is None or now - self.opened_at < self.reset_after_seconds:
                return False
            self.state = BreakerState.HALF_OPEN
            self._probe_in_flight = True
            return True
        return not self._probe_in_flight

    def record_success(self) -> None:
        self.consecutive_failures = 0
        self.state = BreakerState.CLOSED
        self.opened_at = None
        self._probe_in_flight = False

    def record_failure(self, now: float) -> None:
        self.consecutive_failures += 1
        self._probe_in_flight = False
        if self.state == BreakerState.HALF_OPEN or self.consecutive_failures >= self.failure_threshold:
            self.state = BreakerState.OPEN
            self.opened_at = now
