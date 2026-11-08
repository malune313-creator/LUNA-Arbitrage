"""Typed domain models for the LUNA MDI path controller."""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import FrozenSet


class PathState(str, Enum):
    READY = "READY"
    ACTIVE = "ACTIVE"
    DEGRADED = "DEGRADED"
    OPEN = "OPEN"
    COOLDOWN = "COOLDOWN"
    POLICY_BLOCKED = "POLICY_BLOCKED"
    UNSUPPORTED = "UNSUPPORTED"


class FailureKind(str, Enum):
    TIMEOUT = "TIMEOUT"
    TRANSPORT = "TRANSPORT"
    STALE_DATA = "STALE_DATA"
    INVALID_DATA = "INVALID_DATA"
    RATE_LIMITED = "RATE_LIMITED"
    POLICY_BLOCKED = "POLICY_BLOCKED"
    UNSUPPORTED = "UNSUPPORTED"


@dataclass(frozen=True, slots=True)
class PathSpec:
    path_id: str
    priority: int
    capabilities: FrozenSet[str]
    enabled: bool = True

    def __post_init__(self) -> None:
        if not self.path_id.strip():
            raise ValueError("path_id must be non-empty")
        if self.priority < 1:
            raise ValueError("priority must be >= 1")
        if not self.capabilities:
            raise ValueError("at least one capability is required")


@dataclass(frozen=True, slots=True)
class Transition:
    exchange: str
    capability: str
    previous_path: str | None
    current_path: str | None
    reason: str
    at_monotonic: float
