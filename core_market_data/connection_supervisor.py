"""Route-isolated connection supervision and deterministic retry planning.

The supervisor never owns sockets. Adapters execute plans and report outcomes.
A route is identified by venue, symbol, access path, and transport so Public REST,
Public WS, and Authenticated REST can fail and recover independently.
"""
from dataclasses import dataclass
from math import isfinite
from typing import Callable, Dict, Optional, Tuple

from .feed_lifecycle import FeedLifecycle, FeedState, InvalidFeedTransition


@dataclass(frozen=True)
class RecoveryPolicy:
    base_delay_seconds: float = 1.0
    max_delay_seconds: float = 30.0
    max_attempts: int = 8
    jitter_fraction: float = 0.2

    def __post_init__(self):
        if not isfinite(self.base_delay_seconds) or self.base_delay_seconds <= 0:
            raise ValueError("base_delay_seconds must be finite and positive")
        if not isfinite(self.max_delay_seconds) or self.max_delay_seconds < self.base_delay_seconds:
            raise ValueError("max_delay_seconds must be finite and >= base_delay_seconds")
        if isinstance(self.max_attempts, bool) or not isinstance(self.max_attempts, int) or self.max_attempts < 1:
            raise ValueError("max_attempts must be a positive integer")
        if not isfinite(self.jitter_fraction) or not 0 <= self.jitter_fraction <= 1:
            raise ValueError("jitter_fraction must be finite and between 0 and 1")


@dataclass(frozen=True)
class RecoveryPlan:
    venue: str
    symbol: str
    attempt: int
    connection_epoch: int
    delay_seconds: float
    exhausted: bool
    reason: str
    access_path: str = "public"
    transport: str = "websocket"


@dataclass(frozen=True)
class FeedIncident:
    venue: str
    symbol: str
    connection_epoch: int
    attempt: int
    reason: str
    state: str
    exhausted: bool
    access_path: str = "public"
    transport: str = "websocket"


RouteKey = Tuple[str, str, str, str]


class ConnectionSupervisor:
    """Track independent routes without coupling failures across paths."""

    VALID_PATHS = frozenset({"public", "authenticated"})
    VALID_TRANSPORTS = frozenset({"rest", "websocket"})

    def __init__(
        self,
        policy: Optional[RecoveryPolicy] = None,
        random_value: Optional[Callable[[], float]] = None,
    ):
        self.policy = policy or RecoveryPolicy()
        self._random_value = random_value or (lambda: 0.5)
        self._feeds: Dict[RouteKey, FeedLifecycle] = {}
        self._attempts: Dict[RouteKey, int] = {}
        self._incidents = []

    @classmethod
    def _key(cls, venue, symbol, access_path="public", transport="websocket") -> RouteKey:
        for name, value in (("venue", venue), ("symbol", symbol)):
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{name} must be a non-empty string")
        if not isinstance(access_path, str) or access_path.strip().lower() not in cls.VALID_PATHS:
            raise ValueError("access_path must be 'public' or 'authenticated'")
        if not isinstance(transport, str) or transport.strip().lower() not in cls.VALID_TRANSPORTS:
            raise ValueError("transport must be 'rest' or 'websocket'")
        return (
            venue.strip().lower(),
            symbol.strip().upper(),
            access_path.strip().lower(),
            transport.strip().lower(),
        )

    def register(self, venue: str, symbol: str, access_path: str = "public",
                 transport: str = "websocket") -> FeedLifecycle:
        key = self._key(venue, symbol, access_path, transport)
        if key in self._feeds:
            raise ValueError(f"route already registered: {'/'.join(key)}")
        feed = FeedLifecycle(key[0], key[1])
        self._feeds[key] = feed
        self._attempts[key] = 0
        return feed

    def get_feed(self, venue: str, symbol: str, access_path: str = "public",
                 transport: str = "websocket") -> FeedLifecycle:
        key = self._key(venue, symbol, access_path, transport)
        try:
            return self._feeds[key]
        except KeyError:
            raise KeyError(f"route is not registered: {'/'.join(key)}") from None

    def start(self, venue: str, symbol: str, access_path: str = "public",
              transport: str = "websocket"):
        return self.get_feed(venue, symbol, access_path, transport).start()

    def mark_trusted(self, venue: str, symbol: str, reconciliation_passed: bool,
                     access_path: str = "public", transport: str = "websocket"):
        key = self._key(venue, symbol, access_path, transport)
        feed = self.get_feed(*key)
        transition = feed.mark_live_trusted(reconciliation_passed)
        self._attempts[key] = 0
        return transition

    def report_failure(self, venue: str, symbol: str, reason: str,
                       access_path: str = "public", transport: str = "websocket") -> RecoveryPlan:
        key = self._key(venue, symbol, access_path, transport)
        feed = self.get_feed(*key)
        if not isinstance(reason, str) or not reason.strip():
            raise ValueError("reason must be a non-empty string")
        if feed.state in (FeedState.STOPPED, FeedState.BLOCKED):
            raise InvalidFeedTransition(f"cannot recover route in {feed.state.value} state")
        if feed.state != FeedState.DEGRADED:
            feed.degrade(reason.strip())

        attempt = self._attempts[key] + 1
        self._attempts[key] = attempt
        exhausted = attempt > self.policy.max_attempts
        if exhausted:
            feed.block("recovery_attempts_exhausted")
            delay = 0.0
        else:
            exponent = min(attempt - 1, 30)
            base = min(self.policy.max_delay_seconds,
                       self.policy.base_delay_seconds * (2 ** exponent))
            sample = self._random_value()
            if isinstance(sample, bool) or not isinstance(sample, (int, float)) or not isfinite(sample) or not 0 <= sample <= 1:
                raise ValueError("random_value must return a finite number between 0 and 1")
            spread = self.policy.jitter_fraction
            multiplier = 1 - spread + (2 * spread * sample)
            delay = min(self.policy.max_delay_seconds, base * multiplier)

        incident = FeedIncident(
            venue=feed.venue, symbol=feed.symbol,
            connection_epoch=feed.connection_epoch, attempt=attempt,
            reason=reason.strip(), state=feed.state.value, exhausted=exhausted,
            access_path=key[2], transport=key[3],
        )
        self._incidents.append(incident)
        return RecoveryPlan(
            venue=feed.venue, symbol=feed.symbol, attempt=attempt,
            connection_epoch=feed.connection_epoch, delay_seconds=delay,
            exhausted=exhausted, reason=reason.strip(),
            access_path=key[2], transport=key[3],
        )

    def begin_reconnect(self, venue: str, symbol: str, access_path: str = "public",
                        transport: str = "websocket"):
        return self.get_feed(venue, symbol, access_path, transport).start()

    @property
    def incidents(self):
        return tuple(self._incidents)

    def health_snapshot(self):
        """Stable route-level health without mutating feed state."""
        return tuple({
            "venue": feed.venue,
            "symbol": feed.symbol,
            "access_path": key[2],
            "transport": key[3],
            "state": feed.state.value,
            "connection_epoch": feed.connection_epoch,
            "recovery_attempts": self._attempts[key],
            "trusted": feed.may_publish_trusted,
            "last_reason": feed.last_reason,
        } for key, feed in sorted(self._feeds.items()))
