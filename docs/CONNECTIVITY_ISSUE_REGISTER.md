<!-- HISTORICAL ISSUE REGISTER: contains older multi-venue items. Active Nobitex-only status is tracked in docs/NOBITEX_14_STAGE_STATUS.md. -->

# Connectivity Issue Register

Status values: OPEN, IN PROGRESS, BLOCKED, VERIFIED FIXED. No issue is closed without a regression test and retained evidence.

| ID | Venue / layer | Severity | Finding | Required resolution | Status |
|---|---|---|---|---|---|
| CON-001 | Shared supervisor / Nobitex lifecycle | High | Three-cycle TCP cuts, half-open forwarding stall, delayed CONNECT establishment, local proxy process loss/restart, and one transient EAI_AGAIN at the local proxy upstream resolver boundary each recovered through fresh REST/WS bootstrap to LIVE_TRUSTED in current controlled live probes (runs 44132421989, 44132430587, 44132441742, 44132457291, 44132475516). | Test host/authoritative DNS failure separately; test queue-pressure recovery; establish recovery SLOs and sustained soak; validate production proxy/container supervision separately. | IN PROGRESS |
| CON-002 | Bitpin WebSocket | High | Existing transport exposes raw publications and bounded queue, but reconnect/resubscribe and REST snapshot reconciliation are not proven. | Verify official channel contract against live behavior; implement explicit recovery and schema tests. | OPEN |
| CON-003 | Bitpin normalization | High | REST and WS adapters intentionally return raw payloads; canonical market semantics are not yet verified. | Capture sanitized live fixtures; validate symbol, units, timestamp, side and depth semantics before normalization. | OPEN |
| CON-004 | Ramzinex API contract | Critical | Probe endpoints are community-sourced; official contract and current live schema are not established. | Locate authoritative documentation or obtain repeatable live response evidence; do not guess WebSocket support. | BLOCKED |
| CON-005 | Stream integrity | High | Shared monitor rejects sequence gaps and repeated sequence values by default; FeedPipeline gates persistence; Nobitex bootstrap reconciles REST and full-book WS data. Three TCP cuts, half-open forwarding stall, delayed CONNECT establishment, local proxy process loss/restart and one transient EAI_AGAIN at the local proxy upstream resolver boundary have recovered to LIVE_TRUSTED in controlled live probes (runs 44132421989, 44132430587, 44132441742, 44132457291, 44132475516). Host/authoritative DNS failure, queue-pressure recovery and sustained soak remain unverified. | Verify integrity violations revoke trust and force snapshot recovery; add queue-pressure recovery, host/authoritative DNS evidence and E6 soak evidence. | IN PROGRESS |
| CON-006 | Event idempotency | High | Ingestion supports epoch-scoped idempotency and the new FeedPipeline always supplies the lifecycle's active epoch when persisting sequenced updates. Venue adapters still need to be routed through this pipeline. | Route all live adapter events through FeedPipeline; retain legacy behavior only for external callers without epoch metadata; execute reconnect collision tests. | IN PROGRESS |
| CON-007 | Timestamp semantics | High | Exchange time, UTC receive time and monotonic receive time are now stored separately in the Nobitex pipeline; injected clock-skew validation and per-venue policy remain open. | Complete clock-skew injection tests and document the exchange-time/receive-time/freshness contract. | IN PROGRESS |
| CON-008 | Rate limiting | Medium | Bitpin pacing is per adapter instance and not shared across processes/hosts; server Retry-After behavior is not verified. | Centralize per-IP budget or enforce single-instance ownership; test 429 and Retry-After. | OPEN |
| CON-009 | Queue overflow | High | Bounded queues exist in some adapters, but no unified end-to-end degraded-state and resync behavior is established. | Overflow must create incident, stop trusted publication, and force resync; test slow consumers. | OPEN |
| CON-010 | Integration / packaging | High | Nobitex workflows use a version-pinned dependency file and current deterministic suites pass, but hashes, clean package install and unified packaging are not demonstrated. | Add hash-locked dependencies, clean install/package test and release packaging. | IN PROGRESS |
| CON-011 | Venue isolation | High | Unit-level supervisor tests now verify that a reported failure on one registered feed does not mutate another feed; concurrent adapter-level evidence is still absent. | Add concurrent integration tests with independent adapter tasks, slow consumers, and injected venue outages. | IN PROGRESS |
| CON-012 | Operational diagnosis | Medium | No consolidated incident schema, metrics/alerts or recovery runbook is demonstrated. | Add structured incident records, counters, health states and operator runbooks. | OPEN |
| CON-013 | Shared access-path identity | High | Canonical source metadata exists and supervisor state is now keyed by venue, symbol, access path and transport; adapter integration and runtime evidence remain pending. | Integrate route identity into adapters and prove independent live failure/recovery for each route. | IN PROGRESS |
| CON-014 | Ramzinex authenticated market data | Critical | Community API mapping describes authenticated orders/funds/account surfaces but does not identify an authenticated market-data feed; official contract remains unverified. | Obtain official confirmation of a read-only market-data endpoint and scope; otherwise mark this route UNSUPPORTED and keep Public path independent. | BLOCKED |
| CON-015 | Cross-path reconciliation | High | No route-to-route comparison contract exists; naïve comparison could conflate different timestamps, units or market semantics. | Define comparability keys, skew windows, mismatch classifications and no-silent-merge policy; add deterministic tests. | OPEN |

## Execution policy
All subsequent work packages must follow `docs/ENGINEERING_EXECUTION_POLICY.md`: one active subsystem at a time, the complete 14-stage lifecycle, evidence-level reporting, and explicit acceptance gates. No issue may be closed based on code presence or fixture-only evidence where live protocol evidence is required.

## Immediate priority
1. Complete remaining Nobitex failure modes: host/authoritative DNS-path validation, queue-pressure recovery, then sustained soak against defined SLOs.
2. Capture and verify Bitpin public order-book fixtures before canonical normalization; then route through FeedPipeline.
3. Resolve CON-004 evidence before implementing Ramzinex normalization.
4. Resolve CON-007 through CON-009 because they affect data trust across venues.
5. Complete concurrent adapter-level venue isolation and integrated CI.
Do not label the system production-ready while any critical/high issue remains open.
