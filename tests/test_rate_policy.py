import re
from pathlib import Path

from luna.rate_policy import CLASSES, PRIVATE_QUERY, PUBLIC_MARKET_DATA, SPOT_ORDER_PLACEMENT

ROOT = Path(__file__).resolve().parent.parent


def test_owner_numbers_are_encoded_exactly():
    assert PUBLIC_MARKET_DATA.policy().max_requests == 60
    assert PUBLIC_MARKET_DATA.policy().window_seconds == 60.0
    assert PRIVATE_QUERY.policy().max_requests == 30
    assert SPOT_ORDER_PLACEMENT.policy().max_requests == 300
    assert SPOT_ORDER_PLACEMENT.policy().window_seconds == 600.0


def test_every_class_is_marked_owner_provided_not_verified():
    assert all(c.status == "OWNER_PROVIDED" for c in CLASSES.values())


def test_order_class_is_not_used_by_any_module():
    pattern = re.compile(r"SPOT_ORDER_PLACEMENT")
    hits = []
    for path in (ROOT / "src").rglob("*.py"):
        if path.name == "rate_policy.py":
            continue
        if pattern.search(path.read_text(encoding="utf-8")):
            hits.append(str(path))
    assert hits == [], f"order budget must not be used while live orders are disabled: {hits}"
