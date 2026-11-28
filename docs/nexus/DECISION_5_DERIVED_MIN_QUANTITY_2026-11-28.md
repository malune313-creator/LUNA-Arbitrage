# DECISION-5 — Derived minimum base quantity (owner, 2026-11-28)

Owner decision: where Nobitex publishes no minimum base quantity, `min_quantity` may be derived from the
published minimum order value and a fresh reference price:

    min_quantity = ceil_to_step(min_notional / reference_price, quantity_step)

Status label: `DERIVED_FROM_MIN_NOTIONAL`. It is never presented as an official Nobitex value.

## Facts behind the decision
- `/v2/options` publishes `minOrders` in the quote asset (rial `500000`, USDT `0.5`), not as a base minimum.
- No official base minimum was found (docs-api repo checked; issue #301 has none).
- The owner accepted the derivation on 2026-11-28 with the label above.

## What is implemented (paper path only)
- `src/luna/mvp/derived_min_quantity.py`: derivation (rounds UP so the value never falls below min notional),
  freshness check (no future data, no data older than the window).
- `src/luna/mvp/rules.py`: accepts the derived status only when the caller passes `now_ms` and
  `max_reference_age_ms`, and the item carries `reference_price`, `reference_price_observed_ms` and a source.
  Without both, the market stays excluded.
- `tests/test_derived_min_quantity.py`: 13 tests. Full suite: 586 passed.

## Not yet active (fail closed by design)
- The live service calls `load_verified_rules(path)` without `now_ms` or a freshness window, so derived
  markets remain excluded and **zero markets are executable** until both are wired.
- Open owner parameter: `max_reference_age_ms` (maximum age of the reference price). No value is set.
- Wiring requires a re-check at every decision, not only at startup, because a price can age after load.
  This is not implemented yet and must be done before activation.

## Limits
- A derived minimum is an approximation. Nobitex may reject orders below its own rule.
- No profit claim follows from this decision.
