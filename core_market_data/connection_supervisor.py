"""Venue-isolated connection supervision and deterministic retry planning.

Socket ownership stays in venue adapters. This layer tracks each feed independently,
records failures, and returns retry plans; callers execute the actual reconnect.
"""
from dataclasses import dataclass
from typing import Callable, Dict, Optional, Tuple

from .feed_lifecycle import FeedLifecycle, FeedState, InvalidFeedTransition


@dataclass(frozen=True)
class RecoveryPolicy:
    base_delay_seconds: float = 1.0
    max_delay_seconds: float = 30.0
    max_attempts: int = 8
    jitter_fraction: float = 0.2

    def __post_init__(self):
        if self.base_delay_seconds <= 0:
            raise ValueError("base_delay_seconds must be positive")
        if self.max_delay_seconds < self.base_delay_seconds:
            raise ValueError("max_delay_seconds must be >= base_delay_seconds")
        if isinstance(self.max_attempts, bool) or self.max_attempts < 1:
            raise ValueError("max_attempts must be a positive integer")
        if not 0 <= self.jitter_fraction <= 1:
            raise ValueError("jitter_fraction must be between 0 and 1")


@dataclass(frozen=True)
class RecoveryPlan:
    venue: str
    symbol: str
    attempt: int
    connection_epoch: int
    delay_seconds: float
    exhausted: bool
    reason: str


@dataclass(frozen=True)
class FeedIncident:
    venue: str
    symbol: str
    connection_epoch: int
    attempt: int
    reason: str
    state: str
    exhausted: bool


class ConnectionSupervisor:
    """Supervise independent venue/symbol feeds without coupling their failures."""

    def __init__(
        self,
        policy: Optional[RecoveryPolicy] = None,
        random_value: Optional[Callable[[], float]] = None,
    ):
        self.policy = policy or RecoveryPolicy()
        self._random_value = random_value or (lambda: 0.5)
        self._feeds: Dict[Tuple[str, str], FeedLifecycle] = {}
        self._attempts: Dict[Tuple[str, str], int] = {}
        self._incidents = []

    @staticmethod
    def _key(venue, symbol):
        if not isinstance(venue, str) or not venue.strip():
            raise ValueError("venue must be a non-empty string")
        if not isinstance(symbol, str) or not symbol.strip():
            raise ValueError("symbol must be a non-empty string")
        return venue.strip().lower(), symbol.strip().upper()

    def register(self, venue: str, symbol: str) -> FeedLifecycle:
        key = self._key(venue, symbol)
        if key in self._feeds:
            raise ValueError(f"feed already registered: {key[0]}/{key[1]}")
        feed = FeedLifecycle(*key)
        self._feeds[key] = feed
        self._attempts[key] = 0
        return feed

    def get_feed(self, venue: str, symbol: str) -> FeedLifecycle:
        key = self._key(venue, symbol)
        try:
            return self._feeds[key]
        except KeyError:
            raise KeyError(f"feed is not registered: {key[0]}/{key[1]}") from None

    def start(self, venue: str, symbol: str):
        return self.get_feed(venue, symbol).start()

    def mark_trusted(self, venue: str, symbol: str, reconciliation_passed: bool):
        key = self._key(venue, symbol)
        feed = self.get_feed(*key)
        transition = feed.mark_live_trusted(reconciliation_passed)
        self._attempts[key] = 0
        return transition

    def report_failure(self, venue: str, symbol: str, reason: str) -> RecoveryPlan:
        key = self._key(venue, symbol)
        feed = self.get_feed(*key)
        if not isinstance(reason, str) or not reason.strip():
            raise ValueError("reason must be a non-empty string")
        if feed.state in (FeedState.STOPPED, FeedState.BLOCKED):
            raise InvalidFeedTransition(
                f"cannot recover feed in {feed.state.value} state"
            )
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
            base = min(
                self.policy.max_delay_seconds,
                self.policy.base_delay_seconds * (2 ** exponent),
            )
            sample = self._random_value()
            if not isinstance(sample, (int, float)) or not 0 <= sample <= 1:
                raise ValueError("random_value must return a number between 0 and 1")
            spread = self.policy.jitter_fraction
            multiplier = 1 - spread + (2 * spread * sample)
            delay = min(self.policy.max_delay_seconds, base * multiplier)

        incident = FeedIncident(
            venue=feed.venue, symbol=feed.symbol,
            connection_epoch=feed.connection_epoch, attempt=attempt,
            reason=reason.strip(), state=feed.state.value, exhausted=exhausted,
        )
        self._incidents.append(incident)
        return RecoveryPlan(
            venue=feed.venue, symbol=feed.symbol, attempt=attempt,
            connection_epoch=feed.connection_epoch, delay_seconds=delay,
            exhausted=exhausted, reason=reason.strip(),
        )

    def begin_reconnect(self, venue: str, symbol: str):
        return self.get_feed(venue, symbol).start()

    @property
    def incidents(self):
        return tuple(self._incidents)

    def health_snapshot(self):
        """Return stable, serializable per-feed state without mutating feeds."""
        return tuple({
            "venue": feed.venue,
            "symbol": feed.symbol,
            "state": feed.state.value,
            "connection_epoch": feed.connection_epoch,
            "recovery_attempts": self._attempts[(feed.venue, feed.symbol)],
            "trusted": feed.may_publish_trusted,
            "last_reason": feed.last_reason,
        } for feed in sorted(
            self._feeds.values(), key=lambda item: (item.venue, item.symbol)
        ))
