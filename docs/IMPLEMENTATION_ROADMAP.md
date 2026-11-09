# Implementation roadmap and acceptance gates

## Scope
Read-only public market data first. No private account access, order placement,
cancellation, deposits, withdrawals, or live execution is part of this phase.

## Architecture layers
1. Venue adapters: one adapter per exchange; REST and WebSocket transports kept separate.
2. Canonical models: immutable ticker, trade, and order-book events; prices and quantities remain decimal strings.
3. Validation: schema, timestamp, sequence, sorting, spread, freshness, and gap checks.
4. Ingestion: bounded queues, backpressure, deduplication, event timestamps, and source metadata.
5. Storage: append-only raw events plus normalized snapshots; persistence implementation is a later gate.
6. Analytics: deterministic depth-aware profitability estimates including fees; transfer costs, latency, and impact must be supplied before any opportunity is actionable.
7. Simulation: replay and paper-trading only after feed correctness and storage are established.
8. Operations: health, metrics, structured logs, alerts, and recovery tests.

## Exchange scope and priority
Only these three exchanges are in scope for connectivity and market-data ingestion:
1. Nobitex
2. Bitpin
3. Ramzinex

Wallex, Tabdeal, Exir, and all other venues are explicitly out of scope.
Do not add adapters, probes, tests, or integration work for out-of-scope venues
unless the user explicitly changes this scope.

## Acceptance gates
- G1 Discovery: official documentation or explicitly labelled community evidence for every endpoint.
- G2 Connectivity: live HTTP/TLS/WS handshake with timestamped evidence.
- G3 Semantics: verified symbol mapping, units, precision, timestamps, depth ordering, and trade side semantics.
- G4 Integrity: deterministic unit tests plus live snapshot/stream consistency and gap detection.
- G5 Resilience: deliberate disconnect, resubscribe, snapshot recovery, and bounded retry tests.
- G6 Storage: durable writes, restart recovery, retention, and replay determinism.
- G7 Profitability: depth-aware calculation, fee schedule, quote/base conversion, transfer costs, latency and slippage assumptions.
- G8 Simulation: replay and paper-trading results with reproducible inputs.
- G9 Operations: health checks, metrics, alerting, runbooks, and release checklist.

A gate is not complete merely because code exists; it requires passing tests and retained evidence.

## Current evidence
- Nobitex: public REST and Centrifugo WebSocket BTCIRT tested in one GitHub Actions run; ten consecutive publications and twelve unit tests passed in that run. This is a short sample, not production certification.
- Ramzinex: public endpoint candidates and a probe are committed. Live execution result and current schema have not yet been confirmed; endpoint references are community-sourced pending official confirmation.
- Other venues: documentation discovery only; no live connectivity claim.

## Current implementation increment
- Added canonical immutable models, order-book validation, and a deterministic two-venue depth/fee estimator.
- These modules are scaffolding and unit-test targets; they are not yet integrated into exchange adapters, durable storage, or a runtime.

## Latest engineering increment

- Added an append-only SQLite event store with canonical JSON serialization,
  event-time ordering, optional idempotency keys, schema-version metadata, and
  range reads. This is an initial local persistence implementation; concurrent
  multi-process load, crash-injection, retention, backup/restore, and replay
  determinism still require dedicated validation.
- Added dedicated storage tests and expanded the core CI discovery pattern to
  include both core validation and storage test modules. CI execution remains
  unconfirmed until a workflow run reports its result.

## Latest integration increment

- Added a validated ingestion boundary that rejects invalid order books before
  persistence and stores normalized snapshots with event-time and receive-time.
- Added a Nobitex-to-canonical-model bridge. The bridge preserves the Centrifugo
  publication offset as the canonical sequence field, enabling idempotency keys
  in the event store. This is a code-level integration; a live end-to-end
  adapter-to-SQLite run has not yet been demonstrated.

## Next sequence
1. Execute and inspect Ramzinex probe; correct endpoint paths only from observed evidence.
2. Validate SQLite durability/restart behavior and run adapter-to-storage integration tests.
3. Confirm official API contract and response schema; then implement Ramzinex adapter.
4. Finish Nobitex adapter ticker/trades/markets and reconnection soak tests.
5. Add adapters in the stated priority order.
6. Implement deterministic replay before operational profitability alerts.
