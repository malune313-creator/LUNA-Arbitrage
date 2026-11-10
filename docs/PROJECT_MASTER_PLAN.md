# LUNA — Connectivity Workstream Master Plan

## Approved scope
The approved workstream covers exactly three venues:
1. Nobitex
2. Bitpin
3. Ramzinex

The product objective is a robust read-only market-data connectivity and delivery layer. It includes endpoint research, REST/WS transport, canonical normalization, data integrity, synchronization, bounded delivery, persistence, observability, failure diagnosis, and recovery.

Explicitly out of scope: private-account access, credentials, order placement/cancellation, deposits, withdrawals, trading strategy, arbitrage decisions, and live execution. Historical strategy-related modules are legacy context and are not acceptance criteria for this workstream.

## Engineering invariants
- Venue adapters are isolated; one venue failure must not crash or corrupt other venue feeds.
- REST snapshots and WebSocket publications are not interchangeable until reconciled by venue-specific rules.
- Preserve raw payload evidence and source metadata alongside normalized events.
- Preserve exchange event time and local receive time separately; use a monotonic local clock for durations and timeout decisions.
- Do not compare native sequence/offset values across venues. They are scoped to their own connection/channel/epoch.
- No silent queue overflow, silent message loss, guessed schema, inferred unit, or fabricated sequence.
- On integrity uncertainty, mark the affected market feed degraded/untrusted and stop publishing it as current until resynchronized.
- Reconnect is not recovery: resubscribe, acquire a fresh snapshot, reconcile, then resume trusted publication.
- Use bounded retries with exponential backoff and jitter; classify permanent protocol/schema errors separately from transient network/server errors.
- No secrets or private endpoints in this public-data workstream.

## Canonical event contract
Every normalized event must include:
- schema_version
- venue
- native_symbol
- canonical_market_id (only when mapping is verified)
- event_type
- exchange_timestamp (nullable only with explicit reason)
- received_at_utc
- received_monotonic_ns
- source_transport (REST or WS)
- connection_epoch
- native_sequence_or_offset (nullable; never fabricated)
- payload and normalization provenance

Prices and quantities remain exact decimal strings at adapter boundaries. Validation must reject malformed, non-finite, negative, crossed, incorrectly sorted, stale, or semantically ambiguous order books.

## 14-stage lifecycle and exit gates

| # | Stage | Required output / exit evidence |
|---:|---|---|
| 1 | System Mapping | Three-venue context map, trust boundaries, data-flow and failure-state diagrams |
| 2 | Research | Official endpoint/protocol/rate-limit evidence; community evidence labelled; unresolved questions tracked |
| 3 | Exploration | REST polling vs WS stream, client SDK vs raw protocol, queue/storage alternatives and trade-offs |
| 4 | Evaluation | Per-venue risk matrix, feasibility, latency/freshness objectives, acceptance criteria |
| 5 | Requirements & Specification | Versioned canonical schema, adapter contracts, SLOs, failure semantics and security boundary |
| 6 | Modeling | State machines for connection, subscription, snapshot reconciliation, sequence gaps and feed trust |
| 7 | Architecture Design | Adapter isolation, ingestion pipeline, event bus, storage, health and recovery design |
| 8 | Engineering | Implemented adapters, normalizers, validators, queueing, persistence and recovery code |
| 9 | Validation | Unit/contract tests, live read-only evidence, schema checks, soak and fault-injection results |
| 10 | Problem Diagnosis & Resolution | Issue register with evidence, root cause, corrective action and regression test |
| 11 | Integration & System Testing | Three feeds through normalized delivery and archive; isolation and end-to-end recovery verified |
| 12 | Optimization | Measured throughput, latency, memory, queue depth and reconnect/recovery performance |
| 13 | Completion & Release | Clean install, CI, versioned docs, runbooks, rollback and approved release candidate |
| 14 | Monitoring & Maintenance | Health metrics, alerts, retention, protocol drift checks, dependency updates and recovery drills |

## Release gates
A venue feed is not trusted merely because an HTTP request or WebSocket handshake succeeds. It must pass:
1. Endpoint and protocol evidence review.
2. Live read-only handshake and representative response capture.
3. Schema and semantic verification (symbol, units, timestamp, side, sorting, precision).
4. Snapshot-to-stream reconciliation.
5. Duplicate, gap, out-of-order, stale, malformed, and queue-overflow tests.
6. Deliberate disconnect, reconnect, resubscribe, fresh snapshot, and trusted-state recovery.
7. Sustained multi-symbol test and resource-bound verification.
8. Durable archive, restart recovery, and deterministic replay.
9. Independent venue failure isolation.
10. Clean CI and reproducible installation.

A gate is complete only with retained evidence. Never label mocked tests as live validation.

## Initial evidence and known gaps
- Nobitex: public REST orderbook and public Centrifugo channels are documented. A short BTCIRT live sample exists; reconnect recovery, multi-symbol soak and durable end-to-end delivery remain unverified.
- Bitpin: official SDK spec documents REST public markets/tickers/orderbook/matches and public WS channels `market:{symbol}`, `orderbook:{symbol}`, `matches:{symbol}`. Existing adapter payloads remain raw; live schema normalization, WS recovery and snapshot reconciliation remain unverified.
- Ramzinex: repository probe uses community-sourced REST candidates. Official documentation, current live schema, unit/timestamp semantics, and WebSocket availability remain unverified. Do not build a WS adapter without evidence.
- The current branch contains useful scaffolding, but this plan does not claim all code is integrated or tests are passing.

## Implementation order
1. Reconcile documentation and freeze the three-venue connectivity-only scope.
2. Inspect current branch code, workflows, and test results; identify stale assumptions and duplicate abstractions.
3. Establish canonical event contract and venue capability/evidence matrix.
4. Complete Nobitex lifecycle/recovery and normalize current adapter.
5. Verify Bitpin current official spec and live response schemas; then normalize REST/WS.
6. Verify Ramzinex public API contract from authoritative/live evidence; implement only verified transports.
7. Integrate bounded ingestion, integrity monitor, event store, and replay.
8. Add cross-venue isolation, fault injection, soak tests and operational diagnostics.
9. Optimize from measurements, not assumptions.
10. Release only after all applicable gates pass.

## Branch policy
All work is confined to `test/nobitex-live-connectivity`. Do not merge or push to the default branch without explicit user approval.
