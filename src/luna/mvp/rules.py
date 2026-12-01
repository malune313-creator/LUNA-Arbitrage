"""Operator-verified market rules for the paper path. Fail closed.

A market is executable only when its tick, step, minimum quantity and minimum notional are all
present in a rules file AND each carries a verification status of VERIFIED or OPERATOR_CONFIRMED.
Precision values, placeholders and UNKNOWN fields never qualify. A market also needs a non-empty
`source` text; without it the market is excluded.

Owner decision DECISION-8 (2026-11-28): `min_quantity` may carry status VALUE_BASED_MINIMUM. Nobitex's
official minimum is a value (minOrders), so no base-quantity minimum is required; min_notional is enforced.

Exception (owner rule, 2026-11-28): `min_quantity` may carry status DERIVED_FROM_MIN_NOTIONAL. Its
value is then computed from min_notional and a reference price that must be fresh at load time, see
`luna.mvp.derived_min_quantity`. It is excluded unless the caller passes `now_ms` and
`max_reference_age_ms`. Nothing is derived by default.
"""
from __future__ import annotations

import json
from decimal import Decimal, InvalidOperation
from pathlib import Path

from luna.market_constraints import MarketConstraints
from luna.min_notional_floor import quote_of, min_notional_for
from luna.mvp.derived_min_quantity import DERIVED_STATUS, DerivationError, derive_min_quantity, reference_is_fresh

ACCEPTED = frozenset({"VERIFIED", "OPERATOR_CONFIRMED"})
# min_notional is published in the official /v2/options minOrders field, so an official-documented
# status is accepted for it only. tick, step and min_quantity are not in the public docs.
VALUE_BASED_STATUS = "VALUE_BASED_MINIMUM"  # DECISION-8: the official minimum is a value, not a base quantity
ACCEPTED_BY_FIELD = {
    "tick_size": ACCEPTED,
    "step_size": ACCEPTED,
    "min_quantity": ACCEPTED | {DERIVED_STATUS, VALUE_BASED_STATUS},
    "min_notional": ACCEPTED | {"OFFICIAL_DOCUMENTED"},
}
REQUIRED = tuple(ACCEPTED_BY_FIELD)


def _dec(value) -> Decimal | None:
    if value is None:
        return None
    try:
        d = Decimal(str(value))
    except (InvalidOperation, ValueError):
        return None
    return d if d.is_finite() else None


ACTIVATION_KEY = "owner_activation"


def owner_activation_present(doc: dict) -> bool:
    """True only when the file carries an owner approval block with a name and a date.

    Gate for VALUE_BASED_MINIMUM markets (DECISION-8). Default off: a draft file, or a file without this
    block, keeps those markets excluded. The block is written by the owner, never by the code.
    """
    block = doc.get(ACTIVATION_KEY)
    if not isinstance(block, dict):
        return False
    approved_by = block.get("approved_by")
    approved_on = block.get("approved_on")
    return (isinstance(approved_by, str) and bool(approved_by.strip())
            and isinstance(approved_on, str) and bool(approved_on.strip()))


def load_verified_rules(path: Path | None, *, now_ms: int | None = None,
                        max_reference_age_ms: int | None = None) -> dict[str, MarketConstraints]:
    """Symbols whose four rules are present, positive and verified. Everything else is excluded."""
    if path is None:
        return {}
    doc = json.loads(Path(path).read_text(encoding="utf-8"))
    return parse_verified_rules(doc, now_ms=now_ms, max_reference_age_ms=max_reference_age_ms)


def parse_verified_rules(doc: object, *, now_ms: int | None = None,
                         max_reference_age_ms: int | None = None) -> dict[str, MarketConstraints]:
    """Apply the runtime rule checks to a decoded document."""
    if not isinstance(doc, dict):
        return {}
    items = doc.get("markets")
    if not isinstance(items, list):
        return {}
    activated = owner_activation_present(doc)
    out: dict[str, MarketConstraints] = {}
    for item in items:
        if not isinstance(item, dict):
            continue
        symbol = item.get("symbol")
        verification = item.get("verification")
        if not isinstance(symbol, str) or not symbol or not isinstance(verification, dict):
            continue
        if any(not isinstance(verification.get(name), str)
               or verification[name] not in ACCEPTED_BY_FIELD[name] for name in REQUIRED):
            continue
        if verification.get("min_quantity") == VALUE_BASED_STATUS and not activated:
            continue  # DECISION-8 gate: off until the owner approval block is in the file
        # Every accepted rule needs a written source (order-form screenshot, support reply, or
        # official page with its date). The source text is not parsed; its presence is required.
        source = item.get("source")
        if not isinstance(source, str) or not source.strip():
            continue
        values = {name: _dec(item.get(name)) for name in REQUIRED if name != "min_quantity"}
        if any(v is None for v in values.values()):
            continue
        if values["tick_size"] <= 0 or values["step_size"] <= 0 or values["min_notional"] <= 0:
            continue
        if verification.get("min_quantity") == VALUE_BASED_STATUS:
            # DECISION-8: no base-quantity minimum. The order value check (min_notional) still applies in
            # pricing and normalisation, and quantity is still floored to the step.
            min_quantity = Decimal("0")
        elif verification.get("min_quantity") == DERIVED_STATUS:
            min_quantity = _derived_min_quantity(item, values["step_size"], now_ms, max_reference_age_ms)
            if min_quantity is None:
                continue
        else:
            min_quantity = _dec(item.get("min_quantity"))
            if min_quantity is None or min_quantity < 0:
                continue
        try:
            out[symbol] = MarketConstraints(values["tick_size"], values["step_size"], min_quantity,
                                            min_notional_for(quote_of(symbol), values["min_notional"]))
        except ValueError:
            continue
    return out


def _derived_min_quantity(item: dict, step: Decimal, now_ms: int | None,
                          max_age_ms: int | None) -> Decimal | None:
    """Derived base minimum, or None when the reference is missing, stale or the inputs are invalid."""
    if now_ms is None or max_age_ms is None:
        return None  # derivation is off unless the caller sets both
    observed = item.get("reference_price_observed_ms")
    if not reference_is_fresh(observed, now_ms, max_age_ms):
        return None
    try:
        return derive_min_quantity(item.get("min_notional"), item.get("reference_price"), step)
    except DerivationError:
        return None
