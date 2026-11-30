from decimal import Decimal

import pytest

from luna.market_constraints import MarketConstraints, normalize_limit_order


D = Decimal


def constraints():
    return MarketConstraints(D("0.05"), D("0.001"), D("0.01"), D("10"))


def test_normalizes_down_to_explicit_increments():
    order = normalize_limit_order(D("12.349"), D("1.2349"), constraints())
    assert order.price == D("12.30")
    assert order.quantity == D("1.234")
    assert order.notional == D("15.17820")


def test_rejects_quantity_below_minimum_after_rounding():
    with pytest.raises(ValueError, match="quantity"):
        normalize_limit_order(D("100"), D("0.0099"), constraints())


def test_rejects_notional_below_minimum():
    with pytest.raises(ValueError, match="notional"):
        normalize_limit_order(D("2"), D("1"), constraints())


def test_requires_positive_increments():
    with pytest.raises(ValueError):
        MarketConstraints(D("0"), D("0.01"), D("0"), D("0"))


def test_rejects_non_finite_input():
    with pytest.raises(ValueError):
        normalize_limit_order(D("NaN"), D("1"), constraints())
