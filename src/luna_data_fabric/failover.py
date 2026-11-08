from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class RouteKind(StrEnum):
    WEBSOCKET = "WEBSOCKET"
    REST_SNAPSHOT = "REST_SNAPSHOT"
    REST_POLL = "REST_POLL"
    OFFICIAL_HOST_PAIR = "OFFICIAL_HOST_PAIR"


@dataclass(frozen=True, slots=True)
class Route:
    route_id: str
    venue: str
    kind: RouteKind
    priority: int
    enabled: bool
    independent_origin: bool = False


class RouteSelector:
    """Selects only verified routes for one venue; never substitutes another venue."""

    def __init__(self, routes: tuple[Route, ...]) -> None:
        self._routes = routes

    def candidates(self, venue: str) -> tuple[Route, ...]:
        return tuple(sorted(
            (r for r in self._routes if r.venue == venue and r.enabled),
            key=lambda route: route.priority,
        ))

    def next_route(self, venue: str, failed_route_id: str | None = None) -> Route | None:
        routes = self.candidates(venue)
        if failed_route_id is None:
            return routes[0] if routes else None
        failed = next((r for r in routes if r.route_id == failed_route_id), None)
        if failed is None:
            return routes[0] if routes else None
        return next((r for r in routes if r.priority > failed.priority), None)
