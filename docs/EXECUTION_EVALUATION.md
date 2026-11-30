# Execution evaluation (screening vs. execution realism)

Status: implemented and tested with synthetic data. No profitability claim is made from it. Real evidence requires RECORDED history (see below).

## Layers
1. **Screening** (`stepped_pricing.price_cycle_stepped`): one snapshot, depth-walked, step-aligned, fee on output. Output label: SCREENED.
2. **Execution evaluation** (`execution_eval.py`):
   - `priced_with_latency`: leg i is sent at `t0 + i * latency` and priced on the snapshot visible at that time. No lookahead. Snapshots older than `max_age_ms` raise.
   - `unwind_after_failure`: if the cycle stops after k filled legs, the held asset is sold back to the origin through one direct market. Conservative: unspent residue counts as zero recovery; no direct market or insufficient depth means the loss is unknown and the route is rejected (`UNWIND_UNAVAILABLE`).
   - `evaluate_execution`: rejects with a reason when the route is infeasible at the required latency (`INFEASIBLE_AT_REQUIRED_LATENCY`), unprofitable at that latency (`UNPROFITABLE_AT_LATENCY`), above the unwind-loss ratio (`UNWIND_RISK_EXCEEDED`), above an optional per-leg slippage cap (`SLIPPAGE_EXCEEDED`, or `SLIPPAGE_UNMEASURABLE`).
   - `persistence`: how long a profitable state lasts at a given latency. Reports profitable fraction, run durations, and the upper median of uncensored runs.
3. **Paper runner hook**: `run_paper_session(..., execution_check=fn)`. `fn(cycle, amount)` returns a reason or None. Off by default.

## Evidence tiers
- `RECORDED` history -> `REPLAYED`. Only this tier may be reported as evidence.
- `SYNTHETIC` history -> `SIMULATED`. Proves code paths only.

## Not modeled (known optimism)
- Partial fills on any leg (every leg is assumed fully filled at the visible depth).
- Queue or order-book reaction to our own orders (taker-only, small size assumed).
- Transfer, rebalancing, and funding costs.
- Fees other than a uniform `fee_rate` per market (UNVERIFIED, D3).

## Inputs that are operator choices, not facts (see docs/UNVERIFIED.md)
- `required_latency_ms`, `latency_grid_ms`, `max_age_ms`, `max_unwind_loss_ratio`, `max_slippage_bps`.
