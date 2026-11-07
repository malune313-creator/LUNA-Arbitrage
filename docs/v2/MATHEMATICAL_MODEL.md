# LUNA V2 — Mathematical and State Modeling
**Document ID:** LUNA-MOD-001  
**Version:** 0.1.0  
**Status:** DESIGN BASELINE — REQUIRES TEST VECTORS  
**Date:** 2026-11-08  
**Branch:** rebuild-v2

## 1. Modeling objective
Define the mathematical objects and state transitions required to evaluate Spot conversion cycles using executable order-book depth. This model is independent of any specific Python implementation. Exact fee rules and market precision remain externally sourced configuration, not assumptions.

## 2. Domain model

### Asset
An asset is a canonical currency/coin identifier. Asset identity must not be inferred from display names.

### Market
A market is an ordered pair (base, quote) with a canonical exchange symbol, status, price tick, base-quantity step, minimum quantity, minimum notional, and source/effective metadata for each constraint.

### OrderBook
An order book contains:
- bids: price/available base quantity, ordered from highest to lowest price.
- asks: price/available base quantity, ordered from lowest to highest price.
- exchange update timestamp, local receive timestamp, source, market ID, validation state and version.
All prices and quantities are Decimal.

### Directed conversion edge
Each active market creates up to two directed conversion edges:
- quote → base: buy base by spending quote against asks.
- base → quote: sell base against bids.
An edge is eligible only when market metadata and book state are valid.

### Cycle
A cycle is an ordered sequence of directed edges that starts and ends at the same asset. An arbitrage cycle contains 3, 4, or 5 directed conversion edges. Five is the hard maximum; cycles with 6 or more edges are invalid. Three-leg triangles are the baseline validation case, while four- and five-leg paths must pass the same independent mathematical, liquidity, risk and integration test gates before activation. A cycle must close back to its starting asset.

## 3. Executable conversion mathematics

Let market M have base asset B and quote asset Q.

### 3.1 Buy base (Q → B)
Input is quote amount X. Iterate asks in ascending price order. For each level i with price p_i and available base quantity q_i:
- remaining quote R starts at X.
- affordable base at this level is R / p_i.
- acquired base a_i = min(q_i, R / p_i).
- quote consumed c_i = a_i × p_i.
- update R = R - c_i.
Stop when R is zero or ask depth is exhausted.

Gross base output:
B_gross = Σ a_i

Unspent quote:
Q_residual = X - Σ c_i

If depth is exhausted while R > 0, the conversion is not fully executable for input X. The engine may evaluate a smaller input, but must recompute the complete cycle at that size.

### 3.2 Sell base (B → Q)
Input is base amount X. Iterate bids in descending price order. For each level i:
- remaining base R starts at X.
- sold base s_i = min(q_i, R).
- quote received v_i = s_i × p_i.
- update R = R - s_i.
Stop when R is zero or bid depth is exhausted.

Gross quote output:
Q_gross = Σ v_i

If R > 0 after depth is exhausted, the conversion is not fully executable for input X.

## 4. Fee model
Fee behavior must be represented as a versioned rule, not hardcoded into the market direction. The model must support:
- fee rate and effective period;
- maker/taker classification (initial paper baseline should use a conservative taker assumption unless evidence justifies otherwise);
- fee asset: input asset, output asset, quote asset, base asset, or explicitly specified third asset;
- fee rounding and minimum fee behavior;
- account tier/discount source and effective date.

For a simple proportional fee charged from received output:
output_net = output_gross × (1 - fee_rate)

For a fee charged from input:
input_available = input_gross × (1 - fee_rate)

These formulas are illustrative only. The adapter/configuration must encode the verified exchange fee semantics. If fee currency or timing is unknown, candidate state is HOLD/REJECT.

## 5. Precision and minimum constraints
- Convert source strings to Decimal exactly.
- Quantities and prices must be quantized using market-specific increments and a documented rounding direction.
- Never round a quantity upward beyond available balance or order-book depth.
- Minimum quantity and minimum notional are checked after the exact fee/rounding sequence required by the market.
- A cycle is valid only if every leg satisfies all constraints.
- If any required precision or minimum field is unknown, no ACCEPT decision is permitted.

## 6. Cycle composition
For cycle C with edges e1...en and initial amount x0:
x1 = e1(x0)
x2 = e2(x1)
...
xn = en(x[n-1])

The cycle closes only if asset(xn) equals asset(x0). Net result in the start asset:
profit = xn - x0
ROI = profit / x0

Gross and net results must be reported separately. Every edge calculation must include fee, depth consumed, rounding, residuals and data provenance. A positive theoretical product of top-of-book rates is not sufficient evidence of an executable cycle.

## 7. Sizing and depth
A cycle's executable size is constrained by the tightest leg after converting balances and depth into the appropriate asset units. Because downstream input amounts depend on upstream fills and fees, size selection must evaluate the entire cycle, not independently maximize each leg.

Initial implementation strategy:
1. Use a configured finite set of candidate start sizes or a bounded deterministic search.
2. Simulate every leg sequentially against the same immutable snapshot set.
3. Reject any candidate with insufficient depth or a market constraint violation.
4. Recompute all legs whenever the starting size changes.
5. Select the best candidate only under an explicit deterministic objective and risk policy.
6. Do not assume monotonic net profitability without proving it for the implemented fee/rounding/depth model.

## 8. Market-data synchronization model
Each market book has a state:
- UNAVAILABLE: no usable book.
- VALID: snapshot/update state satisfies schema and freshness rules.
- STALE: age exceeds configured threshold.
- DESYNCHRONIZED: continuity cannot be trusted.
- INVALID: malformed, crossed, or internally inconsistent.

A multi-leg opportunity may be evaluated only from a snapshot set where every book is VALID and the maximum timestamp skew is within an explicitly configured threshold. Since WebSocket order-book channels may publish only on change, local receive time and exchange lastUpdate must both be retained; absence of a new publication alone does not establish freshness.

## 9. Paper-cycle state machine
Cycle states:
- CREATED
- VALIDATED
- RESERVED
- LEG_1_PARTIAL / LEG_1_FILLED
- LEG_2_PARTIAL / LEG_2_FILLED
- LEG_3_PARTIAL / LEG_3_FILLED
- COMPLETED
- INCOMPLETE
- REJECTED
- ABORTED

Rules:
- A transition must be explicit and persisted.
- A leg cannot be marked filled beyond the simulated available depth.
- A partial fill updates portfolio balances and residual inventory immediately.
- A later leg rejection does not roll back a prior simulated fill; it creates an INCOMPLETE cycle and an exposure record.
- COMPLETED is allowed only when all required legs satisfy completion and cycle closure rules.
- Restart recovery must load persisted state and must not infer missing fills.

## 10. Deterministic decision model
Candidate evaluation uses an ordered set of gates:
1. Required books VALID and within freshness/skew limits.
2. Market identities and constraints complete.
3. Cycle path valid and bounded.
4. Every leg executable for the candidate size.
5. Fee assumptions explicit and current.
6. Precision/minimum rules pass.
7. Net result positive after all modeled costs and conservative stress assumptions.
8. Portfolio/risk admission passes.
9. Capital reservation is conflict-free.

Decision output contains ACCEPT, REJECT or HOLD plus stable reason codes. Candidate ranking uses a versioned policy; ties are resolved deterministically by canonical cycle representation.

## 11. Required mathematical test vectors
- Buy across one ask level and across multiple ask levels.
- Sell across one bid level and across multiple bid levels.
- Exact-depth fill and insufficient-depth rejection.
- Fee deducted from received asset and fee deducted from input asset.
- Fee charged in third asset with insufficient fee balance.
- Quantity/price quantization at exact step and just below/above step.
- Minimum quantity and minimum notional boundary cases.
- Three-leg cycle with positive, zero and negative net result.
- Residual quote/base balances after partial depth consumption.
- Identical replay input/config yields byte-for-byte stable decision fields.

## 12. Stage 6 status
**IMPLEMENTED BUT NOT VALIDATED.** Core mathematical and state models are specified. Formula correctness must be confirmed through independently calculated test vectors and verified Nobitex fee/precision semantics before implementation acceptance.


## 10. Cycle length and repeat-entry semantics

### 10.1 Maximum cycle length
Let a cycle be C = (e_1, e_2, ..., e_n). The supported domain is:
- n ∈ {3, 4, 5}
- n ≤ 5 is a hard system invariant.
- The output asset of each edge must equal the input asset of the next edge.
- The final output asset must equal the initial input asset.
- Every edge must map to an active market and a valid conversion direction.
- Intermediate-asset repetition is rejected in the baseline cycle finder to avoid loops that are not useful simple cycles.

Three-leg cycles are the first validation target. Four- and five-leg cycles are supported by the model but are enabled only after their test and resource budgets are approved.

### 10.2 Re-entry after a completed cycle
A completed cycle does not permanently blacklist its route. If the same route and similar profitability characteristics appear again, LUNA may create a new independent candidate and may enter it again.

Re-entry is permitted only when:
1. The previous cycle is in a terminal COMPLETED state, or any residual exposure from an incomplete cycle has been explicitly reconciled.
2. A fresh, valid, synchronized set of order books is captured for all legs.
3. The entire cycle is recalculated from the new snapshot, including depth, fees, precision, minimums, slippage assumptions and net return.
4. The candidate passes current risk, capital, inventory and exposure checks.
5. No active execution already owns the same opportunity instance or reserved capital.

A repeated route is not proof that the old price edge still exists. LUNA must never reuse a previous calculation or fill estimate as the basis for a new entry.

### 10.3 Identity and deduplication
Separate these concepts:
- Route identity: canonical ordered cycle path (with direction).
- Opportunity instance identity: route identity + snapshot/book versions + config/model version.
- Execution identity: unique ID for one admitted paper execution.

Deduplication may suppress duplicate processing of the same opportunity instance, but must not suppress a later opportunity instance merely because it uses the same route. A cooldown, if configured, is a finite explicit admission policy, not a permanent route blacklist.

## 11. State transition constraints for repeated cycles
- A cycle execution may transition to COMPLETED only after all required legs have met their completion conditions and final portfolio accounting is recorded.
- A completed route may return as a fresh candidate with a new opportunity and execution ID.
- An INCOMPLETE cycle retains its residual balances and exposure. It cannot be treated as a completed prior run or silently restarted from the original capital.
- Capital reservation is scoped to an execution instance and released only according to the terminal-state and accounting rules.
