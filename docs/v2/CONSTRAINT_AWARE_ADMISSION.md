# Constraint-Aware Cycle Admission

evaluate_cycle_with_constraints requires explicit MarketConstraints for every market in the route. It runs freshness, liquidity and depth-aware pricing first, then validates the actual per-leg base quantity step, minimum base quantity and quote notional.

The price_tick is deliberately not applied to market-order book consumption. Applying a generic floor to a marketable price could change execution semantics; any future limit-order path must define side-aware rounding (buy price floor / sell price ceiling where that is the selected price-protection policy) and retest the executable price against the book.

The current output-asset proportional fee model means the quantity gate uses net base received on buy legs and input base on sell legs; quote notional uses quote input on buy legs and net quote output on sell legs. Exchange-specific minimum-notional valuation rules and fee-asset semantics still require verification.
