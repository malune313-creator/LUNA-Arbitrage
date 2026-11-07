from decimal import Decimal
import pytest
from luna.market_data_validation import BookFreshnessPolicy, validate_book_freshness
from luna.orderbook import Level, OrderBook

def book(symbol, exchange_ms, received_ms):
    return OrderBook(symbol, (Level(Decimal("99"), Decimal("5")),), (Level(Decimal("101"), Decimal("5")),), exchange_ms, received_ms)

def policy():
    return BookFreshnessPolicy(1_000, 2_000, 250)

def test_accepts_fresh_synchronized_books():
    result = validate_book_freshness({"A": book("A", 9900, 9950), "B": book("B", 9800, 9940)}, policy(), now_ms=10000)
    assert result.accepted and result.reasons == ()
    assert result.cross_book_skew_ms == 100

def test_rejects_stale_received_book():
    result = validate_book_freshness({"A": book("A", 9900, 8000)}, policy(), now_ms=10000)
    assert "A:received_book_stale" in result.reasons

def test_rejects_stale_exchange_timestamp():
    result = validate_book_freshness({"A": book("A", 7000, 9900)}, policy(), now_ms=10000)
    assert "A:exchange_book_stale" in result.reasons

def test_rejects_future_timestamps():
    result = validate_book_freshness({"A": book("A", 10001, 10002)}, policy(), now_ms=10000)
    assert "A:received_timestamp_in_future" in result.reasons
    assert "A:exchange_timestamp_in_future" in result.reasons

def test_rejects_cross_book_skew():
    result = validate_book_freshness({"A": book("A", 9900, 9950), "B": book("B", 9600, 9950)}, policy(), now_ms=10000)
    assert "cross_book_timestamp_skew_exceeded" in result.reasons

def test_empty_books_rejected():
    result = validate_book_freshness({}, policy(), now_ms=10000)
    assert not result.accepted and result.reasons == ("no_order_books",)

def test_negative_policy_limit_rejected():
    with pytest.raises(ValueError):
        BookFreshnessPolicy(-1, 1, 1)
