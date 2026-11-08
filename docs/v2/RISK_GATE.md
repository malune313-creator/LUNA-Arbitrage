# Deterministic Paper Risk Gate

## Scope
The first risk module evaluates requested paper reservations against explicit
capital and inventory limits. It is a pure deterministic gate and has no
exchange access or live-order capability.

## Policy inputs
- max_cycle_capital: maximum sum of requested reservation amounts for one cycle
- max_total_capital: maximum sum of currently reserved plus requested amounts
- max_open_cycles: maximum concurrent active paper cycles
- max_asset_exposure: explicit cap for each asset

All monetary/quantity values use Decimal. Each asset's exposure is compared
only with its own same-asset limit. The module does not convert BTC, ETH, IRR
or other assets into a common numeraire; doing so requires a separately
validated valuation source and timestamp.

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
