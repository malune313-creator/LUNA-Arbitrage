# LUNA — Repository Audit and Gap Analysis (Part 14)

Date: 2026-11-20
Scope audited: branch `origin/rebuild-v2` (Python package `src/luna`, 117 offline tests, all passing locally). Other branches (`test/nobitex-live-connectivity`, `main`) were reviewed only for the WebSocket and bridge parts.
Status: audit only. No code was changed. Approval is required before any consequential change.

## A. Architecture as understood
- **Purpose:** single-exchange (Nobitex Spot) research and paper-trading engine. It finds closed conversion cycles, prices them against order-book depth, applies risk and liquidity admission, and records paper results.
- **Anchors:** IRR and USDT are separate assets. The design goal is to evaluate IRR-origin, USDT-origin and cross-anchor cycles separately and never to combine balances without an explicit conversion path.
- **Pipeline (as implemented):** market catalogue (explicit mapping) → `MarketMetadata` → `MarketSpec` → `build_conversion_edges` (both directions per market) → `find_cycles` (3 to 5 legs, simple cycles) → `price_cycle` / admission (`cycle_admission`, `constrained_admission`, `cycle_execution_admission`) → `PaperPortfolio` + `risk` → `accounting` (realized P&L or HOLD) → replay and archive.
- **Conventions verified in code:** quote→base is a buy (consumes asks), base→quote is a sell (consumes bids). Fees are a fixed rate on the received asset. Decimal arithmetic throughout.

## B. Requirement-by-requirement assessment

| # | Requirement (master prompt) | Status | Evidence |
|---|-----------------------------|--------|----------|
| 1 | IRR and USDT as separate anchors | PARTIAL | Symbols are generic. But the anchor is a single parameter `accounting_asset="IRR"` in every pricer. There is no USDT-origin pricing path by default. |
| 2 | Multi-quote market structure | PARTIAL | `MarketSpec` and `build_conversion_edges` are generic for any quote. Live catalogue is supplied by the caller; the code never discovers markets. |
| 3 | Dynamic conversion graph | PARTIAL | The graph is rebuilt from the supplied market list. Incremental updates and change detection are not implemented. |
| 4 | Three-leg cycles | MET | `find_cycles` covers 3 legs (tests pass). |
| 5 | Four-leg and N-leg cycles (up to 5) | MET | Hard ceiling of 5 legs. |
| 6 | Executable order-book pricing | MET (paper) | `price_cycle` walks depth and rejects incomplete fills. Tested. |
| 7 | Accurate multi-leg profit | PARTIAL | Net profit is correct for the start asset. Residual inventory and rounding to exchange precision are not applied inside pricing. |
| 8 | Liquidity and balance constraints | PARTIAL | Liquidity is a top-of-book spread and visible-depth check per market. It is not per-leg required size. Balance checks exist in `PaperPortfolio`. |
| 9 | Partial-fill and unfinished-cycle risk | NOT IMPLEMENTED | No partial-fill simulation. Unfinished cycles are represented only as HOLD with residual assets. |
| 10 | Fail-closed on unknown fees and constraints | MET | `MarketMetadata.eligible` is False when fee, tick, step, min quantity or min notional is missing. |
| 11 | Market discovery and validation | NOT IMPLEMENTED | `nobitex_options` parses precision and minimums only when the caller passes the market map. |
| 12 | Live fee data | GAP (blocking) | `nobitex_options` sets `fee_rate=None` for every market. Therefore no market can become eligible from live data. |
| 13 | Public WebSocket market data | NOT IN BRANCH | Exists only on `test/nobitex-live-connectivity`. |
| 14 | Execution engine (live) | OUT OF SCOPE for now | Correctly absent. Paper only. |
| 15 | Backtesting with order-book data | PARTIAL | Replay framework exists (1.5). No real archive yet. |
| 16 | Monitoring and logging | NOT IMPLEMENTED | Only basic health snapshot on other branch. |

## C. Defects found

**D1 — Origin anchor is lost during cycle discovery (high).**
`find_cycles` deduplicates by `route_id`, which is rotation-invariant. The stored cycle keeps the rotation from the last start asset in sorted order. Reproduced with IRR→BTC→USDT→DOGE→IRR (BTC/USDT, DOGE/USDT, DOGE/IRR, BTC/IRR markets): the output is `USDT→BTC→IRR→DOGE→USDT` and `USDT→DOGE→IRR→BTC→USDT`. No IRR-origin cycle is returned.
Impact: the example in Part 3 cannot be priced from IRR origin. Required behaviour is to keep one record per origin anchor.

**D2 — Pricer accepts only one origin (high).**
`price_cycle` raises `ValueError` unless the cycle starts and ends in `accounting_asset`. Combined with D1, USDT-origin candidates are rejected under the default `"IRR"`, and IRR-origin candidates are never produced.

**D3 — Live path can never mark a market eligible (blocking for live use).**
`nobitex_options` sets `fee_rate=None`. `eligible` requires `fee_rate`. A fee-source decision (Q-fee) is required before any real candidate can appear.

**D4 — Liquidity check is not per leg (medium).**
`validate_liquidity` checks spread and aggregate visible depth per market. It does not check that each leg's required quantity fits the book.

**D5 — Rounding is not applied to executable quantity (medium).**
Price and quantity precision are stored but pricing does not round each leg to tick and step. This can overstate profit.

**D6 — Fee model is a single rate on output (low for now, high if Nobitex differs).**
`FeeAsset.OUTPUT` is the only mode. Any other mode must fail closed. Unverified against official docs (Q1).

## D. Test coverage snapshot
- 117 offline tests pass on `rebuild-v2`.
- Not covered: D1, D2 (no test asserts an IRR-origin cycle exists), partial fill, unfinished-cycle, duplicate event, market becomes unavailable, API timeout (for the paper API), price change between legs.
- The `main` README claims 152 tests. That count belongs to another branch. It must not be quoted as the current baseline.

## E. Prioritized roadmap (proposal, not started)

1. **Fix D1 and D2 (Engineering, small):** make the origin a first-class parameter. Keep one cycle per (route, origin) and price each origin separately. Add tests for the four-leg IRR example and for a USDT-origin cycle. Expected change: `route_id` plus origin, and `find_cycles` returns origin-tagged cycles.
2. **Resolve D3 (Research and decision):** obtain the official fee schedule (Q1) and add an explicit fee configuration per market. Without it, the system stays paper-only and blocks by design.
3. **Per-leg liquidity and rounding (D4, D5):** add required-quantity checks and tick and step rounding inside pricing. Add tests for insufficient depth at each leg.
4. **Partial fill and unfinished cycle simulation (Requirement 9):** model fill fraction and leg failure; verify that residual balances close as HOLD.
5. **Missing test scenarios from Part 11:** items 6, 7, 8, 10, 13–18 (above list). Each must have a test.
6. **Integration and system test (Stage 11):** feed → snapshot → graph → cycle → price → risk → paper → archive, with fixtures.
7. **Market discovery and WebSocket (Stage 8):** port the validated WS and bridge from `test/nobitex-live-connectivity` only after Q1 confirms the endpoints and rate limits.
8. **Optimization, release, monitoring (Stages 12–14):** after the above.

## F. Risks
- Presenting cycles as profitable before D3 and D4 are fixed would overstate results.
- Live WebSocket and fee behaviour are not verified against official documentation (Q1 blocks this).
- The two working branches disagree on the test baseline and on the module layout (`luna` vs `core_market_data`). One must become canonical (Q2).

## G. Decisions needed before Stage 8
- Q1: official Nobitex documentation and ToS.
- Q2: canonical branch (recommended: `rebuild-v2`).
- Q5: approval to fix D1 and D2 first (small, no live effect).
- Q6: fee source and configuration policy for D3.
