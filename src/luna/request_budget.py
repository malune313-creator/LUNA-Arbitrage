"""Thread-safe, deterministic sliding-window request budget guard."""
from __future__ import annotations
from collections import deque
from dataclasses import dataclass, field
from threading import Lock
from typing import Callable

@dataclass(frozen=True, slots=True)
class RequestBudgetPolicy:
    max_requests: int
    window_seconds: float
    def __post_init__(self) -> None:
        if self.max_requests < 1 or self.window_seconds <= 0:
            raise ValueError("request budget must be positive")

class RequestBudgetExceeded(RuntimeError):
    pass

@dataclass(slots=True)
class SlidingWindowRequestBudget:
    policy: RequestBudgetPolicy
    monotonic: Callable[[], float]
    _events: deque[float] = field(default_factory=deque, init=False)
    _lock: Lock = field(default_factory=Lock, init=False)

    def acquire(self) -> None:
        now = self.monotonic()
        with self._lock:
            cutoff = now - self.policy.window_seconds
            while self._events and self._events[0] <= cutoff:
                self._events.popleft()
            if len(self._events) >= self.policy.max_requests:
                raise RequestBudgetExceeded("public REST request budget exhausted")
            self._events.append(now)
