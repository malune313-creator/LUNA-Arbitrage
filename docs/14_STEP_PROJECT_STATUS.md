# LUNA — Connectivity Workstream: 14-Stage Status

Review date: 2026-11-10
Approved scope: independent Public and Authenticated read-only data paths for Nobitex, Bitpin, and Ramzinex only; authenticated market-data capability must be verified per venue.

## Current verified baseline
- Dedicated branch: `test/nobitex-live-connectivity`.
- Nobitex: adapter and integrity tests exist; one historical GitHub Actions run recorded a short BTCIRT REST/WS sample. This does not establish long-duration stability or reconnect recovery.
- Bitpin: public REST adapter and Centrifugo transport exist; payloads are intentionally raw pending verified live schemas. Live WS/recovery/reconciliation are not established.
- Ramzinex: read-only probe exists for community-sourced endpoint candidates. Official contract and live schema are not established; no WebSocket support is assumed.
- Shared canonical models, validation, ingestion, SQLite event storage, and stream-integrity scaffolding exist in this branch.
- The reviewed local 155-test Increment 1.7 result from the separate single-Nobitex package is not evidence that this three-venue branch passes 155 tests. Do not transfer that result across codebases or scopes.
- Current GitHub branch files are not yet demonstrated to form one clean, reproducibly installable, end-to-end package.

## 14-stage status

| # | Stage | Status | Evidence still required |
|---:|---|---|---|
| 1 | System Mapping | Implemented, not validated | Consolidated three-venue data-flow, trust-boundary and failure-state map |
| 2 | Research | In progress | Current official/live contract evidence for all three venues; Ramzinex authoritative source unresolved |
| 3 | Exploration | Partially implemented | Alternatives and trade-off record for transports, reconnect, queues and persistence |
| 4 | Evaluation | Not validated | Per-venue risk matrix, SLOs and measurable acceptance criteria |
| 5 | Requirements & Specification | In progress | Versioned canonical schema, adapter contract and failure semantics |
| 6 | Modeling | Partially implemented | Explicit connection/subscription/reconciliation state machines |
| 7 | Architecture Design | Partially implemented | Fault-isolation and end-to-end deployment validation |
| 8 | Engineering | Partially implemented | Unified adapters, normalizers, recovery, integration and source packaging |
| 9 | Validation | Partial offline evidence | Live contracts, semantic checks, fault injection, soak and CI evidence |
| 10 | Problem Diagnosis & Resolution | In progress | Central issue register, root causes and regression evidence |
| 11 | Integration & System Testing | Not complete | Three-venue normalized delivery, archive/replay and failure-isolation tests |
| 12 | Optimization | Not validated | Measured throughput, latency, memory and queue-pressure benchmarks |
| 13 | Completion & Release | Not implemented | Clean install, green CI, release candidate, runbooks and rollback |
| 14 | Monitoring & Maintenance | Basic scaffolding | Metrics, alerts, protocol drift detection, retention and recovery drills |

## Known engineering risks
1. Reconnect can restore transport without restoring a correct local order-book state.
2. Native offsets/sequences are venue/channel scoped and cannot be compared across exchanges.
3. A quiet market can produce no WS publications without the connection being dead; heartbeat and data freshness are separate signals.
4. Raw Bitpin payloads are not yet safe for canonical downstream consumption.
5. Ramzinex endpoint candidates are community-sourced; schema assumptions must remain blocked until verified.
6. Per-instance rate pacing does not coordinate multiple processes or hosts.
7. Queue overflow must mark feed integrity lost and trigger resynchronization; never silently discard data.
8. A receive timestamp must not be mistaken for exchange event time.

## Immediate next engineering increments
1. Complete the canonical event and feed-state contracts.
2. Add a shared connection supervisor with bounded retry, jitter, heartbeat, connection epochs, and explicit state transitions.
3. Add venue-specific snapshot/stream reconciliation; do not assume all venues expose sequence IDs.
4. Add a bounded dispatcher with explicit overflow/degraded behavior and per-venue isolation.
5. Add structured incident records and fault-injection tests.
6. Verify Bitpin live schema and Ramzinex authoritative contract before normalization.
7. Run integrated CI and live read-only probes, retaining timestamped evidence.

## Status policy
Only mark a component COMPLETE AND TESTED when its exact source, tests, and required live evidence are present. Otherwise use IMPLEMENTED BUT NOT VALIDATED or NOT IMPLEMENTED. A handshake, probe, or mocked test alone is not production readiness.


## Ramzinex phase-one increment — dual-path foundation (2026-11-10)

- Repository and active branch were inspected before changes. The previous README and architecture explicitly prohibited authenticated access; that stale public-only boundary has now been corrected.
- Added `core_market_data/source_paths.py` to represent immutable Public vs Authenticated provenance. Authenticated observations are not access-policy-eligible until read-only scope verification is explicitly recorded. The module handles metadata only; it does not authenticate or send requests.
- Added six deterministic unit tests in `tests/test_core_market_data_source_paths.py`. They are committed but have not yet been executed by a confirmed CI run.
- Updated README, connectivity architecture, implementation roadmap, Ramzinex status and issue register. Added CON-013 (path identity, IN PROGRESS), CON-014 (authenticated Ramzinex market-data contract, BLOCKED), and CON-015 (cross-path reconciliation, OPEN).
- Public Ramzinex REST paths remain community-sourced candidates pending official/live verification. No authenticated endpoint, WebSocket feed, pair ID, field schema, unit, timestamp or sequence behavior is assumed.
- The existing supervisor is still keyed by venue/symbol. It must be extended to route-level identity before both paths can run concurrently.
- GitHub status checks returned an empty status list and workflow-run lookup returned no runs for the inspected commits. CI execution is therefore UNCONFIRMED, not passing.

### Next engineering gates

1. Obtain official Ramzinex API contract evidence for public market endpoints and for any authenticated read-only market-data endpoint.
2. Run the public REST probe and retain sanitized fixtures; inspect pair and order-book schemas before normalization.
3. If (and only if) an authenticated market-data endpoint is confirmed, implement its isolated credential/session client using runtime secrets and a read-only key.
4. Extend lifecycle/supervisor identity to (venue, access_path, symbol, transport); add independent outage and auth-expiry tests.
5. Implement canonical normalization and route-to-route comparability checks; then run CI and live fault-injection tests.


### Resilience increment 2 — Ramzinex (2026-11-10)

- ConnectionSupervisor now keys independent state/retry/incident/health records by venue + symbol + access_path + transport. Legacy callers retain the default Public WebSocket route.
- Added route-isolation unit tests for Public vs Authenticated and REST vs WebSocket. These tests are committed but CI execution remains unconfirmed.
- Hardened public REST probe with bounded retry, capped Retry-After, timeouts, response-size/content-type checks and ambiguous-pair refusal.
- Research indicates public market-data endpoints are unauthenticated; the documented private surface is mainly orders/funds/account controls. No authenticated market-data endpoint has been proven. CON-014 remains BLOCKED.
- The issue register formatting defect has been corrected.
- No live endpoint call or CI result is claimed in this increment.
