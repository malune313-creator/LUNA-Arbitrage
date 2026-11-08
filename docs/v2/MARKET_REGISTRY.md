# Normalized Market Registry Contract

## Purpose
Provide a deterministic, exchange-neutral representation of market metadata
for graph construction, pricing and paper admission. Exchange-specific parsing
belongs in adapters; the registry never guesses missing values.

## Required normalized fields
- symbol, base asset, quote asset
- Spot/derivative classification and active status
- fee rate
- price tick, quantity step, minimum quantity and minimum notional
- provenance/source label for the metadata snapshot

## Eligibility
A market is eligible only when it is active Spot and every required fee and
constraint field is explicitly present. Unknown values are never replaced with
zero, defaults, inferred precision or assumed fee tiers.

MarketMetadata.to_market_spec() rejects unknown fees and inactive/non-Spot
markets. to_constraints() rejects missing precision/minimum fields.
MarketRegistry rejects duplicate symbols and exposes deterministic sorted
snapshots, eligible markets, pricing specs and constraints.

## Scope and limitations
- This is a normalized registry model, not a Nobitex market-discovery client.
- No official exchange fee tier or market precision is asserted here.
- The source field records provenance text; it does not independently prove
  authenticity or freshness.
- Fee semantics remain limited to output-asset proportional fees. Other fee
  assets, fixed/minimum fees and discounts remain unsupported.
- Market freshness/versioning and atomic hot-reload remain future integration work.

## Validation
Unit tests cover eligibility, missing fee/precision, inactive and non-Spot
markets, duplicate symbols and invalid fee values. CI evidence is recorded in
DELIVERY_STATUS.md after workflow completion.
