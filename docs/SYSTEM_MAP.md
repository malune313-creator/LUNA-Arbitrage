# LUNA — Stage 1: System Map (operational)

Date: 2026-11-20
Basis: `origin/rebuild-v2` `docs/v2/SYSTEM_MAPPING.md` (LUNA-SM-001), plus module audit in `docs/AUDIT_AND_GAP_ANALYSIS.md`.
Status: IMPLEMENTED BUT NOT VALIDATED (this map is a model; it is not proof that the runtime is connected or working).

## 1. Scope (initial release)
- Public Nobitex Spot data only: REST snapshots and public WebSocket.
- Paper-only: local portfolio, simulated fills, replay, archive.
- No credentials, no private balances, no order writes, no withdrawals. Decision recorded in `docs/AUDIT_SECURITY_DASHBOARD.md` (option A).

## 2. Data flow
Nobitex REST / WS (public)
→ Ingestion (snapshot, stream, rate budget)
→ Validation (freshness, skew, sequence, crossed book)
→ Market Registry (asset/market identity, precision, minimums, fee: explicit)
→ Normalized order-book state (Decimal, string levels)
→ Graph (directed edges, both directions per market)
→ Cycle discovery (3–5 legs, origin-anchored)
→ Pricing (depth-aware, fee, rounding, origin accounting)
→ Admission (liquidity, constraints, freshness, risk)
→ Paper decision (ACCEPT | REJECT | HOLD + reason code)
→ Paper portfolio (SQLite, atomic reservations, cycle lifecycle)
→ Archive (JSONL events), replay, reports

## 3. Components and where they live (rebuild-v2)

| Component | Module | Status |
|---|---|---|
| REST public adapter | `nobitex_rest.py` | implemented; not live-validated |
| Request budget | `request_budget.py` | implemented |
| Order book model | `orderbook.py` | implemented |
| Options / metadata parser | `nobitex_options.py` | implemented; fee always unknown |
| Market registry | `market_registry.py` | implemented; fail-closed |
| Market constraints | `market_constraints.py` | implemented |
| Graph and cycles | `graph_builder.py`, `cycles.py` | implemented; origin defect fixed on `fix/origin-anchor-cycles` |
| Pricing | `cycle_pricing.py`, `conversion.py`, `validated_pricing.py` | implemented |
| Liquidity | `liquidity.py` | implemented (top-of-book, not per leg) |
| Slippage | `slippage.py` | implemented |
| Admission | `cycle_admission.py`, `constrained_admission.py`, `cycle_execution_admission.py` | implemented |
| Risk | `risk.py` | implemented (per-cycle, total, open cycles, per-asset) |
| Paper portfolio | `portfolio.py` | implemented (SQLite, BEGIN IMMEDIATE) |
| Cycle lifecycle | `cycle_state.py` | implemented (SQLite) |
| Accounting | `accounting.py` | implemented (REALIZED / HOLD) |
| Opportunity identity | `opportunities.py` | implemented |
| WebSocket adapter + bridge | on `test/nobitex-live-connectivity` only | not in rebuild-v2 |
| Archive / replay | 1.5 / 1.6 framework | partial; no real archive yet |
| Runtime orchestrator | 1.7 spec on connectivity branch | partial |
| API / dashboard | none | not implemented (deferred to 2.0) |

## 4. Failure paths and required behaviour

| # | Failure | Required behaviour | Current coverage |
|---|---|---|---|
| F1 | REST timeout / HTTP error | sanitized error, no retry storm, degrade feed | error mapping tested; retry policy missing |
| F2 | WebSocket disconnect | degrade, clear continuity, fresh snapshot, epoch+1 | bridge tested on connectivity branch only |
| F3 | Stale order book | reject opportunity | freshness policy tested |
| F4 | Timestamp skew across markets | reject cycle | skew check in orchestration spec; not end-to-end |
| F5 | Crossed or empty book | reject | tested |
| F6 | Market inactive or unknown | fail closed at startup | tested |
| F7 | Fee unknown | block eligibility | tested (registry) |
| F8 | Insufficient depth on any leg | reject cycle | tested in pricing |
| F9 | Wrong origin / direction | reject; origin defect fixed | regression tests added |
| F10 | Partial fill / residual inventory | HOLD with residual reason | HOLD tested; partial-fill simulation missing |
| F11 | Restart mid-cycle | recover from SQLite state; never infer fills | SQLite persistence tested; restart recovery test missing |
| F12 | Duplicate event | idempotent handling | reservation idempotency tested; market-event dedupe missing |
| F13 | Rate limit exceeded | budget blocks request | budget tested |
| F14 | Disk full / corrupt archive | fail closed, alert | not covered |

## 5. Trust boundaries
- Exchange data is untrusted input: validated before entering state.
- Local config is operator input: validated at load; fee and limits must be explicit.
- Paper portfolio is simulation state: never represents real balances.
- No path from LUNA to any exchange write method (to be enforced by a route/method inventory test).

## 6. Gaps that block later stages
1. Fee source (D3): no market is eligible from live data. Blocks Stage 2 completion and any realistic paper result.
2. Per-leg liquidity and rounding (D4, D5).
3. Partial-fill and restart tests (F10, F11).
4. Single canonical branch (Q2) and the connectivity branch merge plan.
5. Official Nobitex documentation (Q1).

## 7. Exit evidence for Stage 1
- This document reviewed and linked from `ENGINEERING_LIFECYCLE_PLAN.md`.
- Failure-path table reviewed against tests (F1–F14).
- Stage 1 stays IMPLEMENTED BUT NOT VALIDATED until the connectivity branch is reconciled and an end-to-end failure-path test exists.
