from __future__ import annotations

from dataclasses import dataclass, field

from .failover import Route, RouteSelector


@dataclass(slots=True)
class VenueRouteState:
    active_route_id: str | None = None
    failed_route_ids: set[str] = field(default_factory=set)
    primary_probe_successes: int = 0
    unavailable: bool = False


class FailoverController:
    """Deterministic per-venue priority routing with controlled P1 failback.

    This controller has no network side effects. A supervisor calls these methods
    after transport and payload validation outcomes. Each venue has isolated state.
    """

    def __init__(
        self,
        routes: tuple[Route, ...],
        *,
        primary_recovery_successes: int = 3,
    ) -> None:
        if primary_recovery_successes < 1:
            raise ValueError("primary_recovery_successes must be >= 1")
        self._selector = RouteSelector(routes)
        self._routes = routes
        self._recovery_threshold = primary_recovery_successes
        self._states: dict[str, VenueRouteState] = {}

    def _state(self, venue: str) -> VenueRouteState:
        return self._states.setdefault(venue, VenueRouteState())

    def _enabled_routes(self, venue: str) -> tuple[Route, ...]:
        return self._selector.candidates(venue)

    def _primary(self, venue: str) -> Route | None:
        candidates = self._enabled_routes(venue)
        return candidates[0] if candidates else None

    def start(self, venue: str) -> Route | None:
        state = self._state(venue)
        if state.active_route_id is not None and not state.unavailable:
            return self._find_route(venue, state.active_route_id)
        # Do not immediately restart routes already exhausted by the failover chain.
        candidate = next(
            (route for route in self._enabled_routes(venue)
             if route.route_id not in state.failed_route_ids),
            None,
        )
        state.active_route_id = candidate.route_id if candidate else None
        state.unavailable = candidate is None
        return candidate

    def _find_route(self, venue: str, route_id: str) -> Route | None:
        return next(
            (route for route in self._routes
             if route.venue == venue and route.route_id == route_id and route.enabled),
            None,
        )

    def active(self, venue: str) -> Route | None:
        state = self._state(venue)
        return self._find_route(venue, state.active_route_id) if state.active_route_id else None

    def record_failure(self, venue: str, route_id: str) -> Route | None:
        state = self._state(venue)
        route = self._find_route(venue, route_id)
        if route is None:
            raise ValueError("route is not enabled for this venue")
        state.failed_route_ids.add(route_id)
        if route.priority == self._primary(venue).priority:
            state.primary_probe_successes = 0

        # A failed background P1 health probe must not displace an active P2/P3 route.
        if state.active_route_id != route_id:
            return self.active(venue)

        next_route = next(
            (candidate for candidate in self._enabled_routes(venue)
             if candidate.priority > route.priority
             and candidate.route_id not in state.failed_route_ids),
            None,
        )
        state.active_route_id = next_route.route_id if next_route else None
        state.unavailable = next_route is None
        return next_route

    def record_primary_probe(
        self,
        venue: str,
        *,
        valid: bool,
        snapshot_reconciled: bool,
    ) -> Route | None:
        """Return P1 only after N valid probes and a reconciled fresh snapshot."""
        state = self._state(venue)
        primary = self._primary(venue)
        if primary is None:
            state.unavailable = True
            state.active_route_id = None
            return None
        if not valid or not snapshot_reconciled:
            state.primary_probe_successes = 0
            return self.active(venue)
        state.primary_probe_successes += 1
        if state.primary_probe_successes >= self._recovery_threshold:
            state.failed_route_ids.discard(primary.route_id)
            state.active_route_id = primary.route_id
            state.unavailable = False
            return primary
        return self.active(venue)

    def is_unavailable(self, venue: str) -> bool:
        return self._state(venue).unavailable

    def reset_route(self, venue: str, route_id: str) -> None:
        """Clear a route's failure mark after an external health probe succeeds."""
        if self._find_route(venue, route_id) is None:
            raise ValueError("route is not enabled for this venue")
        self._state(venue).failed_route_ids.discard(route_id)
