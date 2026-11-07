# Market Precision and Minimum-Order Contract

## Purpose
Prevent theoretical arbitrage calculations from being treated as executable when
price/quantity increments or minimum order requirements make an order invalid.

## Inputs
`MarketConstraints` requires explicit `price_tick`, `quantity_step`,
`min_quantity`, and `min_notional` as Decimal values. Values must come from
verified exchange metadata or an explicitly versioned operator paper configuration.
Unknown values are not inferred from observed trades or symbol names.

## Normalization
The initial generic helper floors price and quantity to their increments and
then validates quantity and notional minima. This is a conservative arithmetic
primitive, not a complete order-side policy: buy/sell price rounding must be
selected by a side-aware order-intent layer before any future execution adapter.
No live order placement is implemented.

## Rejection rules
- Non-finite or non-positive input price/quantity: reject.
- Missing/zero tick or step: reject configuration.
- Rounded quantity below minimum: reject.
- Rounded price × rounded quantity below minimum notional: reject.

## Known limitations
- No live Nobitex market metadata has been verified in this module.
- No base/quote-specific precision, fee rounding, dynamic minimums, or order-side
  price policy is claimed.
- This module is not wired into cycle pricing or an executor yet.

## Acceptance tests
Unit tests cover increment flooring, post-rounding quantity minimum, notional
minimum, invalid increments, and non-finite input.
