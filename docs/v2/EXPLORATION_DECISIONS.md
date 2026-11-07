# LUNA V2 — Exploration and Technical Decision Record
**Document ID:** LUNA-EXP-001  
**Version:** 0.1.0  
**Status:** PROVISIONAL DECISIONS — SUBJECT TO CONTRACT TESTS  
**Date:** 2026-11-08  
**Branch:** rebuild-v2

## 1. Purpose
Record viable implementation alternatives, the selected baseline, trade-offs, and conditions that would cause a decision to be revisited. Decisions are provisional until validated against actual Nobitex behavior and measured workload.

## 2. Alternatives and decisions

### 2.1 Market-data bootstrap
- Option A: call REST orderbook once per market.
- Option B: call REST all-market endpoint.
- Option C: combine all-market bootstrap with per-market refresh.

**Provisional choice:** start with per-market REST snapshots for a small explicitly configured market universe; benchmark the all-market endpoint separately. This avoids assuming the all-market response is atomic, complete, or equally fresh across symbols.

**Revisit when:** response-size, freshness, latency, and rate-limit tests show a better safe strategy.

### 2.2 Live market updates
- Option A: REST polling only.
- Option B: WebSocket only.
- Option C: REST snapshot plus WebSocket updates and REST resynchronization.

**Provisional choice:** Option C. REST-only polling is rate-limited and can miss fast changes; WebSocket-only startup lacks a trusted baseline and quiet channels do not imply fresh data.

**Safety rule:** a disconnect or uncertain continuity invalidates the affected book until a fresh snapshot and verified subscription state are restored.

### 2.3 WebSocket client
- Option A: official compatible SDK.
- Option B: implement the documented wire protocol directly.
- Option C: third-party generic WebSocket library plus explicit protocol layer.

**Provisional choice:** isolate the protocol behind an adapter interface. Prefer a maintained compatible SDK only after language/runtime compatibility and behavior are verified. Otherwise use a generic WebSocket transport with narrowly scoped protocol code and captured-frame tests. Disable fossil delta mode initially.

### 2.4 Runtime architecture
- Option A: distributed microservices.
- Option B: single monolithic script.
- Option C: modular monolith with explicit event boundaries.

**Provisional choice:** modular monolith. It provides testable module boundaries and simple deployment without distributed failure modes or unnecessary operational overhead.

### 2.5 Concurrency model
- Option A: synchronous polling workers.
- Option B: asyncio event-driven I/O.
- Option C: multi-process streaming workers.

**Provisional choice:** asyncio for network I/O and feed supervision, with deterministic synchronous calculation functions for graph, fees, sizing, risk, and simulation. CPU parallelism is deferred until profiling demonstrates need.

### 2.6 Graph implementation
- Option A: custom adjacency structures and bounded cycle enumeration.
- Option B: general graph library.
- Option C: enumerate all cycles without a strict bound.

**Provisional choice:** a small deterministic graph abstraction with bounded cycle length and explicit asset/market edge metadata. A general graph dependency may be used only if it improves correctness without making cycle ordering nondeterministic. Unbounded enumeration is rejected.

### 2.7 Persistence
- Option A: JSONL archive only.
- Option B: SQLite only.
- Option C: JSONL immutable event archive plus SQLite index/state.

**Provisional choice:** begin with versioned JSONL for append-only market/event evidence and SQLite for run metadata, decisions, and portfolio state when transactional queries are required. Avoid introducing PostgreSQL before measured need.

### 2.8 Dashboard
- Option A: build dashboard first.
- Option B: build API/UI after runtime contracts stabilize.
- Option C: no dashboard in first paper runtime.

**Provisional choice:** Option C initially, then read-only API/UI after the end-to-end paper pipeline and event schema stabilize. Dashboard controls must never place exchange orders.

### 2.9 Financial arithmetic
- Option A: float.
- Option B: Decimal.
- Option C: integer ticks/lots everywhere.

**Provisional choice:** Decimal at all external financial boundaries and for calculations. Market-specific integer tick/lot representations may be introduced internally only after exact precision rules are researched. Float is prohibited for money and quantity calculations.

## 3. Design principles
- Fail closed when data or market constraints are unknown.
- Prefer explicit contracts over implicit shared state.
- Keep exchange-specific behavior inside the Nobitex adapter.
- Separate market-data truth, strategy calculations, risk admission, and paper execution.
- Make calculations deterministic and replayable.
- Preserve every decision input, configuration version and rejection reason.
- Avoid premature distributed architecture and premature dashboard work.
- No live trading capability in the initial product boundary.

## 4. Revisit triggers
A provisional choice must be reopened if:
- Official documentation or captured protocol behavior contradicts the assumption.
- A reproducible test reveals stale, lost, duplicated, reordered, or inconsistent market data.
- Benchmarks show resource use or latency outside an explicitly approved budget.
- A dependency has unacceptable maintenance, licensing, security, or compatibility risk.
- A simpler design achieves the same safety and correctness with lower operational complexity.

## 5. Stage 3 status
**IMPLEMENTED BUT NOT VALIDATED.** Alternatives and provisional decisions are documented. Decisions remain subject to official-contract tests, benchmarks, and operator approval.


### 2.10 Maximum cycle length
- Option A: triangle-only (3 legs).
- Option B: unbounded multi-asset cycles.
- Option C: bounded cycles of 3, 4, or 5 legs.

**Selected decision:** Option C. Three legs are the first validation baseline; four- and five-leg cycles are in product scope but are enabled only after their independent correctness, liquidity, performance and risk tests pass. Five legs is a hard maximum. Six or more legs are rejected.

### 2.11 Repeat entry on a previously completed route
- Option A: permanently blacklist a route after one execution.
- Option B: permit repeated entries without instance-level controls.
- Option C: allow a fresh entry on a recurring route after full re-evaluation, while preventing duplicate concurrent execution of the same opportunity instance.

**Selected decision:** Option C. A completed route can be entered again when the same characteristics recur, but each entry must use fresh synchronized books, a new opportunity/execution ID, full recalculation, available capital and current risk approval. The same opportunity instance cannot be executed twice concurrently. An incomplete prior cycle must first have its residual exposure reconciled.

**Rationale:** A route is a reusable path, not a one-time signal. However, a previous profitable observation is not evidence that the next observation remains profitable.
