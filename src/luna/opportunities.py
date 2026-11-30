"""Fresh-snapshot opportunity identity and in-process duplicate admission guard."""

from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
from typing import Iterable

from luna.cycles import ArbitrageCycle


@dataclass(frozen=True, slots=True)
class OpportunityInstance:
    route_id: str
    snapshot_fingerprint: str
    config_version: str
    opportunity_id: str

    @classmethod
    def create(
        cls,
        cycle: ArbitrageCycle,
        snapshot_versions: Iterable[tuple[str, int]],
        config_version: str,
    ) -> "OpportunityInstance":
        if not config_version:
            raise ValueError("config_version is required")
        versions = tuple(sorted(snapshot_versions))
        if not versions or any(not market or timestamp <= 0 for market, timestamp in versions):
            raise ValueError("positive snapshot versions for all markets are required")
        if len({market for market, _ in versions}) != len(versions):
            raise ValueError("duplicate market snapshot versions are not allowed")
        snapshot_payload = "|".join(f"{market}:{timestamp}" for market, timestamp in versions)
        snapshot_fingerprint = sha256(snapshot_payload.encode("utf-8")).hexdigest()
        identity_payload = f"{cycle.route_id}|{snapshot_fingerprint}|{config_version}"
        opportunity_id = sha256(identity_payload.encode("utf-8")).hexdigest()
        return cls(cycle.route_id, snapshot_fingerprint, config_version, opportunity_id)


class OpportunityAdmission:
    """Prevents concurrent duplicate instances, not later recurrence of a route."""

    def __init__(self) -> None:
        self._active: set[str] = set()
        self._unreconciled_routes: set[str] = set()

    def reserve(self, opportunity: OpportunityInstance) -> bool:
        if opportunity.route_id in self._unreconciled_routes:
            return False
        if opportunity.opportunity_id in self._active:
            return False
        self._active.add(opportunity.opportunity_id)
        return True

    def release(self, opportunity: OpportunityInstance) -> None:
        self._active.discard(opportunity.opportunity_id)

    def mark_unreconciled(self, route_id: str) -> None:
        if not route_id:
            raise ValueError("route_id is required")
        self._unreconciled_routes.add(route_id)

    def reconcile(self, route_id: str) -> None:
        self._unreconciled_routes.discard(route_id)

    def is_route_unreconciled(self, route_id: str) -> bool:
        return route_id in self._unreconciled_routes

    def is_active(self, opportunity: OpportunityInstance) -> bool:
        return opportunity.opportunity_id in self._active
