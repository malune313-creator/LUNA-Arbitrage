from datetime import datetime, timezone
from email.utils import format_datetime

from luna_data_fabric.circuit_breaker import BreakerState, CircuitBreaker
from luna_data_fabric.controller import FailoverController
from luna_data_fabric.failover import Route, RouteKind
from luna_data_fabric.retry import classify_http_status, parse_retry_after


def routes():
    return (
        Route("venue.p1", "venue", RouteKind.WEBSOCKET, 10, True),
        Route("venue.p2", "venue", RouteKind.REST_SNAPSHOT, 20, True),
        Route("venue.p3", "venue", RouteKind.OFFICIAL_HOST_PAIR, 30, True),
        Route("other.p1", "other", RouteKind.REST_SNAPSHOT, 10, True),
        Route("venue.unverified", "venue", RouteKind.WEBSOCKET, 5, False),
    )


def test_failover_uses_p1_then_p2_then_p3_and_is_venue_isolated():
    controller = FailoverController(routes())
    assert controller.start("venue").route_id == "venue.p1"
    assert controller.record_failure("venue", "venue.p1").route_id == "venue.p2"
    assert controller.record_failure("venue", "venue.p2").route_id == "venue.p3"
    assert controller.record_failure("venue", "venue.p3") is None
    assert controller.is_unavailable("venue")
    assert controller.start("other").route_id == "other.p1"
    assert controller.active("other").route_id == "other.p1"


def test_unverified_route_is_never_selected():
    controller = FailoverController(routes())
    assert controller.start("venue").route_id == "venue.p1"
    assert controller.active("venue").route_id != "venue.unverified"


def test_primary_recovery_requires_repeated_valid_reconciled_probes():
    controller = FailoverController(routes(), primary_recovery_successes=2)
    controller.start("venue")
    controller.record_failure("venue", "venue.p1")
    assert controller.active("venue").route_id == "venue.p2"
    assert controller.record_primary_probe(
        "venue", valid=True, snapshot_reconciled=False
    ).route_id == "venue.p2"
    assert controller.record_primary_probe(
        "venue", valid=True, snapshot_reconciled=True
    ).route_id == "venue.p2"
    assert controller.record_primary_probe(
        "venue", valid=True, snapshot_reconciled=True
    ).route_id == "venue.p1"


def test_primary_probe_failure_resets_recovery_streak():
    controller = FailoverController(routes(), primary_recovery_successes=2)
    controller.start("venue")
    controller.record_failure("venue", "venue.p1")
    controller.record_primary_probe("venue", valid=True, snapshot_reconciled=True)
    controller.record_primary_probe("venue", valid=False, snapshot_reconciled=True)
    assert controller.record_primary_probe(
        "venue", valid=True, snapshot_reconciled=True
    ).route_id == "venue.p2"


def test_circuit_breaker_opens_and_allows_one_half_open_probe():
    breaker = CircuitBreaker(failure_threshold=2, reset_after_seconds=10)
    breaker.record_failure(1.0)
    assert breaker.allow_request(2.0)
    breaker.record_failure(3.0)
    assert breaker.state == BreakerState.OPEN
    assert not breaker.allow_request(12.9)
    assert breaker.allow_request(13.0)
    assert breaker.state == BreakerState.HALF_OPEN
    assert not breaker.allow_request(13.1)
    breaker.record_success()
    assert breaker.state == BreakerState.CLOSED
    assert breaker.allow_request(14.0)


def test_half_open_failure_reopens_breaker():
    breaker = CircuitBreaker(failure_threshold=1, reset_after_seconds=5)
    breaker.record_failure(1.0)
    assert breaker.allow_request(6.0)
    breaker.record_failure(6.1)
    assert breaker.state == BreakerState.OPEN
    assert not breaker.allow_request(10.0)


def test_retry_after_seconds_and_http_date():
    assert parse_retry_after("12") == 12.0
    now = datetime(2026, 11, 8, 12, 0, tzinfo=timezone.utc)
    later = format_datetime(datetime(2026, 11, 8, 12, 0, 15, tzinfo=timezone.utc), usegmt=True)
    assert parse_retry_after(later, now=now) == 15.0


def test_http_status_classification_respects_rate_limits_and_access_denial():
    limited = classify_http_status(429, retry_after="30")
    assert not limited.retryable
    assert limited.failover_eligible
    assert limited.retry_after_seconds == 30.0
    denied = classify_http_status(403)
    assert not denied.retryable
    assert denied.failover_eligible
    assert classify_http_status(503).retryable
    assert not classify_http_status(404).failover_eligible
