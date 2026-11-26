"""Operator-verified market rules for the paper path. Fail closed.

A market is executable only when its tick, step, minimum quantity and minimum notional are all
present in a rules file AND each carries a verification status of VERIFIED or OPERATOR_CONFIRMED.
Precision values, placeholders and UNKNOWN fields never qualify. A market also needs a non-empty
`source` text; without it the market is excluded.
"""
from __future__ import annotations

import json
from decimal import Decimal, InvalidOperation
from pathlib import Path

from luna.market_constraints import MarketConstraints
from luna.min_notional_floor import quote_of, strict_min_notional

ACCEPTED = frozenset({"VERIFIED", "OPERATOR_CONFIRMED"})
# min_notional is published in the official /v2/options minOrders field, so an official-documented
# status is accepted for it only. tick, step and min_quantity are not in the public docs.
ACCEPTED_BY_FIELD = {
    "tick_size": ACCEPTED,
    "step_size": ACCEPTED,
    "min_quantity": ACCEPTED,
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


def load_verified_rules(path: Path | None) -> dict[str, MarketConstraints]:
    """Symbols whose four rules are present, positive and verified. Everything else is excluded."""
    if path is None:
        return {}
    doc = json.loads(Path(path).read_text(encoding="utf-8"))
    out: dict[str, MarketConstraints] = {}
    for item in doc.get("markets", []):
        symbol = item.get("symbol")
        verification = item.get("verification") or {}
        values = {name: _dec(item.get(name)) for name in REQUIRED}
        if not symbol or any(v is None for v in values.values()):
            continue
        if values["tick_size"] <= 0 or values["step_size"] <= 0 or values["min_notional"] <= 0 or values["min_quantity"] < 0:
            continue
        if any(verification.get(name) not in ACCEPTED_BY_FIELD[name] for name in REQUIRED):
            continue
        # Every accepted rule needs a written source (order-form screenshot, support reply, or
        # official page with its date). The source text is not parsed; its presence is required.
        source = item.get("source")
        if not isinstance(source, str) or not source.strip():
            continue
        try:
            out[symbol] = MarketConstraints(values["tick_size"], values["step_size"],
                                            values["min_quantity"],
                                            strict_min_notional(quote_of(symbol), values["min_notional"]))
        except ValueError:
            continue
    return out
