import re
from pathlib import Path

from luna.rate_policy import (
    SPOT_ORDER_PER_MINUTE_AVERAGE,
    CANDLES_MAX_PER_REQUEST,
    LIMITS,
    MARKET_STATS,
    ORDER_BOOK,
    PUBLIC_TOTAL_PER_MINUTE,
    RECENT_TRADES,
    SPOT_ORDER_PLACEMENT,
    WS_MAX_CONNECTIONS_PER_IP,
)

ROOT = Path(__file__).resolve().parent.parent


def test_table_values_are_encoded_exactly():
    assert ORDER_BOOK.policy().max_requests == 300 and ORDER_BOOK.policy().window_seconds == 60.0
    assert RECENT_TRADES.policy().max_requests == 60
    assert MARKET_STATS.policy().max_requests == 20
    assert SPOT_ORDER_PLACEMENT.policy().max_requests == 300 and SPOT_ORDER_PLACEMENT.policy().window_seconds == 600.0
    assert CANDLES_MAX_PER_REQUEST == 500
    assert WS_MAX_CONNECTIONS_PER_IP == 100


def test_service_total_is_stricter_than_order_book_limit():
    assert PUBLIC_TOTAL_PER_MINUTE <= ORDER_BOOK.max_requests
    assert all(e.status == "OWNER_PROVIDED" for e in LIMITS.values())


def test_order_placement_is_not_used_by_any_module():
    pattern = re.compile(r"SPOT_ORDER_PLACEMENT")
    hits = [str(p) for p in (ROOT / "src").rglob("*.py")
            if p.name != "rate_policy.py" and pattern.search(p.read_text(encoding="utf-8"))]
    assert hits == [], f"order budget must not be used while live orders are disabled: {hits}"


def test_order_placement_average_is_thirty_per_minute_and_window_is_ten_minutes():
    from luna.rate_policy import SPOT_ORDER_PLACEMENT
    assert SPOT_ORDER_PLACEMENT.max_requests / (SPOT_ORDER_PLACEMENT.window_seconds / 60) == SPOT_ORDER_PER_MINUTE_AVERAGE
