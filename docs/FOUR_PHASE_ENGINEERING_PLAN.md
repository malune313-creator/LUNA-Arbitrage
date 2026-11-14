# LUNA — Four-Phase Engineering Completion Plan

Review baseline: 2026-11-14
Working branch: `test/nobitex-live-connectivity`
Venue scope: Nobitex, Bitpin, Ramzinex
Execution policy: deterministic, auditable, read-only until the final execution phase is explicitly gated.

## Engineering protocol applied to every phase

Each phase follows the same mandatory loop:

1. **Inspect and research** — inspect the current branch and source code; consult official venue specifications first; label community evidence; record unknowns.
2. **Think and model** — map components, data flow, trust boundaries, state machines, failure modes, dependencies, and measurable acceptance criteria.
3. **Implement and optimize** — make the smallest coherent change; preserve backward compatibility where safe; keep secrets out of source and logs; document migration and operational effects.
4. **Test and evaluate** — run unit, contract, integration, fault-injection and live read-only tests as applicable; retain outputs and exact commit references.
5. **Record and decide** — update issue register and phase status; close an issue only when its required evidence exists.

No phase is declared complete solely because code or documentation exists. Tests must be run and results retained. Live claims require live evidence. CI status must be checked against the exact commit.

## Phase 1 — Exchange connectivity and trusted market data

**Objective:** produce validated, recoverable, normalized and replayable market data from the three approved venues.

Work packages:
- Establish the repository inventory and a reproducible test/install path.
- Freeze canonical ticker, trade, order-book, source-provenance and feed-state contracts.
- Integrate route identity and connection epochs into actual adapters and ingestion.
- Implement per-venue public REST and documented public WebSocket clients; keep transports and access paths isolated.
- Verify endpoint, symbol, units, precision, timestamp, depth and sequence semantics from official specs and live read-only fixtures.
- Implement venue-specific snapshot/stream reconciliation, integrity gates, bounded queues, backpressure, retry/rate-limit behavior and incident telemetry.
- Store normalized events and prove deterministic archive/replay.
- Keep authenticated routes disabled unless a read-only market-data endpoint and exact scope are authoritatively verified.

Acceptance gates:
- Each venue passes endpoint discovery and schema-contract tests.
- Each enabled feed has a documented symbol/unit/time/sequence contract.
- Disconnect, duplicate, out-of-order, gap, stale snapshot, rate-limit, malformed response and queue-overflow tests pass.
- A reconnect creates a new connection epoch; reused sequence numbers across epochs do not collide.
- No affected feed is marked trusted until its venue-specific resynchronization gate passes.
- One venue/path failure does not degrade unrelated feeds.
- Clean install, test discovery, CI, live read-only evidence and archive/replay are retained.

Exit condition: all three venue adapters deliver canonical trusted data under documented operating conditions, or an explicitly unsupported venue capability is documented without fabricating support.

## Phase 2 — Deterministic arbitrage detection

**Objective:** detect only mathematically valid intra-exchange triangular opportunities.

Work packages:
- Define a directed market graph with explicit base/quote asset orientation.
- Build a cycle enumerator with bounded path length and deterministic ordering.
- Evaluate executable prices against depth, not ticker mid/last prices.
- Model precision, lot size, minimum notional, market status and fee schedules.
- Reject stale, crossed, incomplete, untrusted or non-comparable books.
- Add deterministic opportunity ranking and reason codes.

Acceptance gates:
- Unit tests cover direction, cycles, decimals, precision, fees, depth consumption and invalid market states.
- Property-based or exhaustive small-graph tests verify cycle arithmetic.
- Independent hand-calculated fixtures match engine outputs.
- No opportunity is emitted from stale/untrusted data or top-of-book-only estimates when depth is insufficient.

Exit condition: opportunities are reproducible from archived market events and include the complete calculation trace.

## Phase 3 — Profit, risk, backtesting and simulation

**Objective:** establish net profitability and bounded risk before any live execution.

Work packages:
- Implement exact Decimal-based fee, spread, slippage, depth-walk and rounding calculations.
- Model latency, partial fills, rejected orders, balance reservations and inventory constraints.
- Add deterministic risk limits, exposure limits, circuit breakers and kill switches.
- Build event-driven backtesting from archived data, including realistic fees and execution assumptions.
- Build paper-trading simulation with latency and partial-fill scenarios.
- Report gross/net P&L, capital usage, fill ratio, drawdown and sensitivity to adverse execution.

Acceptance gates:
- Independent reference calculations match all financial outputs.
- Tests cover partial fills, insufficient balances, fee tiers, rounding and price movement.
- Backtests are reproducible from fixed event archives and versioned parameters.
- Stress scenarios demonstrate safe rejection and circuit-breaker behavior.
- No profitability claim is made without out-of-sample and adverse-condition evidence.

Exit condition: the system demonstrates bounded, reproducible risk in simulation and has explicit operational limits.

## Phase 4 — Execution, operations and controlled release

**Objective:** deliver safe, observable operation with strict controls.

Work packages:
- Implement an execution state machine with client order IDs, idempotency, reconciliation and timeout handling.
- Add pre-trade checks, balance reservations, order-size caps, exposure limits and a global kill switch.
- Treat ambiguous network outcomes as unknown until reconciled; never blindly retry non-idempotent order creation.
- Add metrics, structured logs, alerting, audit records, runbooks and recovery drills.
- Add deployment automation, secret management, backups, rollback and release versioning.
- Start in paper mode; progress to a separately approved, tightly limited live pilot only after all release gates pass.

Acceptance gates:
- No secret or private data appears in logs, fixtures or Git history.
- Fault injection covers timeouts before/after exchange acceptance, partial fills, duplicate messages, disconnects and process restarts.
- Kill switch and hard limits are tested.
- Operational dashboards, alerts, runbooks, rollback and recovery drills are verified.
- Live trading remains disabled unless a separate explicit authorization and all compliance, exchange and safety gates are met.

Exit condition: a versioned release candidate has reproducible tests, operational evidence, rollback capability and a controlled deployment plan.

## Current baseline and first engineering priorities

- The current connectivity branch contains canonical models, validation, ingestion, SQLite event storage, lifecycle/supervisor scaffolding, and venue-specific adapter/probe work at differing maturity levels.
- Ingestion now supports optional `connection_epoch` metadata and epoch-scoped sequence idempotency keys. The adapter call sites still need to supply their active epoch.
- Nobitex public REST order-book and public WebSocket channel are documented.
- Bitpin public REST/WS market-data support is documented in its SDK specification.
- Ramzinex endpoint candidates remain community-sourced; official contract and live schema are not verified.
- CI for the current branch head is not confirmed by the available status/run evidence.

Immediate Phase 1 sequence:
1. Obtain a complete branch file inventory and inspect every adapter entry point.
2. Wire active connection epoch from each adapter to ingestion.
3. Add tests for feed-state transitions, sequence gaps and trust revocation.
4. Implement and test venue-specific snapshot/stream reconciliation.
5. Complete Bitpin schema verification and Ramzinex authoritative contract investigation.
6. Integrate bounded dispatch, rate pacing, incident telemetry and deterministic replay.
7. Run complete branch CI and read-only live probes; retain timestamped evidence.

## Scope and safety boundaries

- Approved venues: Nobitex, Bitpin, Ramzinex.
- Connectivity development starts with Ramzinex as the current focus, while shared correctness defects may be fixed across the core.
- No exchange write operations in Phase 1.
- No API secret values in code, logs, fixtures, documentation or Git history.
- Public and authenticated routes remain independent. Authenticated market-data access is disabled until read-only endpoint and scope are proven.
- No merge to the default branch without explicit user approval.
- No phase, module or test is marked complete without evidence tied to the exact commit.
