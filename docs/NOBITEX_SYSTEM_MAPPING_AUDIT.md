# Nobitex Connectivity — System Mapping Audit

- Review date: 2026-11-17
- Repository: `malune313-creator/LUNA-Arbitrage`
- Branch: `test/nobitex-live-connectivity`
- Reviewed branch baseline before this audit: `f08abb5b40ce6be80e64ea6c739b51ca0feae403`
- Audit follow-up test correction: `278a8b04270b7c70a0548e0c91f88b611c1b5fd4`
- Approved active scope: **Nobitex public market data only**. Bitpin, Ramzinex, authenticated routes, account operations and all trading/write operations are outside this work package.

## 1. Executive result

The branch contains a workingly structured Nobitex read-only adapter path composed of a REST client, Centrifuge WebSocket client, order-book validator, snapshot/stream bridge, feed lifecycle, trust-gated pipeline, SQLite event store and bounded reconnect runtime. Multiple live fault-injection workflows are recorded in the project status history.

The mapping is complete as a source-structure and responsibility map. It is **not** a production-readiness approval. The latest unit workflow was failing because a queue-overflow regression test expected the wrong persisted-event count; the test expectation was corrected and the subsequent CI run passed. Queue-pressure recovery under a genuinely saturated live consumer and sustained soak remain unproven.

## 2. Current data path

```text
Nobitex public REST orderbook
        |
        v
NobitexAdapter.get_orderbook()
        |
        | fresh REST snapshot
        v
NobitexFeedRuntime
        |
        +---- NobitexAdapter.stream_orderbook()
        |          |
        |          v
        |    Centrifuge public channel
        |    public:orderbook-{symbol}
        |          |
        |          v
        |    bounded publication queue
        |
        v
NobitexFeedBridge
        |
        v
FeedLifecycle: CONNECTING -> CONNECTED -> SUBSCRIBING
              -> SYNCING -> LIVE_TRUSTED
        |
        v
FeedPipeline
        |
        +--> canonical OrderBook validation
        +--> StreamIntegrityMonitor
        +--> connection_epoch-scoped ingestion
        |
        v
SQLiteEventStore (append-only market_events)
```

On transport loss, timeout, parser/integrity failure or queue overflow, the runtime abandons the current stream attempt, the bridge revokes trusted state and invalidates its snapshot, and a new attempt obtains a fresh REST snapshot and WebSocket subscription before trust can be restored.

## 3. Module inventory

| Component | Source | Mapping result | Validation status |
|---|---|---|---|
| REST adapter | `tools/nobitex_adapter.py` | Public REST order-book request and normalization | Live public probe evidence exists; multi-symbol coverage not established |
| WebSocket adapter | `tools/nobitex_adapter.py` | Centrifuge client, server-confirmed subscription callback, bounded queue | Live public probe evidence exists |
| Order-book validation | `tools/nobitex_orderbook_integrity.py` | Decimal parsing, positive levels, sorted sides, uncrossed book, timestamp checks | Deterministic tests and live probe evidence |
| Feed lifecycle | `core_market_data/feed_lifecycle.py` | Explicit feed states and connection epochs | Deterministic tests |
| Trust bridge | `tools/nobitex_feed_bridge.py` | REST/first-full-book WS timestamp reconciliation and trust-pipeline entry | Deterministic tests and live integrated probes |
| Runtime | `tools/nobitex_feed_runtime.py` | Snapshot acquisition, stream consumption, bounded retry/backoff, timeout and teardown | Deterministic tests and several live recovery workflows |
| Canonical pipeline | `core_market_data/feed_pipeline.py` | Identity, schema, freshness/integrity, trust gating and persistence | Deterministic tests; live path is exercised through bridge/runtime probes |
| Integrity monitor | `core_market_data/integrity.py` | Timestamp age, regression, duplicate and optional sequence-gap checks | Deterministic tests; clock-skew policy remains open |
| Ingestion | `core_market_data/ingestion.py` | Validated persistence and optional epoch-scoped idempotency | Deterministic tests |
| Storage | `core_market_data/storage.py` | SQLite append-only event storage, WAL and read/replay methods | Storage unit tests; production retention/rotation policy absent |
| Shared supervisor | `core_market_data/connection_supervisor.py` | Route identity, retry plan, jitter, health snapshot and in-memory incidents | Unit tests; not wired into the Nobitex runtime |
| Canonical models | `core_market_data/models.py` | Immutable order-book, trade and ticker data classes | Static/unit evidence |
| Adapter conversion helper | `core_market_data/adapters.py` | Converts Nobitex update to canonical OrderBook | Contains an unsafe offset-to-sequence mapping; see findings |
| Feed hub / dispatcher | — | No dedicated feed hub or downstream bounded dispatcher file is present in this branch | Not implemented as a distinct module |
| Runtime configuration | — | Runtime parameters are constructor arguments; no dedicated immutable runtime config module/file is present | Not implemented as a distinct module |
| Incident persistence/metrics | — | Supervisor incidents are in-memory; no complete metrics/alert pipeline identified | Not implemented |

## 4. Important findings and defects

### MAP-001 — Offset is incorrectly mapped to sequence in a helper
`core_market_data/adapters.py:nobitex_update_to_order_book` assigns `update.stream_offset` to canonical `OrderBook.sequence`. The Nobitex bridge correctly sets canonical sequence to `None` because Centrifugo offset has not been established as a contiguous exchange sequence. The helper therefore contradicts the bridge's conservative contract and could cause false duplicate/gap decisions if adopted by another caller.

**Required action:** In the later correction package, preserve the offset as transport provenance and do not populate canonical exchange sequence unless official contract evidence proves equivalence. Add regression coverage.

### MAP-002 — Freshness uses wall-clock difference without an explicit skew/future-time policy
`StreamIntegrityMonitor.observe` compares exchange event timestamp with local receive timestamp. A host clock that is behind the exchange can produce a negative age and be accepted as fresh. The code does not define a maximum future skew or a trusted clock source. Monotonic receive time is not part of the current canonical OrderBook model.

**Required action:** Research timestamp semantics, then specify separate exchange time, UTC receive time and monotonic receive time; reject or quarantine implausible future timestamps.

### MAP-003 — Two recovery-policy implementations exist
`NobitexFeedRuntime` implements its own bounded exponential backoff without jitter. `ConnectionSupervisor` implements exponential backoff with jitter and route-level incidents, but it does not execute sockets and is not integrated into the Nobitex runtime.

**Required action:** Evaluate whether the runtime should adopt the supervisor or whether the supervisor should remain an independent policy service. Avoid maintaining conflicting retry semantics.

### MAP-004 — No dedicated Feed Hub / bounded downstream dispatcher
The adapter has a bounded queue for WebSocket publications, but no separate end-to-end consumer dispatcher/Feed Hub is present. Queue overflow is surfaced as an error and causes a new bootstrap in the runtime tests. A live slow-consumer saturation test is not present.

**Required action:** Define whether a single-consumer generator is sufficient for the current one-feed scope. If fan-out is required, design bounded per-consumer queues and explicit trust revocation on overflow.

### MAP-005 — Runtime configuration is not a first-class object
Symbol, timeout, queue capacity and retry settings are spread across constructors/defaults. No explicit config file/schema or dedicated immutable config object is visible in the branch tree.

**Required action:** Specify and validate a single-source configuration object before deployment packaging.

### MAP-006 — Packaging and documentation are inconsistent with the approved scope
The branch tree has no `pyproject.toml`, `setup.py`, or requirements lock file. Current connectivity CI installs `centrifuge-python` and uses `PYTHONPATH` to discover scripts/modules. README, roadmap, issue register and status docs still describe three venues and/or authenticated routes, while the current approved work package is Nobitex public-only. Some status sections also predate later live E5 workflows.

**Required action:** After research/specification, align the active workstream docs to the approved scope and establish reproducible installation/dependency locking.

### MAP-007 — Snapshot/stream reconciliation depends on timestamp and full-book semantics
The bridge accepts a first WebSocket publication when its timestamp is newer than the REST snapshot; equal timestamps require identical full-book content. This is conservative only if the channel publication is confirmed to be a full order-book snapshot and the timestamp semantics are comparable. No Centrifugo offset continuity is inferred.

**Required action:** Verify the current official Nobitex contract for channel payload type, timestamp units/meaning, publication semantics and recovery behavior before strengthening the reconciliation claim.

## 5. CI diagnosis and correction

- Failing workflow: Core Market Data Unit Tests, run `44089058001`.
- Commit: `f08abb5b40ce6be80e64ea6c739b51ca0feae403`.
- Root cause: `test_queue_overflow_forces_new_epoch_and_fresh_snapshot` expected two stored events, although the fixture intentionally supplied one valid WebSocket publication before the overflow and two valid publications after the new snapshot/reconnect. The runtime correctly persisted three events across the two epochs.
- Correction: changed the test expectation to three and documented why; no production runtime behavior was changed.
- Fix commit: `278a8b04270b7c70a0548e0c91f88b611c1b5fd4`.
- Verification: Core Market Data Unit Tests run `44099195311` — SUCCESS. Logs show 70 core + 12 Bitpin + 6 bridge + 6 runtime + 5 adapter + 6 lifecycle tests = **105 passed, 0 failed**.
- Evidence level for this correction: E2 (deterministic test suite). This is not evidence of live queue saturation recovery.

## 6. Existing live evidence recorded in the repository

The status history records successful read-only Nobitex workflows for:
- REST + WebSocket public order-book smoke probe;
- integrated runtime/bridge/pipeline adapter-boundary recovery;
- three sequential controlled TCP tunnel closures;
- half-open server-to-client forwarding stall;
- delayed CONNECT establishment;
- local proxy process loss/restart;
- transient EAI_AGAIN at the local proxy's upstream resolver boundary.

These are useful E4/E5 controlled live observations. They do not establish all ISP/NAT/host DNS failures, real queue-pressure recovery, multi-symbol load, long-duration E6 soak, production SLOs or deployment readiness. Each workflow's own scope and commit must be retained when citing it.

## 7. System Mapping exit assessment

**System Mapping is complete for the current Nobitex public-connectivity source tree**: the data path, module ownership, trust boundary, recovery path, missing modules and material defects have been identified and recorded here.

This does not mean the subsystem is complete. The following remain open and block production acceptance:
1. Official Nobitex payload/offset/timestamp contract research.
2. Offset/sequence helper correction.
3. Clock-skew and future-timestamp policy.
4. Recovery-policy integration decision.
5. Feed Hub/dispatcher decision and real queue-pressure test.
6. First-class runtime configuration.
7. Reproducible packaging and scope-aligned documentation.
8. E6 sustained soak with measurable SLOs.

**Next active stage: Research**, beginning with authoritative Nobitex REST and Centrifugo WebSocket documentation and reproducible live payload semantics. No live trading, private API, account operation or exchange write path is permitted.
