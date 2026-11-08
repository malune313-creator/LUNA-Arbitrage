from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest

from luna_data_fabric.failover import Route, RouteKind, RouteSelector
from luna_data_fabric.models import BookLevel, OrderBook, decimal_value
from luna_data_fabric.security import PublicEndpointPolicy, SecurityPolicyError
from luna_data_fabric.validation import BookValidationError, validate_orderbook


def make_book(**kwargs):
    now = datetime.now(timezone.utc)
    defaults = dict(
        venue="nobitex", native_symbol="BTCIRT", base_asset="BTC", quote_asset="IRR",
        bids=(BookLevel.from_values("100", "1"),),
        asks=(BookLevel.from_values("101", "1"),), received_at=now,
    )
    defaults.update(kwargs)
    return OrderBook(**defaults)


def test_decimal_never_accepts_float():
    assert decimal_value("0.1") == Decimal("0.1")
    with pytest.raises(TypeError):
        decimal_value(0.1)


def test_valid_book_passes():
    validate_orderbook(make_book(), max_age_seconds=3)


def test_stale_book_fails():
    old = datetime.now(timezone.utc) - timedelta(seconds=30)
    with pytest.raises(BookValidationError, match="stale"):
        validate_orderbook(make_book(received_at=old), max_age_seconds=2)


def test_crossed_book_fails():
    with pytest.raises(BookValidationError, match="crossed"):
        validate_orderbook(make_book(
            bids=(BookLevel.from_values("102", "1"),),
            asks=(BookLevel.from_values("101", "1"),),
        ), max_age_seconds=3)


def test_bad_sort_order_fails():
    with pytest.raises(BookValidationError, match="descending"):
        validate_orderbook(make_book(
            bids=(BookLevel.from_values("99", "1"), BookLevel.from_values("100", "1")),
        ), max_age_seconds=3)


def test_security_policy_only_allows_approved_public_get():
    policy = PublicEndpointPolicy(frozenset({"api.example.test"}), ("/public/",))
    policy.validate("GET", "https://api.example.test/public/depth")
    with pytest.raises(SecurityPolicyError):
        policy.validate("POST", "https://api.example.test/public/depth")
    with pytest.raises(SecurityPolicyError):
        policy.validate("GET", "https://evil.example/public/depth")
    with pytest.raises(SecurityPolicyError):
        policy.validate("GET", "https://api.example.test/private/orders")


def test_failover_never_crosses_venue():
    selector = RouteSelector((
        Route("nobitex.rest", "nobitex", RouteKind.REST_SNAPSHOT, 10, True),
        Route("nobitex.poll", "nobitex", RouteKind.REST_POLL, 20, True),
        Route("wallex.rest", "wallex", RouteKind.REST_SNAPSHOT, 10, True),
    ))
    assert selector.next_route("nobitex", "nobitex.rest").route_id == "nobitex.poll"
    assert selector.next_route("nobitex", "nobitex.poll") is None
