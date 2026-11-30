"""Minimum base quantity derived from the published minimum order value. Paper path only. Fail closed.

Owner rule (2026-11-28): Nobitex publishes `minOrders` as a minimum order VALUE in the quote asset
(rial or tether), not as a minimum base quantity. Where no official base minimum exists, the base
minimum is derived as

    min_quantity = ceil_to_step(min_notional / reference_price, quantity_step)

and is labelled DERIVED_FROM_MIN_NOTIONAL. It is never presented as an official Nobitex value.

The reference price must be fresh at evaluation time. A stale, missing or future-dated price makes
the derivation fail, and the market stays excluded.
"""
from __future__ import annotations

from decimal import Decimal, ROUND_CEILING, InvalidOperation

DERIVED_STATUS = "DERIVED_FROM_MIN_NOTIONAL"
# Owner decision DECISION-7 (2026-11-28): maximum age of the reference price, at most 5 seconds.
# Recorded here only. The service does not use it yet, so no market is derived in production.
OWNER_MAX_REFERENCE_AGE_MS = 5_000


class DerivationError(ValueError):
    """The derivation cannot be trusted. The caller must exclude the market."""


def _positive(value: object, name: str) -> Decimal:
    try:
        d = Decimal(str(value))
    except (InvalidOperation, ValueError) as exc:
        raise DerivationError(f"{name}: not a decimal: {value!r}") from exc
    if not d.is_finite() or d <= 0:
        raise DerivationError(f"{name}: must be a positive finite number")
    return d


def reference_is_fresh(observed_ms: int, now_ms: int, max_age_ms: int) -> bool:
    """True when the reference observation is not in the future and not older than max_age_ms."""
    if not isinstance(observed_ms, int) or not isinstance(now_ms, int) or not isinstance(max_age_ms, int):
        return False
    if max_age_ms <= 0:
        return False
    age = now_ms - observed_ms
    return 0 <= age <= max_age_ms


def derive_min_quantity(min_notional: object, reference_price: object, quantity_step: object) -> Decimal:
    """Smallest base quantity, on the step grid, whose value at the reference price meets min_notional.

    Rounds UP so the derived minimum never understates the minimum order value.
    """
    notional = _positive(min_notional, "min_notional")
    price = _positive(reference_price, "reference_price")
    step = _positive(quantity_step, "quantity_step")
    raw = notional / price
    steps = (raw / step).to_integral_value(rounding=ROUND_CEILING)
    result = steps * step
    if result <= 0:
        raise DerivationError("derived minimum is not positive")
    return result


def decision_freshness(observed_ms: object, now_ms: object, max_age_ms: object = OWNER_MAX_REFERENCE_AGE_MS) -> tuple[bool, str]:
    """Per-decision freshness verdict with a reason code. Pure function; not wired into the live path yet.

    Returns (True, "OK") only when the reference is present, not future-dated and not older than the window.
    """
    if not isinstance(observed_ms, int) or isinstance(observed_ms, bool):
        return False, "REFERENCE_MISSING"
    if not isinstance(now_ms, int) or isinstance(now_ms, bool):
        return False, "CLOCK_MISSING"
    if not isinstance(max_age_ms, int) or isinstance(max_age_ms, bool) or max_age_ms <= 0:
        return False, "WINDOW_INVALID"
    age = now_ms - observed_ms
    if age < 0:
        return False, "REFERENCE_IN_FUTURE"
    if age > max_age_ms:
        return False, "REFERENCE_STALE"
    return True, "OK"
