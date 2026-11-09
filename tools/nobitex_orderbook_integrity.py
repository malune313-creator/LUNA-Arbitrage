"""Deterministic validation helpers for Nobitex public order-book snapshots."""
from decimal import Decimal, InvalidOperation
import math


class OrderBookValidationError(ValueError):
    """Raised when an exchange order-book payload violates the expected contract."""


def _positive_decimal(value, field):
    try:
        number = Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError):
        raise OrderBookValidationError(f"{field} is not a valid decimal") from None
    if not number.is_finite() or number <= 0:
        raise OrderBookValidationError(f"{field} must be finite and greater than zero")
    return number


def _timestamp(payload):
    value = payload.get("lastUpdate")
    if isinstance(value, bool):
        raise OrderBookValidationError("lastUpdate must be a positive millisecond timestamp")
    try:
        number = int(value)
    except (TypeError, ValueError):
        raise OrderBookValidationError("lastUpdate must be a positive millisecond timestamp") from None
    if number <= 0 or str(number) != str(value).strip():
        raise OrderBookValidationError("lastUpdate must be a positive integer millisecond timestamp")
    return number


def validate_order_book(payload):
    """Validate full-book shape, positive levels, sorting, spread and exchange timestamp."""
    if not isinstance(payload, dict):
        raise OrderBookValidationError("order book must be a JSON object")
    if payload.get("status", "ok") != "ok":
        raise OrderBookValidationError("exchange status is not ok")

    timestamp = _timestamp(payload)
    parsed = {}
    for side in ("bids", "asks"):
        levels = payload.get(side)
        if not isinstance(levels, list) or not levels:
            raise OrderBookValidationError(f"{side} must be a non-empty array")
        parsed_levels = []
        for index, level in enumerate(levels):
            if not isinstance(level, (list, tuple)) or len(level) != 2:
                raise OrderBookValidationError(f"{side}[{index}] must be [price, quantity]")
            price = _positive_decimal(level[0], f"{side}[{index}].price")
            quantity = _positive_decimal(level[1], f"{side}[{index}].quantity")
            parsed_levels.append((price, quantity))
        parsed[side] = parsed_levels

    bid_prices = [price for price, _ in parsed["bids"]]
    ask_prices = [price for price, _ in parsed["asks"]]
    if any(left < right for left, right in zip(bid_prices, bid_prices[1:])):
        raise OrderBookValidationError("bids must be sorted by descending price")
    if any(left > right for left, right in zip(ask_prices, ask_prices[1:])):
        raise OrderBookValidationError("asks must be sorted by ascending price")
    if bid_prices[0] >= ask_prices[0]:
        raise OrderBookValidationError("best bid must be lower than best ask (uncrossed book)")

    return {
        "last_update": timestamp,
        "best_bid": str(bid_prices[0]),
        "best_ask": str(ask_prices[0]),
        "bid_levels": len(bid_prices),
        "ask_levels": len(ask_prices),
    }


def validate_snapshot_stream_continuity(rest_snapshot, websocket_publication):
    """Accept a full WS book only when its exchange timestamp is not older than REST."""
    rest = validate_order_book(rest_snapshot)
    stream = validate_order_book(websocket_publication)
    if stream["last_update"] < rest["last_update"]:
        raise OrderBookValidationError(
            "first WebSocket publication is older than REST snapshot; discard and resnapshot"
        )
    return {
        "rest_last_update": rest["last_update"],
        "stream_last_update": stream["last_update"],
        "timestamp_gap_ms": stream["last_update"] - rest["last_update"],
        "best_bid": stream["best_bid"],
        "best_ask": stream["best_ask"],
        "bid_levels": stream["bid_levels"],
        "ask_levels": stream["ask_levels"],
        "continuity": "timestamp_non_regression",
    }
