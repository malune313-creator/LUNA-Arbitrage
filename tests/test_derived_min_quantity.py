import json
from decimal import Decimal

import pytest

from luna.mvp.derived_min_quantity import (
    OWNER_MAX_REFERENCE_AGE_MS,
    DerivationError,
    decision_freshness,
    derive_min_quantity,
    reference_is_fresh,
)
from luna.mvp.rules import load_verified_rules

NOW = 1_795_000_000_000


def _market(**over):
    m = {
        "symbol": "BTCUSDT", "tick_size": "0.01", "step_size": "0.000001", "min_quantity": None,
        "min_notional": "0.5",
        "verification": {"tick_size": "OPERATOR_CONFIRMED", "step_size": "OPERATOR_CONFIRMED",
                         "min_quantity": "DERIVED_FROM_MIN_NOTIONAL", "min_notional": "OPERATOR_CONFIRMED"},
        "source": "DECISION-5: owner rule 2026-11-28; minOrders from /v2/options",
        "reference_price": "100000", "reference_price_observed_ms": NOW - 1_000,
    }
    m.update(over)
    return m


def _write(tmp_path, markets):
    p = tmp_path / "rules.json"
    p.write_text(json.dumps({"markets": markets}), encoding="utf-8")
    return p


def test_derivation_rounds_up_to_step_and_meets_min_notional():
    q = derive_min_quantity("0.5", "100000", "0.000001")
    # 0.5 / 100000 = 0.000005 exactly on the grid
    assert q == Decimal("0.000005")
    # 0.5 / 33333 is not on the grid: must round UP so value >= min_notional
    q2 = derive_min_quantity("0.5", "33333", "0.000001")
    assert q2 * Decimal("33333") >= Decimal("0.5")


@pytest.mark.parametrize("notional,price,step", [("0", "1", "1"), ("1", "-1", "1"), ("1", "1", "0"), ("x", "1", "1")])
def test_invalid_inputs_fail_closed(notional, price, step):
    with pytest.raises(DerivationError):
        derive_min_quantity(notional, price, step)


def test_freshness_window():
    assert reference_is_fresh(NOW - 1_000, NOW, 5_000) is True
    assert reference_is_fresh(NOW - 6_000, NOW, 5_000) is False  # stale
    assert reference_is_fresh(NOW + 1_000, NOW, 5_000) is False  # future-dated
    assert reference_is_fresh(NOW, NOW, 0) is False              # no window


def test_derived_market_excluded_without_now_or_max_age(tmp_path):
    p = _write(tmp_path, [_market()])
    assert load_verified_rules(p) == {}


def test_derived_market_accepted_when_reference_is_fresh(tmp_path):
    p = _write(tmp_path, [_market()])
    rules = load_verified_rules(p, now_ms=NOW, max_reference_age_ms=5_000)
    assert "BTCUSDT" in rules
    assert rules["BTCUSDT"].min_quantity == Decimal("0.000005")


def test_derived_market_excluded_when_reference_is_stale(tmp_path):
    p = _write(tmp_path, [_market(reference_price_observed_ms=NOW - 60_000)])
    assert load_verified_rules(p, now_ms=NOW, max_reference_age_ms=5_000) == {}


def test_derived_market_excluded_when_reference_missing(tmp_path):
    p = _write(tmp_path, [_market(reference_price=None)])
    assert load_verified_rules(p, now_ms=NOW, max_reference_age_ms=5_000) == {}


def test_derived_status_without_source_is_still_excluded(tmp_path):
    p = _write(tmp_path, [_market(source="")])
    assert load_verified_rules(p, now_ms=NOW, max_reference_age_ms=5_000) == {}


def test_unverified_min_quantity_status_remains_excluded(tmp_path):
    m = _market()
    m["verification"]["min_quantity"] = "UNKNOWN"
    p = _write(tmp_path, [m])
    assert load_verified_rules(p, now_ms=NOW, max_reference_age_ms=5_000) == {}


def test_owner_window_is_five_seconds():
    assert OWNER_MAX_REFERENCE_AGE_MS == 5_000


def test_decision_freshness_reasons():
    assert decision_freshness(NOW - 4_000, NOW) == (True, "OK")
    assert decision_freshness(NOW - 5_001, NOW) == (False, "REFERENCE_STALE")
    assert decision_freshness(NOW + 1, NOW) == (False, "REFERENCE_IN_FUTURE")
    assert decision_freshness(None, NOW) == (False, "REFERENCE_MISSING")
    assert decision_freshness(True, NOW) == (False, "REFERENCE_MISSING")
    assert decision_freshness(NOW - 1, None) == (False, "CLOCK_MISSING")
    assert decision_freshness(NOW - 1, NOW, 0) == (False, "WINDOW_INVALID")
