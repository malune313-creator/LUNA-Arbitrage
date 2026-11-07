# LUNA V2 — Feasibility and Risk Evaluation
**Document ID:** LUNA-EVAL-001  
**Version:** 0.1.0  
**Status:** PRELIMINARY  
**Date:** 2026-11-08  
**Branch:** rebuild-v2

## 1. Evaluation scope
Evaluate feasibility and principal risks of a Nobitex Spot, public-data-only triangular arbitrage research and paper-trading system. This is not a profitability assessment and does not establish live exchange compatibility.

## 2. Feasibility assessment

| Area | Preliminary feasibility | Evidence / gap |
|---|---|---|
| Public REST order books | Feasible | Official docs describe v3 per-symbol and all-market endpoints; live contract test pending |
| Public WebSocket books | Feasible with protocol risk | Official docs describe public channels and heartbeat; captured-frame and resync tests pending |
| Deterministic graph/cycle discovery | Feasible | Standard finite graph problem; bounded cycle length required |
| Executable conversion math | Feasible | Requires exact market direction, depth, fees, precision and minimum rules |
| Net profitability | Not yet established | Fee tier, fee currency, slippage and fill assumptions remain unverified |
| Paper execution | Feasible | Must model partial fills, rejected legs, latency and residual inventory |
| Historical replay | Feasible | Requires valid archived snapshots with schema and timestamp provenance |
| Live trading | Out of scope | No private credentials or exchange write methods in initial release |

## 3. Principal risks and mitigations

| Risk | Severity | Mitigation / gate |
|---|---|---|
| Stale or desynchronized order books | Critical | Per-market freshness state; fail closed; REST resnapshot after reconnect |
| Incorrect fee assumptions | Critical | Explicit fee source/tier/effective date; unknown fees block ACCEPT |
| Wrong symbol/base/quote mapping | Critical | Verified market registry and adapter contract tests |
| Precision/minimum mismatch | Critical | Official metadata verification; exact Decimal rounding; per-leg constraint tests |
| Theoretical rather than executable pricing | Critical | Consume bid/ask depth for every leg; never use lastTradePrice as fill price |
| Partial/incomplete cycles | High | State machine, residual inventory accounting, failure-injection tests |
| Multi-market timestamp skew | High | Define skew budget from measured data; HOLD when exceeded |
| WebSocket protocol change | High | Adapter isolation, schema tests, reconnect/resync contract tests |
| API throttling/outage | High | Central rate limiter, bounded retries, circuit-breaker behavior |
| Archive corruption/disk exhaustion | High | Atomic writes, schema validation, disk-health gate, recovery tests |
| False profitability from optimistic fills | Critical | Conservative taker assumptions, latency/slippage stress tests, disclose queue uncertainty |
| Overengineering / operational complexity | Medium | Modular monolith, defer distributed services and dashboard |

## 4. Acceptance gates before paper runtime
- No candidate can be ACCEPT without valid synchronized market data for every leg.
- All conversion legs use executable bid/ask depth and exact fee assumptions.
- All per-market precision and minimum constraints are known and enforced.
- Cycle calculations use Decimal and are deterministic for fixed inputs/configuration.
- Risk admission prevents double allocation of the same simulated capital.
- Partial fills, rejected legs and residual inventory are represented explicitly.
- A paper run is reproducible from archived input events and a versioned configuration.
- Runtime cannot invoke private-account or exchange write endpoints.
- End-to-end tests cover normal completion and all critical failure paths.

## 5. Go / no-go assessment
**GO** for continued research, specification, and paper-only engineering.

**NO-GO** for claims of strategy profitability, live execution, or production readiness until fee, market-constraint, synchronization, execution-model, and real-archive evidence gates are passed.

## 6. Stage 4 status
**IMPLEMENTED BUT NOT VALIDATED.** Preliminary feasibility and risk evaluation is documented. Final evaluation depends on resolving research questions and validating the paper pipeline with captured exchange data.
