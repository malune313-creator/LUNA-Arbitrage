# Nobitex Connectivity — System Modeling Record

- Date: 2026-11-17
- Inputs: docs/NOBITEX_REQUIREMENTS_SPEC.md, official Nobitex REST/WebSocket contract and Centrifuge SDK behavior.
- Model scope: one public Nobitex order-book feed and one runtime instance.

## 1. Bootstrap sequence model

    Runtime -> REST: GET orderbook (pre-subscription snapshot)
    REST -> Runtime: Snapshot A
    Runtime -> WS: Connect
    WS -> Runtime: connected
    Runtime -> WS: Subscribe public:orderbook-SYMBOL
    WS -> Runtime: subscribed acknowledgement
    WS -> Bounded Queue: Buffer full-book publications
    Runtime -> REST: GET orderbook (post-subscription snapshot)
    REST -> Runtime: Snapshot B
    Runtime -> Trust Pipeline: Validate A/B, install B as baseline
    Trust Pipeline -> Runtime: SYNCING baseline accepted
    Runtime -> Bounded Queue: Drain buffered publications in arrival order
    Bounded Queue -> Trust Pipeline: Full-book publications
    Trust Pipeline: Compare timestamp/content and validate
    Trust Pipeline -> SQLite: Persist accepted canonical event(s)
    Trust Pipeline -> Runtime: LIVE_TRUSTED
    WS -> Bounded Queue: Subsequent full-book publications
    Bounded Queue -> Trust Pipeline: Validated update
    Trust Pipeline -> SQLite: Persist event

### Bootstrap invariants

1. The WebSocket reader must be active immediately after subscription request/acknowledgement and while Snapshot B is fetched.
2. The application must not wait for a market publication to establish the initial trusted snapshot.
3. Snapshot B is the baseline because it is fetched after subscription confirmation.
4. Snapshot A is retained for diagnostics and regression checks; it is not used to overwrite a newer Snapshot B.
5. The publication buffer is bounded. Overflow aborts the bootstrap attempt and invalidates the epoch.
6. All events are processed in arrival order. A timestamp regression or ambiguous equal-timestamp/different-content event fails closed.
7. No buffered event from an earlier connection epoch can be applied to a new baseline.

## 2. Reconciliation decision model

For each full-book WebSocket publication compared with the installed baseline/current book:

| Condition | Decision | Feed effect |
|---|---|---|
| WS timestamp < baseline/current timestamp | Discard as older only during initial buffer reconciliation | Keep trust only if this is an explicitly buffered pre-baseline event and no ordering violation is otherwise observed |
| WS timestamp = baseline timestamp, identical bids/asks | Deduplicate | No additional persistence required |
| WS timestamp = baseline timestamp, different bids/asks | Ambiguous state | DEGRADED; invalidate epoch; fresh bootstrap |
| WS timestamp > baseline/current timestamp | Validate and accept full book | Persist under active epoch |
| Invalid schema/level/order/spread | Reject | DEGRADED or BLOCKED according to permanence |
| Queue overflow | Reject continuity | DEGRADED; new epoch and fresh bootstrap |
| Storage write/idempotency conflict | Reject delivery | DEGRADED; incident required |

A publication older than the baseline may be discarded only during initial buffer reconciliation where Snapshot B is known to be later. An older publication arriving after LIVE_TRUSTED is a stream-ordering fault and must degrade the feed.

## 3. Feed lifecycle state machine

    STOPPED
      -> CONNECTING: operator start / new epoch
      -> CONNECTED: transport connected
      -> SUBSCRIBING: subscribe request
      -> SYNCING: server confirms subscription
      -> LIVE_TRUSTED: snapshots and buffered stream reconciled

    CONNECTING / CONNECTED / SUBSCRIBING / SYNCING / LIVE_TRUSTED
      -> DEGRADED: retryable failure, disconnect, timeout, integrity break

    DEGRADED
      -> CONNECTING: retry budget permits new epoch
      -> BLOCKED: permanent protocol/config/schema failure or exhausted policy
      -> STOPPED: operator shutdown

    BLOCKED
      -> STOPPED: operator reset

    LIVE_TRUSTED
      -> STOPPED: operator shutdown

### State meanings

- STOPPED: no active transport and no trusted feed.
- CONNECTING: a new connection epoch is allocated and transport setup is in progress.
- CONNECTED: WebSocket transport is established; subscription is not yet confirmed.
- SUBSCRIBING: public channel subscription request is pending.
- SYNCING: subscription is confirmed; snapshots and buffered publications are being reconciled.
- LIVE_TRUSTED: the latest canonical full book has passed validation and reconciliation.
- DEGRADED: trust has been revoked; no trusted publication is allowed.
- BLOCKED: permanent/configuration/protocol failure or retry exhaustion; operator action is required.

## 4. Failure and recovery transition model

| Failure | Detection | Immediate action | Recovery |
|---|---|---|---|
| DNS/TLS/TCP failure | SDK/client transport callback or connect exception | DEGRADED; close failed attempt | bounded retry on same configured route; new epoch; full bootstrap |
| Server heartbeat failure | SDK connection state transition | DEGRADED | new epoch and full bootstrap |
| SDK auto-reconnect/resubscribe | on_connecting / on_subscribing after established state | revoke trust; terminate SDK session | outer runtime owns recovery and performs fresh bootstrap |
| Subscription rejection | on_error / on_unsubscribed | BLOCKED if permanent, otherwise DEGRADED | retry only for documented transient errors |
| No order-book publication | no publication event while connection remains healthy | no transport action | remain LIVE_TRUSTED; rely on SDK heartbeat and anti-entropy |
| Invalid JSON/schema/book | parser/validator exception | DEGRADED or BLOCKED | fresh bootstrap only if error is transient; permanent schema drift blocks |
| Queue overflow | bounded queue full | DEGRADED immediately; discard entire epoch | fresh bootstrap with empty queue/new epoch |
| Anti-entropy mismatch | REST state differs from current trusted state | DEGRADED | fresh bootstrap and reconciliation |
| REST 429/5xx/timeout | HTTP status/timeout | no stale-state overwrite | bounded retry with backoff; respect Retry-After if verified |
| Disk/storage failure | SQLite exception or idempotency conflict | DEGRADED; stop trusted delivery | operator-visible storage recovery; do not claim persisted |
| Operator cancellation | explicit stop request | stop stream and close client | STOPPED, not DEGRADED |

## 5. Anti-entropy model

The 60-second anti-entropy task is independent from the WebSocket read loop.

1. Capture current canonical book and its exchange timestamp.
2. Fetch a new REST full-book snapshot.
3. Validate shape, levels and future-skew policy.
4. Compare:
   - REST timestamp older than current: record stale REST observation; do not roll back.
   - Equal timestamp + identical content: consistency pass.
   - Equal timestamp + different content: ambiguous; revoke trust.
   - REST timestamp newer + same content: advance verified state timestamp without fabricating a WS event; record snapshot provenance.
   - REST timestamp newer + different content: potential missed WS update; revoke trust and perform full bootstrap.
5. If a WS publication with a timestamp newer than the REST snapshot arrives while the REST request is in flight, compare against the newest local book at completion; do not mistake a concurrent valid update for a missed message.
6. Any ambiguity fails closed; anti-entropy must never silently overwrite the current book.

## 6. Time model

Maintain three independent notions of time:
- Exchange time: lastUpdate, Unix milliseconds; used for exchange-state ordering.
- Receive wall clock: UTC milliseconds; used for audit, logs and external correlation.
- Receive monotonic clock: monotonic nanoseconds; used for durations, deadlines, timeouts and measuring elapsed time.

Rules:
- A long interval since lastUpdate is not a transport failure.
- A long interval since last publication is not a transport failure by itself.
- A negative wall-clock age must not automatically mean fresh; apply an explicit future-skew bound.
- SDK heartbeat/connection state is authoritative for transport liveness.
- Monotonic timers drive REST deadlines, subscription acknowledgement deadlines, anti-entropy scheduling and retry delays.

## 7. Queue and task ownership model

- One adapter-owned bounded callback queue receives parsed full-book publications.
- One runtime stream-reader task consumes the adapter iterator and forwards publications into a bounded bootstrap/runtime queue.
- One bootstrap coroutine coordinates subscription acknowledgement and REST Snapshot B.
- One runtime consumer applies reconciliation and persists accepted updates.
- One anti-entropy task performs REST comparisons; it never writes directly to the trusted store.
- One outer runtime owns retry/backoff. The SDK may perform protocol reconnect internally, but the adapter surfaces the transition and the outer runtime tears down the session; there must not be two independent retry loops competing.
- All tasks are cancelled and awaited on shutdown. No pending queue waiter/task may survive an epoch teardown.

## 8. Modeling risks and open assumptions

1. Nobitex WebSocket payload is documented as a full book; live fixtures must continue to verify that the SDK yields the complete arrays with Fossil disabled.
2. REST cache behavior and timestamp monotonicity must be tested around Snapshot A/Snapshot B.
3. Equal timestamps with different book content are treated as ambiguous; this conservative rule may trigger a resync under timestamp granularity/caching anomalies.
4. The 60-second anti-entropy interval and future-skew tolerance are provisional until measured.
5. The exact Centrifuge Python 0.7.0 callback behavior and task cancellation behavior require deterministic local tests.
6. If SDK exposes recovered metadata, it remains diagnostic only until Nobitex server-side history is verified.

## 9. Modeling exit assessment

The bootstrap ordering, reconciliation decisions, lifecycle, failure transitions, anti-entropy, time semantics and task ownership are now explicitly modeled.

**Modeling: COMPLETE as design model v0.1, pending implementation-oriented review.**

**Next active stage: Architecture Design** — convert these models into module boundaries, immutable interfaces, configuration and deployment topology without implementing behavior yet.
