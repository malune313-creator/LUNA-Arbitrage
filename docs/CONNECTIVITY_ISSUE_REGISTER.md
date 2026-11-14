# Connectivity Issue Register

Status values: OPEN, IN PROGRESS, BLOCKED, VERIFIED FIXED. No issue is closed without a regression test and retained evidence.

| ID | Venue / layer | Severity | Finding | Required resolution | Status |
|---|---|---|---|---|---|
| CON-001 | Shared supervisor / Nobitex lifecycle | High | Shared feed lifecycle and venue-isolated retry planning are implemented, but the supervisor does not execute sockets and Nobitex reconnect/resubscribe/REST snapshot reconciliation remain incomplete. | Integrate supervisor with the Nobitex adapter; implement reconnect, resubscribe, fresh snapshot, venue-specific reconciliation, and fault-injection/live recovery tests. | IN PROGRESS |
| CON-002 | Bitpin WebSocket | High | Existing transport exposes raw publications and bounded queue, but reconnect/resubscribe and REST snapshot reconciliation are not proven. | Verify official channel contract against live behavior; implement explicit recovery and schema tests. | OPEN |
| CON-003 | Bitpin normalization | High | REST and WS adapters intentionally return raw payloads; canonical market semantics are not yet verified. | Capture sanitized live fixtures; validate symbol, units, timestamp, side and depth semantics before normalization. | OPEN |
| CON-004 | Ramzinex API contract | Critical | Probe endpoints are community-sourced; official contract and current live schema are not established. | Locate authoritative documentation or obtain repeatable live response evidence; do not guess WebSocket support. | BLOCKED |
| CON-005 | Stream integrity | High | Shared monitor now rejects sequence gaps by default without advancing accepted state; report-only mode is an explicit opt-in for feeds proven to use sparse sequence values. Adapter wiring and snapshot-triggered recovery remain unverified. | Wire the strict monitor into each feed's trust gate; prove a gap blocks trusted publication and triggers snapshot reconciliation. Add adapter-level regression tests. | IN PROGRESS |
| CON-006 | Event idempotency | High | Ingestion previously keyed sequence-based order-book events only by venue/symbol/sequence, allowing sequence reuse after reconnect to collide. Ingestion now accepts a validated connection_epoch, stores it in the payload and scopes the idempotency key by epoch when supplied. | Wire the active feed epoch from each adapter into persist_order_book; retain legacy behavior only for callers without epoch metadata; execute regression tests. | IN PROGRESS |
| CON-007 | Timestamp semantics | High | Current age checks may compare exchange event time with local receive time without explicit clock-skew policy. | Separate exchange time, UTC receive time and monotonic receive time; define skew/freshness policy per venue. | OPEN |
| CON-008 | Rate limiting | Medium | Bitpin pacing is per adapter instance and not shared across processes/hosts; server Retry-After behavior is not verified. | Centralize per-IP budget or enforce single-instance ownership; test 429 and Retry-After. | OPEN |
| CON-009 | Queue overflow | High | Bounded queues exist in some adapters, but no unified end-to-end degraded-state and resync behavior is established. | Overflow must create incident, stop trusted publication, and force resync; test slow consumers. | OPEN |
| CON-010 | Integration / packaging | High | Current branch contains separate scripts and shared modules, but a clean, unified package and full CI result are not demonstrated. | Establish reproducible package layout, test discovery, clean install and green branch CI. | OPEN |
| CON-011 | Venue isolation | High | Unit-level supervisor tests now verify that a reported failure on one registered feed does not mutate another feed; concurrent adapter-level evidence is still absent. | Add concurrent integration tests with independent adapter tasks, slow consumers, and injected venue outages. | IN PROGRESS |
| CON-012 | Operational diagnosis | Medium | No consolidated incident schema, metrics/alerts or recovery runbook is demonstrated. | Add structured incident records, counters, health states and operator runbooks. | OPEN |
| CON-013 | Shared access-path identity | High | Canonical source metadata exists and supervisor state is now keyed by venue, symbol, access path and transport; adapter integration and runtime evidence remain pending. | Integrate route identity into adapters and prove independent live failure/recovery for each route. | IN PROGRESS |
| CON-014 | Ramzinex authenticated market data | Critical | Community API mapping describes authenticated orders/funds/account surfaces but does not identify an authenticated market-data feed; official contract remains unverified. | Obtain official confirmation of a read-only market-data endpoint and scope; otherwise mark this route UNSUPPORTED and keep Public path independent. | BLOCKED |
| CON-015 | Cross-path reconciliation | High | No route-to-route comparison contract exists; naïve comparison could conflate different timestamps, units or market semantics. | Define comparability keys, skew windows, mismatch classifications and no-silent-merge policy; add deterministic tests. | OPEN |

## Immediate priority
1. Wire connection_epoch from adapter lifecycle into ingestion and prove the reconnect collision regression.
2. Wire strict sequence-gap rejection into adapter trust gates and trigger snapshot reconciliation.
3. Resolve CON-004 evidence before implementing Ramzinex normalization.
4. Resolve CON-007 through CON-009 because they affect data trust across venues.
5. Complete concurrent adapter-level venue isolation and integrated CI.
Do not label the system production-ready while any critical/high issue remains open.
