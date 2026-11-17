# Nobitex Public Market Data — Requirements & Specification

- Version: 0.1 (proposed for implementation review)
- Date: 2026-11-17
- Scope: one configured Nobitex spot market, public REST + public WebSocket, one fixed network route.
- Explicit exclusions: private API, account data, orders, trading, withdrawals, Bitpin and Ramzinex.

## 1. System objective

Deliver a continuously maintained, read-only Nobitex order-book state that is:
- sourced from the documented public REST and WebSocket interfaces;
- validated before being marked trusted;
- resilient to transport loss and recoverable faults;
- correct during low-activity periods with no order-book publications;
- bounded in memory and retry behavior;
- persisted with provenance and connection-epoch identity;
- observable and reproducible.

A trusted feed is a validated current state, not a promise that the market is actively changing.

## 2. Functional requirements

### FR-REST
- FR-REST-001: Fetch `GET /v3/orderbook/{SYMBOL}` from `https://apiv2.nobitex.ir`.
- FR-REST-002: Use public access only; send no token or private credentials.
- FR-REST-003: Validate HTTP status, content type, JSON shape, status field, symbol context, timestamp and book levels.
- FR-REST-004: Preserve price and quantity strings; parse numeric values with Decimal only.
- FR-REST-005: Enforce a per-runtime request budget below the documented 300 requests/minute limit.
- FR-REST-006: A REST timeout, 429 or retryable 5xx must be surfaced with bounded retry policy; permanent schema/contract errors must not be retried indefinitely.

### FR-WS
- FR-WS-001: Connect to `wss://ws.nobitex.ir/connection/websocket`.
- FR-WS-002: Subscribe only to `public:orderbook-{SYMBOL}` with uppercase symbol.
- FR-WS-003: Use `centrifuge-python==0.7.0` initially, with dependencies locked and reviewed before release.
- FR-WS-004: Keep Fossil delta mode disabled.
- FR-WS-005: Wait for server-confirmed subscription acknowledgement, not merely return from `subscribe()`.
- FR-WS-006: Use SDK heartbeat and connection/subscription lifecycle to determine transport health.
- FR-WS-007: A lack of order-book publications is not a connection failure and must not trigger reconnect by itself.
- FR-WS-008: Preserve Centrifugo offset as transport provenance only; never map it to canonical exchange sequence.

### FR-BOOTSTRAP
- FR-BOOT-001: Obtain a validated REST snapshot before initiating the WebSocket subscription, following Nobitex guidance.
- FR-BOOT-002: After server-confirmed subscription, obtain a second validated REST snapshot while the WebSocket reader is active.
- FR-BOOT-003: Buffer publications during the post-subscription snapshot request in a bounded queue.
- FR-BOOT-004: Use the post-subscription REST snapshot as the baseline after validating it against the pre-subscription snapshot.
- FR-BOOT-005: Reconcile buffered full-book publications against the baseline:
  - older exchange timestamp: discard only as an older observation;
  - equal timestamp and identical bids/asks: deduplicate;
  - equal timestamp with different content: reject as ambiguous and restart bootstrap;
  - newer timestamp: validate and persist as the next full-book state.
- FR-BOOT-006: Do not wait for a first WebSocket publication to establish trust.
- FR-BOOT-007: If either snapshot is invalid, timestamps regress unexpectedly, subscription acknowledgement fails, or the buffer overflows, do not enter LIVE_TRUSTED.

### FR-TRUST
- FR-TRUST-001: A feed may enter LIVE_TRUSTED only after REST validation, confirmed subscription, post-subscription snapshot validation and successful buffered-event reconciliation.
- FR-TRUST-002: On transport disconnect, SDK reconnect/resubscribe, invalid payload, queue overflow, integrity violation or anti-entropy mismatch, revoke trust immediately.
- FR-TRUST-003: A new connection epoch requires a new bootstrap; no prior epoch's buffered publications may be applied to a new snapshot.
- FR-TRUST-004: Never publish data as trusted while the feed is DEGRADED, RESYNCING, BLOCKED or not yet synchronized.
- FR-TRUST-005: Storage failure or idempotency conflict must be visible and must not be treated as successful persistence.

### FR-ANTI-ENTROPY
- FR-AE-001: Perform a REST state-consistency snapshot every 60 seconds for the configured symbol as the initial policy.
- FR-AE-002: Compare canonical full-book content and exchange timestamp with the trusted in-memory state.
- FR-AE-003: If the REST snapshot is older than the local state, record an inconclusive/stale REST observation and do not roll back.
- FR-AE-004: If timestamps are equal but book content differs, revoke trust and bootstrap again.
- FR-AE-005: If REST is newer and content differs, revoke trust and bootstrap again; do not silently overwrite state.
- FR-AE-006: The anti-entropy timer is not a transport heartbeat and must not control WebSocket liveness.
- FR-AE-007: The interval must be configurable and rate-budgeted.

### FR-QUEUE
- FR-Q-001: Use a bounded publication queue; initial capacity 1000 pending load validation.
- FR-Q-002: Queue overflow is an integrity incident. Do not silently drop oldest/newest and continue.
- FR-Q-003: On overflow, mark feed DEGRADED, invalidate the current snapshot and restart with a fresh epoch.
- FR-Q-004: Queue operations in SDK callbacks must be non-blocking and callbacks must not perform storage I/O.
- FR-Q-005: Queue saturation and slow-consumer behavior must be tested at adapter/runtime boundaries.

### FR-NETWORK
- FR-NET-001: Each runtime instance uses one immutable network route configuration.
- FR-NET-002: The route is either explicit direct-connect (ambient proxy variables ignored) or one explicit proxy URL.
- FR-NET-003: REST and WebSocket must use the same selected route.
- FR-NET-004: No random proxy rotation or automatic fallback to a different route.
- FR-NET-005: TLS certificate and hostname verification remain enabled.
- FR-NET-006: Changing route configuration requires process/runtime restart and a new connection epoch.

### FR-STORAGE
- FR-ST-001: Persist validated canonical full-book events to the append-only SQLite event store.
- FR-ST-002: Persist venue, symbol, exchange timestamp, UTC receive timestamp, source transport, connection epoch, schema version, validation result and transport offset where present.
- FR-ST-003: Keep Centrifugo offset distinct from exchange sequence; canonical sequence remains null unless authoritative semantics are proven.
- FR-ST-004: Preserve exact decimal strings.
- FR-ST-005: Support deterministic read/replay by venue, symbol and time range.
- FR-ST-006: Define backup, retention, WAL checkpoint and disk-capacity behavior before release.

## 3. Canonical event contract

The canonical event envelope must carry:
- `schema_version`
- `venue = "nobitex"`
- `native_symbol` and normalized `symbol`
- `event_type = "orderbook_snapshot"`
- `exchange_timestamp_ms` (Nobitex `lastUpdate`)
- `received_at_utc_ms`
- `received_monotonic_ns`
- `source_transport = "rest" | "websocket"`
- `connection_epoch`
- `centrifugo_offset` (nullable, transport metadata only)
- `exchange_sequence` (nullable; currently always null)
- `bids` and `asks` as ordered arrays of decimal-string pairs
- `last_trade_price` (nullable string)
- `validation_status` and `validation_reasons`

Do not conflate exchange event time, wall-clock receive time and monotonic receive time.

## 4. Feed state machine

Allowed normal path:

`STOPPED → CONNECTING → CONNECTED → SUBSCRIBING → SYNCING → LIVE_TRUSTED`

Failure/recovery path:

`LIVE_TRUSTED → DEGRADED → CONNECTING → CONNECTED → SUBSCRIBING → SYNCING → LIVE_TRUSTED`

Terminal path:
- Permanent protocol/schema/configuration failure → BLOCKED.
- Operator shutdown → STOPPED.

No reconnect path may skip the fresh snapshot and reconciliation gate. A quiet channel remains LIVE_TRUSTED while SDK transport and subscription states remain healthy and anti-entropy checks remain consistent.

## 5. Time and timeout policy

- REST connect/read timeout: configurable; initial target 15 seconds.
- WebSocket connection and subscription acknowledgement timeout: configurable; initial target 20 seconds.
- Publication inactivity timeout: **not permitted as a transport failure detector**.
- Local operation deadlines use monotonic time.
- Exchange timestamps are Unix milliseconds.
- Future timestamp tolerance: configurable and explicitly evaluated; initial proposed bound 5 seconds pending host clock synchronization tests.
- Anti-entropy interval: initial 60 seconds.
- Recovery attempts: bounded; initial max 3 outer-runtime attempts per recovery episode. SDK reconnect behavior must be surfaced to the outer runtime so there is only one recovery owner.

## 6. Initial non-functional requirements

- NFR-001 Correctness: no malformed, stale-baseline, ambiguous or un-reconciled state may be marked LIVE_TRUSTED.
- NFR-002 Quiet-market availability: a subscribed, heartbeat-healthy feed with no order-book changes for at least 10 minutes must remain connected and trusted, assuming anti-entropy snapshots remain consistent.
- NFR-003 Recovery: after a recoverable transport fault and network restoration, the feed must re-enter LIVE_TRUSTED within 60 seconds in the controlled test environment; otherwise it remains untrusted and reports an explicit failure.
- NFR-004 Bounded memory: all in-memory queues have configured finite capacities; queue overflow causes fail-closed recovery.
- NFR-005 Observability: every state transition and recovery attempt is timestamped and carries a sanitized reason and connection epoch.
- NFR-006 Security: public-only access, no credentials, no private account endpoints and no write operations.
- NFR-007 Reproducibility: dependencies are pinned, CI commands are documented and all test evidence includes commit SHA and workflow run ID.
- NFR-008 Route determinism: REST and WebSocket use the same explicit configured route.
- NFR-009 No opaque decision logic: this connectivity subsystem uses deterministic, inspectable rules only.

## 7. Acceptance criteria for the implementation package

The implementation package is accepted only when:
1. Quiet-market test: no publication for 10 minutes while SDK heartbeat remains healthy; no reconnect; feed stays trusted; anti-entropy snapshots remain consistent.
2. Bootstrap race test: inject a book update between pre-snapshot, subscription acknowledgement and post-snapshot; final trusted state equals the newest valid full book.
3. Equal timestamp/same content test passes; equal timestamp/different content fails closed.
4. Queue overflow during bootstrap and LIVE_TRUSTED state revokes trust and forces a new epoch.
5. SDK disconnect, internal reconnect and subscription resubscribe each force a new application bootstrap unless server recovery is explicitly verified.
6. TCP cut, half-open stall, connect timeout, DNS resolver error and proxy process loss recover through a fresh bootstrap.
7. REST/WS route test proves both clients use the same direct/proxy route.
8. Clock-skew tests cover future timestamps, old snapshots, timestamp regression and receive-time monotonicity.
9. Anti-entropy mismatch revokes trust; stale REST snapshot never rolls state backward.
10. CI passes with pinned dependencies; package installs cleanly in a fresh environment.
11. E6 soak meets approved SLOs and has retained timestamped evidence before release approval.

## 8. Requirements status

This is a proposed versioned specification. The acceptance rules are defined, but timing values (15s/20s/60s, 5s future skew, 1000 queue capacity, 3 retries) remain provisional until Modeling and Evaluation with actual test measurements.

**Requirements & Specification: COMPLETE as draft v0.1; pending design review before implementation.**

**Next active stage: Modeling** — formalize bootstrap sequencing, queue/event ordering, anti-entropy reconciliation, clock semantics and all failure-state transitions.
