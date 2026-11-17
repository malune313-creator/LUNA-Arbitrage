# Nobitex Engineering Increment 01 — Quiet-Market-Safe Bootstrap

- Date: 2026-11-17
- Branch: test/nobitex-live-connectivity
- Scope: Nobitex public order-book transport only.
- No private API, account operations, exchange writes or trading behavior added.

## 1. Implemented changes

### ENG-01 — Publication silence no longer means transport failure
- Replaced the runtime's per-publication timeout with a bounded subscription-acknowledgement timeout.
- The runtime now waits for confirmed subscription and relies on the Centrifuge SDK's heartbeat/connection lifecycle to detect transport failure.
- No publication is required to establish a trusted snapshot.
- Added a deterministic quiet-market test where the feed reaches LIVE_TRUSTED from REST snapshots and remains trusted with no WebSocket publications.

### ENG-02 — Two-snapshot bootstrap
- Runtime obtains Snapshot A before opening the WebSocket, following Nobitex's documented recommendation.
- It starts a continuous WebSocket reader and waits for the server-confirmed subscription acknowledgement.
- It obtains Snapshot B after subscription while the reader continues buffering publications.
- Snapshot B becomes the baseline. The runtime then reconciles buffered full-book publications.
- Snapshot regression or equal-timestamp conflicting books fail closed.
- Buffered older full-book observations cannot roll the baseline backward.

### ENG-03 — Trusted baseline persistence
- FeedPipeline now persists a validated REST baseline with the active connection epoch before opening LIVE_TRUSTED.
- Storage conflict/failure prevents the feed from being marked trusted.
- This preserves the baseline even when the market does not publish a change after subscription.

### ENG-04 — Separate transport offset from exchange sequence
- Canonical OrderBook now carries optional transport_offset separately from sequence.
- Nobitex adapter conversion no longer maps Centrifugo offset to exchange sequence.
- Ingestion persists transport offset as provenance only.
- Canonical exchange sequence remains null for Nobitex until an authoritative contract establishes otherwise.

### ENG-05 — Correct timestamp integrity semantics
- Removed the incorrect assumption that an old lastUpdate means stale transport data.
- StreamIntegrityMonitor now rejects implausible future timestamps using max_future_skew_ms.
- Old exchange book timestamps are accepted as valid unchanged state; transport liveness is not derived from lastUpdate age.
- max_age_ms remains temporarily accepted as a no-op compatibility argument and must be removed from callers in a later cleanup.

### ENG-06 — Bounded reader queue and fail-closed behavior
- Runtime continuously drains the adapter iterator into a bounded queue while bootstrap is running.
- Queue overflow is surfaced as an integrity failure and causes the attempt to be discarded.
- Publications buffered in a failed connection epoch are not persisted as trusted events.
- Reader tasks are cancelled and awaited during attempt teardown.

## 2. Source files changed

- core_market_data/models.py
- core_market_data/adapters.py
- core_market_data/ingestion.py
- core_market_data/integrity.py
- core_market_data/feed_pipeline.py
- tools/nobitex_feed_bridge.py
- tools/nobitex_feed_runtime.py
- tests/test_core_market_data_integrity.py
- tests/test_core_market_data_adapters.py
- tests/test_core_market_data_feed_pipeline.py
- tests/test_nobitex_feed_bridge.py
- tests/test_nobitex_feed_runtime.py
- tools/nobitex_runtime_tcp_recovery_probe.py

## 3. Deterministic CI evidence

Workflow: Core Market Data Unit Tests
- Run ID: 44101009984
- Commit: 9f71e97cf15f9412a0df8b9b77cf3e8e5c06ca44
- Result: SUCCESS
- Test groups:
  - Core market-data suite: 71 passed
  - Bitpin adapter regression suite: 12 passed
  - Nobitex bridge suite: 9 passed
  - Nobitex runtime suite: 7 passed
  - Nobitex adapter suite: 5 passed
  - Nobitex lifecycle suite: 6 passed
- Total: 110 tests passed, 0 failed.

The run log's actual counts are authoritative; this total supersedes earlier interim counts recorded during the work.

## 4. Live read-only recovery evidence

### Three controlled TCP tunnel cuts
- Workflow: Nobitex Live TCP Fault Recovery Probe
- Run ID: 44101180224
- Commit: 85666ae2f3b22afa461a21baeddfed8a769ebf22
- Result: SUCCESS
- Three real TCP CONNECT tunnels were cut after real WebSocket publications.
- Four tunnels were established across four connection epochs.
- The fourth epoch returned to LIVE_TRUSTED.
- Exactly one canonical event was persisted, with connection_epoch 4.
- No event from the three failed epochs was persisted as trusted.

### Other controlled live probes
The branch also records successful runtime recovery, transient upstream DNS failure, half-open forwarding stall, connection-establishment timeout and local proxy-process-loss recovery on the immediately preceding runtime code revisions. Their workflow IDs and commit SHAs remain in GitHub Actions history. They do not replace the latest TCP result above.

## 5. What this increment does not prove

- A 10-minute live quiet-market soak has not been run.
- Anti-entropy REST consistency checks are not implemented yet.
- REST and WebSocket do not yet share a first-class immutable route configuration; ambient proxy variables remain a concern.
- Future-skew policy is implemented but not validated under controlled host clock skew.
- Runtime configuration is not yet a dedicated immutable schema.
- Dependencies are not pinned in the repository; the successful live workflow resolved centrifuge-python 0.7.0.
- No E6 sustained soak, multi-symbol load test, production metrics/alerts or release packaging is complete.

## 6. Increment acceptance assessment

| Requirement | Status |
|---|---|
| Quiet-market-safe deterministic bootstrap | COMPLETE AND TESTED in deterministic tests |
| Two-snapshot ordering and reconciliation | COMPLETE AND TESTED in deterministic tests |
| No offset-to-sequence coercion | COMPLETE AND TESTED in deterministic tests |
| Persist baseline before trusted state | COMPLETE AND TESTED in deterministic tests |
| Controlled live TCP recovery after three cuts | COMPLETE AND TESTED for this scenario |
| Live quiet-market 10-minute soak | IMPLEMENTED BUT NOT VALIDATED |
| Anti-entropy reconciliation | NOT IMPLEMENTED |
| Explicit shared REST/WS route configuration | NOT IMPLEMENTED |
| Host clock-skew fault injection | NOT IMPLEMENTED |

This increment is accepted for the deterministic and tested controlled-TCP scenarios only. It does not certify production readiness.

## 7. Next Engineering increment

Before adding fan-out or other exchanges, implement and validate:
1. Immutable direct/proxy route configuration shared by REST and WebSocket.
2. Anti-entropy REST consistency checker with a 60-second initial interval.
3. Clock-skew tests and explicit receive UTC/monotonic provenance.
4. Pin centrifuge-python 0.7.0 and lock transitive dependencies.
5. A 10-minute quiet-market live soak and a longer sustained observation.
