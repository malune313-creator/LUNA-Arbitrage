from __future__ import annotations

from .failover import Route, RouteKind


# Only routes with an identified public interface are represented. "enabled" means
# eligible for adapter implementation/tests, not proof of live service availability.
# Unverified stream contracts remain disabled.
ROUTES: tuple[Route, ...] = (
    Route("nobitex.ws", "nobitex", RouteKind.WEBSOCKET, 10, False),
    Route("nobitex.rest", "nobitex", RouteKind.REST_SNAPSHOT, 20, True),
    Route("nobitex.poll", "nobitex", RouteKind.REST_POLL, 30, True),
    Route("wallex.socketio", "wallex", RouteKind.WEBSOCKET, 10, False),
    Route("wallex.depth", "wallex", RouteKind.REST_SNAPSHOT, 20, True),
    Route("wallex.poll", "wallex", RouteKind.REST_POLL, 30, True),
    Route("bitpin.ws", "bitpin", RouteKind.WEBSOCKET, 10, False),
    Route("bitpin.rest", "bitpin", RouteKind.REST_SNAPSHOT, 20, True),
    Route("bitpin.poll", "bitpin", RouteKind.REST_POLL, 30, True),
    Route("tabdeal.ws", "tabdeal", RouteKind.WEBSOCKET, 10, False),
    Route("tabdeal.rest", "tabdeal", RouteKind.REST_SNAPSHOT, 20, False),
    Route("ramzinex.rest", "ramzinex", RouteKind.REST_SNAPSHOT, 20, True),
    Route("ramzinex.poll", "ramzinex", RouteKind.REST_POLL, 30, True),
)
