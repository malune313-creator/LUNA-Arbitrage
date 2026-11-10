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
- Bitpin: current official SDK specification reviewed; a public read-only probe/workflow and a read-only REST adapter for markets, tickers, order book, and recent trades have been added. The adapter returns raw payloads because live response schema/semantics are not yet verified.
- Out-of-scope venues: no further work is planned.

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

## Latest Bitpin adapter increment

- Added a read-only Bitpin REST adapter for the four documented public market-data endpoints: markets, tickers, order book, and recent matches. It returns raw JSON without assuming unverified response-field semantics.
- Added mocked adapter tests for endpoint paths, symbol escaping, empty symbols, and invalid JSON. Added these tests to core CI.
- Official Bitpin specification documents public GET endpoints, the REST base URL, and Centrifugo WebSocket channel names. WebSocket handshake/subscription still requires live verification; no live connection is claimed.

## Latest validation and scope increment

- Exchange scope is restricted to Nobitex, Bitpin, and Ramzinex in that order.
- Fixed SQLite `:memory:` handling: a persistent connection is retained so
  initialization, writes, and reads use the same in-memory database. Added a
  regression test for this behavior.
- This is a code-level defect fix; the CI result still needs to be observed.

## Latest integration increment

- Added a shared stream-integrity monitor for freshness, duplicate events, timestamp regression, sequence regression, and sequence-gap reporting. Sequence gaps are reported for adapter-specific recovery decisions rather than assumed to mean packet loss.
- Added a read-only Bitpin probe for public markets, tickers, order book, and recent matches, plus a dedicated GitHub Actions workflow. It uses public GET endpoints only; its live result has not yet been inspected.
- Tightened canonical order-book validation to reject boolean timestamps and invalid sequence values.
- Added a validated ingestion boundary that rejects invalid order books before
  persistence and stores normalized snapshots with event-time and receive-time.
- Added a Nobitex-to-canonical-model bridge. The bridge preserves the Centrifugo
  publication offset as the canonical sequence field, enabling idempotency keys
  in the event store. This is a code-level integration; a live end-to-end
  adapter-to-SQLite run has not yet been demonstrated.

### Latest Bitpin rate-safety increment

- Added a thread-safe, per-adapter REST request pacer for the documented
  public market-data buckets: markets, tickers, orderbook, and matches.
- Orderbook and matches are paced at no more than one request per second;
  markets and tickers use conservative spacing below their documented
  per-minute limits.
- Added deterministic fake-clock tests for pacing and bucket independence,
  plus explicit non-success HTTP status coverage.
- The limiter is per process/adapter instance, not distributed across multiple
  workers or hosts. Live rate-limit behavior and server Retry-After handling
  remain unverified; deployments must not run multiple unconstrained adapter
  instances against the same public IP.

### Latest Bitpin public WebSocket increment

- Added a dedicated Centrifugo WebSocket adapter for the documented public
  `market:{symbol}`, `orderbook:{symbol}`, and `matches:{symbol}` channels.
- The transport uses the public Centrifugo endpoint, does not call the
  credentialed ws-info endpoint, and rejects private or undocumented channel
  prefixes at its public API boundary.
- Publication payloads remain raw; offset metadata is preserved when supplied.
  A bounded queue fails explicitly on overflow rather than silently dropping
  market-data publications.
- Added deterministic channel-contract and configuration tests, and installed
  the Centrifugo Python client dependency in the core test workflow.
- No live Bitpin WebSocket handshake, subscription, publication, reconnect,
  or snapshot-recovery result is claimed. Those remain required live gates.
- The current adapter delegates reconnect behavior to the Centrifugo client;
  explicit resubscribe and REST snapshot reconciliation are not yet implemented.

## Next sequence
1. Run and inspect the complete core test workflow; resolve any failures.
2. Execute and inspect the Bitpin public probe; verify live market-data response schemas against the adapter's raw payloads.
3. Add schema-specific normalization and validate Bitpin's Centrifugo WebSocket subscription using the official channel contract.
4. Confirm Ramzinex API contract and probe results; implement its adapter from observed evidence.
5. Complete Nobitex ticker/trades/markets and reconnect/snapshot-recovery tests.
6. Integrate all three adapters into validated ingestion and SQLite storage.
7. Implement deterministic replay, then monitoring and operational readiness checks.
