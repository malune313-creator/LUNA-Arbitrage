# Deterministic Paper Risk Gate

## Scope
The first risk module evaluates requested paper reservations against explicit
capital and inventory limits. It is a pure deterministic gate and has no
exchange access or live-order capability.

## Policy inputs
- accounting_asset: the explicit numeraire used for capital caps (IRR in the current LUNA contract)
- max_cycle_capital: maximum requested amount in the accounting asset for one cycle
- max_total_capital: maximum currently reserved plus requested amount in the accounting asset
- max_open_cycles: maximum concurrent active paper cycles
- max_asset_exposure: explicit cap for each asset

All monetary/quantity values use Decimal. Capital caps are evaluated only in
the configured accounting asset; the candidate must include a reservation for
that asset or the result is HOLD. Each other asset's exposure is compared only
with its own same-asset inventory limit. Unlike asset quantities are never
summed together or implicitly converted. A broader portfolio valuation cap
requires a separately validated valuation source and timestamp.

## Decisions
- ACCEPT: every configured cap passes
- REJECT: one or more explicit numerical limits are breached
- HOLD: risk policy is missing or an asset has no explicit exposure cap

Results include stable reason codes and human-readable explanations.
Malformed numeric inputs raise ValueError rather than being silently accepted.

## Limitations
This gate does not itself reserve capital. Call it before PaperPortfolio.reserve_many,
then reserve atomically; a race or insufficient balance must still be handled by
the portfolio transaction. Current exposure inputs must be derived from active
reservations, not stale dashboard values. This first version does not model
mark-to-market valuation, drawdown, realized P&L, VaR, stop-loss or execution
latency risk.

## Validation
Unit tests cover accept, cycle/aggregate/asset caps, active-cycle limit, missing
policy, missing asset limit and invalid numeric inputs.
