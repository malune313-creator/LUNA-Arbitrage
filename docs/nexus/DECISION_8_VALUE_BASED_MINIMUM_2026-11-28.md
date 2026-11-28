# DECISION-8 — Value-based minimum replaces the base-quantity minimum (owner, 2026-11-28)

Owner decision: the minimum order is a VALUE (`minOrders`: 500,000 rial = 50,000 toman, and 0.5 USDT).
No separate base-quantity minimum is required. Status label: `VALUE_BASED_MINIMUM`.

## Evidence
- Owner, Nobitex app, 2026-11-28: 0.000001 BTC was refused with a minimum of 50,000 toman.
- Recorded BTCIRT last trade 170,600,000,000 rial (book of 2026-11-23). At that price 0.000001 BTC is
  170,600 rial (about 17,060 toman): below the minimum, so refused. The app's behaviour matches.
- At the same price, 0.000003 BTC is 511,800 rial (about 51,180 toman): above the minimum.

## Rule
- `min_quantity` is set to 0 for markets with `VALUE_BASED_MINIMUM`.
- `min_notional` (minOrders) is enforced in `normalize_limit_order` and in the stepped pricing checks.
- Quantity is still floored to the step.
- `min_notional` must be verified (OPERATOR_CONFIRMED or OFFICIAL_DOCUMENTED) and the market needs a source, as before.

## What is implemented
- `src/luna/mvp/rules.py`: accepts `VALUE_BASED_MINIMUM` for `min_quantity`.
- `tests/test_value_based_minimum.py`: 6 tests, including reproduction of the app refusal.
- Full suite: 602 passed.

## Not done (needs separate owner approval)
- No rules file has been written to production. Activation means pointing the service's market rules
  path at a rules document with `VALUE_BASED_MINIMUM` and a source. That changes paper eligibility on the
  live service, so it waits for the owner's explicit go-ahead.
- Per-decision freshness and the slippage/recurrence gates are still not wired (see ISSUE-001).

## Limits
- The price changes; the minimum quantity in base currency changes with it. The value check is exact.
- A market that passes this check is not guaranteed to fill. Nobitex may still refuse the order.
- No profit claim follows from this decision.
