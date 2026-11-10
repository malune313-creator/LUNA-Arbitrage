# Connectivity Issue Register

Status values: OPEN, IN PROGRESS, BLOCKED, VERIFIED FIXED. No issue is closed without a regression test and retained evidence.

| ID | Venue / layer | Severity | Finding | Required resolution | Status |
|---|---|---|---|---|---|
| CON-001 | Nobitex lifecycle | High | Existing stream adapter connects/subscribes but does not itself establish a complete reconnect and REST snapshot reconciliation contract. | Add supervisor, connection epochs, resubscribe, fresh snapshot, reconciliation, and fault-injection tests. | OPEN |
| CON-002 | Bitpin WebSocket | High | Existing transport exposes raw publications and bounded queue, but reconnect/resubscribe and REST snapshot reconciliation are not proven. | Verify official channel contract against live behavior; implement explicit recovery and schema tests. | OPEN |
| CON-003 | Bitpin normalization | High | REST and WS adapters intentionally return raw payloads; canonical market semantics are not yet verified. | Capture sanitized live fixtures; validate symbol, units, timestamp, side and depth semantics before normalization. | OPEN |
| CON-004 | Ramzinex API contract | Critical | Probe endpoints are community-sourced; official contract and current live schema are not established. | Locate authoritative documentation or obtain repeatable live response evidence; do not guess WebSocket support. | BLOCKED |
| CON-005 | Stream integrity | High | Shared monitor can report sequence gaps while leaving the event accepted; this is safe only when adapter-specific semantics explicitly allow it. | Make gap policy explicit per feed; trusted publication must degrade on an unexplained gap. Add regression tests. | OPEN |
| CON-006 | Event idempotency | High | Current storage event key is based on venue, symbol and sequence; sequence reset across reconnect epochs can collide. | Include connection epoch/channel identity or use adapter-provided globally stable event identity; migrate schema safely. | OPEN |
| CON-007 | Timestamp semantics | High | Current age checks may compare exchange event time with local receive time without explicit clock-skew policy. | Separate exchange time, UTC receive time and monotonic receive time; define skew/freshness policy per venue. | OPEN |
| CON-008 | Rate limiting | Medium | Bitpin pacing is per adapter instance and not shared across processes/hosts; server Retry-After behavior is not verified. | Centralize per-IP budget or enforce single-instance ownership; test 429 and Retry-After. | OPEN |
| CON-009 | Queue overflow | High | Bounded queues exist in some adapters, but no unified end-to-end degraded-state and resync behavior is established. | Overflow must create incident, stop trusted publication, and force resync; test slow consumers. | OPEN |
| CON-010 | Integration / packaging | High | Current branch contains separate scripts and shared modules, but a clean, unified package and full CI result are not demonstrated. | Establish reproducible package layout, test discovery, clean install and green branch CI. | OPEN |
| CON-011 | Venue isolation | High | No retained system-level evidence yet proves one exchange failure cannot stall or corrupt the other two feeds. | Add concurrent integration and fault-isolation tests. | OPEN |
| CON-012 | Operational diagnosis | Medium | No consolidated incident schema, metrics/alerts or recovery runbook is demonstrated. | Add structured incident records, counters, health states and operator runbooks. | OPEN |

## Immediate priority
Resolve CON-004 evidence before implementing Ramzinex normalization. In parallel, fix CON-005 through CON-009 because they affect data trust across venues. Do not label the system production-ready while any critical/high issue remains open.