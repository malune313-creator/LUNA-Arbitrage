import json
from decimal import Decimal as D

import pytest

from luna.market_constraints import normalize_limit_order
from luna.mvp.rules import load_verified_rules

# Observed in the Nobitex app (owner, 2026-11-28): 0.000001 BTC was refused, minimum 50,000 toman.
# Recorded BTCIRT last trade 170600000000 rial (2026-11-23 book).
BTC_PRICE_RIAL = D("170600000000")


def _rule(**over):
    m = {
        "symbol": "BTCIRT", "tick_size": "10", "step_size": "0.000001", "min_quantity": None,
        "min_notional": "500000",
        "verification": {"tick_size": "OPERATOR_CONFIRMED", "step_size": "OPERATOR_CONFIRMED",
                         "min_quantity": "VALUE_BASED_MINIMUM", "min_notional": "OPERATOR_CONFIRMED"},
        "source": "DECISION-8: owner 2026-11-28; minOrders from /v2/options; app check 2026-11-28",
    }
    m.update(over)
    return m


ACTIVATION = {"approved_by": "owner", "approved_on": "2026-11-28", "decision_id": "DECISION-8"}


def _load(tmp_path, markets, activation=ACTIVATION):
    doc = {"markets": markets}
    if activation is not None:
        doc["owner_activation"] = activation
    p = tmp_path / "rules.json"
    p.write_text(json.dumps(doc), encoding="utf-8")
    return load_verified_rules(p)


def test_value_based_market_loads_with_zero_base_minimum_and_value_minimum(tmp_path):
    rules = _load(tmp_path, [_rule()])
    c = rules["BTCIRT"]
    assert c.min_quantity == D("0")
    assert c.min_notional == D("500000")


def test_value_based_market_needs_verified_min_notional(tmp_path):
    bad = _rule(verification={"tick_size": "OPERATOR_CONFIRMED", "step_size": "OPERATOR_CONFIRMED",
                              "min_quantity": "VALUE_BASED_MINIMUM", "min_notional": "UNKNOWN"})
    assert _load(tmp_path, [bad]) == {}


def test_value_based_market_needs_a_source(tmp_path):
    assert _load(tmp_path, [_rule(source="")]) == {}


def test_observed_refusal_is_reproduced_by_the_value_check(tmp_path):
    c = _load(tmp_path, [_rule()])["BTCIRT"]
    # 0.000001 BTC: 170600 rial (about 17,060 toman) < 500000 rial -> refused, as in the app.
    with pytest.raises(ValueError, match="notional"):
        normalize_limit_order(BTC_PRICE_RIAL, D("0.000001"), c)


def test_smallest_quantity_above_value_minimum_is_accepted(tmp_path):
    c = _load(tmp_path, [_rule()])["BTCIRT"]
    # 0.000003 BTC: 511800 rial (about 51,180 toman) >= 500000 rial -> accepted.
    order = normalize_limit_order(BTC_PRICE_RIAL, D("0.000003"), c)
    assert order.quantity == D("0.000003")
    assert order.notional >= D("500000")


def test_derived_and_unknown_paths_are_unchanged(tmp_path):
    unknown = _rule(verification={"tick_size": "OPERATOR_CONFIRMED", "step_size": "OPERATOR_CONFIRMED",
                                  "min_quantity": "UNKNOWN", "min_notional": "OPERATOR_CONFIRMED"})
    assert _load(tmp_path, [unknown]) == {}


def test_value_based_market_is_excluded_without_owner_activation(tmp_path):
    # DECISION-8 gate: default off. A file without the owner approval block loads nothing.
    assert _load(tmp_path, [_rule()], activation=None) == {}


@pytest.mark.parametrize("block", [
    {"approved_by": "", "approved_on": "2026-11-28"},
    {"approved_by": "owner", "approved_on": "   "},
    {"approved_by": "owner"},
    {"approved_on": "2026-11-28"},
    "owner",
    None,
])
def test_incomplete_owner_activation_keeps_the_gate_closed(tmp_path, block):
    assert _load(tmp_path, [_rule()], activation=block) == {}


def test_activation_does_not_change_markets_with_a_verified_minimum(tmp_path):
    fixed = _rule(min_quantity="0.000001", verification={
        "tick_size": "OPERATOR_CONFIRMED", "step_size": "OPERATOR_CONFIRMED",
        "min_quantity": "OPERATOR_CONFIRMED", "min_notional": "OPERATOR_CONFIRMED"})
    assert "BTCIRT" in _load(tmp_path, [fixed], activation=None)
