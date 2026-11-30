"""Explicit market precision and minimum-order validation.

All increments and limits must come from verified exchange metadata or an
operator-supplied paper configuration. Missing metadata is never guessed.
"""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, ROUND_DOWN


@dataclass(frozen=True, slots=True)
class MarketConstraints:
    price_tick: Decimal
    quantity_step: Decimal
    min_quantity: Decimal
    min_notional: Decimal

    def __post_init__(self) -> None:
        for name in ("price_tick", "quantity_step", "min_quantity", "min_notional"):
            value = getattr(self, name)
            if not value.is_finite() or value < 0:
                raise ValueError(f"{name} must be finite and non-negative")
        if self.price_tick == 0 or self.quantity_step == 0:
            raise ValueError("price_tick and quantity_step must be positive")


@dataclass(frozen=True, slots=True)
class NormalizedOrder:
    price: Decimal
    quantity: Decimal
    notional: Decimal


def _floor_to_increment(value: Decimal, increment: Decimal) -> Decimal:
    if not value.is_finite() or value <= 0:
        raise ValueError("value must be finite and positive")
    units = (value / increment).to_integral_value(rounding=ROUND_DOWN)
    return units * increment


def normalize_limit_order(
    price: Decimal, quantity: Decimal, constraints: MarketConstraints
) -> NormalizedOrder:
    """Round price and quantity down; reject orders below explicit minima.

    Rounding down is conservative for both buy and sell limit prices only
    when the caller's side-specific policy permits it. This generic helper
    therefore requires the caller to supply already side-safe price intent.
    """
    normalized_price = _floor_to_increment(price, constraints.price_tick)
    normalized_quantity = _floor_to_increment(quantity, constraints.quantity_step)
    notional = normalized_price * normalized_quantity
    if normalized_quantity < constraints.min_quantity:
        raise ValueError("normalized quantity is below market minimum")
    if notional < constraints.min_notional:
        raise ValueError("normalized notional is below market minimum")
    return NormalizedOrder(normalized_price, normalized_quantity, notional)
