# Nobitex Connectivity — Architecture Design

- Version: 0.1
- Date: 2026-11-17
- Scope: one public Nobitex order-book market, one runtime process, one explicit network route.
- This is an architecture proposal derived from the approved requirements and models. It does not yet change runtime code.

## 1. Architecture principles

1. One module owns each responsibility.
2. REST and WebSocket share one immutable network-route configuration.
3. SDK connection state/heartbeat is separate from market publication activity.
4. Bootstrap is coordinated centrally; no module independently opens the trust gate.
5. All queues are bounded; overflow invalidates the active connection epoch.
6. One outer runtime owns retry/backoff and connection-epoch transitions.
7. Canonical exchange sequence remains null; Centrifugo offset is transport provenance only.
8. No private API, account operation, exchange write path or trading logic is introduced.

## 2. Target module layout

    tools/
      nobitex/
        __init__.py
        rest_client.py              # public REST transport
        websocket_client.py         # Centrifuge transport/session
        normalizer.py               # raw payload -> validated transport model
        bootstrap.py                # two-snapshot bootstrap coordinator
        runtime.py                  # lifecycle, task ownership, retry and shutdown
        config.py                   # immutable runtime and route configuration
        anti_entropy.py             # periodic REST consistency check

    core_market_data/
      models.py                     # canonical immutable models/envelopes
      validation.py                 # canonical structural/semantic validation
      feed_lifecycle.py             # feed state and connection epoch
      feed_pipeline.py              # trust gate and persistence boundary
      integrity.py                  # timestamp/ordering invariants
      ingestion.py                  # canonical event persistence
      storage.py                    # SQLite event archive

    tests/
      test_nobitex_rest_client.py
      test_nobitex_websocket_client.py
      test_nobitex_bootstrap.py
      test_nobitex_runtime.py
      test_nobitex_anti_entropy.py
      test_nobitex_network_route.py

This layout is proposed. Existing modules should be moved only after import/dependency impact is mapped; do not mass-rename or rewrite healthy files just to match the proposed tree.

## 3. Component responsibilities and interfaces

### 3.1 NobitexRuntimeConfig

Immutable configuration object. Proposed fields:
- symbol
- REST timeout
- WebSocket connect timeout
- subscription acknowledgement timeout
- bounded adapter queue capacity
- bounded bootstrap queue capacity
- anti-entropy interval
- max outer reconnect attempts
- retry base/max delay and jitter policy
- maximum future timestamp skew
- storage path
- network route configuration

Validation occurs once at startup. Empty symbol, invalid timeouts, non-positive capacities, invalid retry bounds, unknown route mode or malformed proxy configuration must fail before opening network connections.

### 3.2 NetworkRouteConfig

Immutable route configuration:
- mode: DIRECT or HTTP_PROXY
- proxy URL supplied at runtime from a named environment variable/secret source when mode is HTTP_PROXY
- no route list, proxy pool, random rotation or silent fallback
- REST and WebSocket clients must receive the same resolved route
- direct mode explicitly bypasses ambient proxy environment variables
- proxy credentials must never appear in logs or diagnostic events

### 3.3 NobitexRestClient

Responsibilities:
- GET the public v3 order-book endpoint.
- Use the configured route and REST timeout.
- Validate HTTP status and response content type.
- Return a raw snapshot envelope with raw payload, receive UTC timestamp and monotonic timestamp.
- Apply per-runtime rate pacing and respect Retry-After only after its semantics are verified.
- Never normalize unvalidated payloads into trusted canonical models.

Proposed interface:

    get_orderbook(symbol) -> RawOrderBookSnapshot

### 3.4 NobitexWebSocketSession

Responsibilities:
- Connect using Centrifuge Python SDK 0.7.0 with explicit proxy/direct route.
- Subscribe to one public order-book channel.
- Expose confirmed connected/subscribed state transitions.
- Rely on SDK ping/pong and connection-state events.
- Surface any internal reconnect/resubscribe as a continuity break to the outer runtime.
- Parse publication envelope and preserve offset separately from exchange sequence.
- Put validated raw publications into a bounded queue without disk I/O in callbacks.
- Close all SDK resources and await task cancellation.

Proposed interface:

    start(symbol, callbacks) -> None
    wait_subscribed(timeout) -> SubscriptionReady
    next_publication() -> RawOrderBookPublication
    close() -> None

A lack of publication does not make wait_subscribed fail once the server acknowledgement has been received.

### 3.5 OrderBookNormalizer / Validator

Responsibilities:
- Require expected payload shape and required fields.
- Preserve price and quantity as strings.
- Validate positive finite Decimal values, sorting and uncrossed best bid/ask.
- Validate timestamp type and future-skew bound.
- Produce canonical immutable OrderBook plus provenance envelope.
- Never set canonical sequence from Centrifugo offset.

### 3.6 BootstrapCoordinator

Responsibilities:
- Coordinate Snapshot A, confirmed subscription, Snapshot B and buffered WebSocket publications.
- Enforce bounded bootstrap queue and connection-epoch identity.
- Install Snapshot B only after successful validation.
- Reconcile buffered publications deterministically.
- Return a single bootstrap result: accepted canonical baseline, accepted updates, or explicit failure.
- It alone reports reconciliation_passed to the FeedPipeline.

Proposed interface:

    bootstrap(snapshot_a, subscription_ready, snapshot_b, buffered_events, epoch)
        -> BootstrapResult

### 3.7 NobitexFeedRuntime

Responsibilities:
- Own the only outer retry loop.
- Allocate a new connection epoch for each new attempt.
- Own adapter, bootstrap, anti-entropy and storage tasks.
- Revoke trust on any continuity break.
- Apply bounded exponential backoff and retry exhaustion behavior.
- Distinguish retryable transport failures from permanent schema/configuration failures.
- Support graceful operator shutdown to STOPPED.
- Emit sanitized state transitions and incidents.

The existing ConnectionSupervisor remains outside the first one-feed runtime implementation. Its retry policy must not run concurrently with a second retry loop. Reuse or consolidate its pure policy helpers only after a separate code review.

### 3.8 AntiEntropyChecker

Responsibilities:
- Fetch a periodic REST snapshot using the same REST client and route.
- Compare it with the latest trusted canonical book.
- Treat older REST data as stale/inconclusive; never roll state backward.
- On equal-time content conflict or newer divergent state, request runtime resynchronization.
- Never write directly to the trusted event store or independently change lifecycle state.

### 3.9 FeedPipeline and SQLiteEventStore

Retain current trust-gated pipeline and SQLite storage where they satisfy the contracts. Extend the event envelope and time metadata as needed. Do not duplicate validation or create a second persistence path.

## 4. Ownership and dependency graph

    Runtime
      |-- RuntimeConfig
      |-- NetworkRouteConfig
      |-- REST Client
      |-- WebSocket Session
      |-- BootstrapCoordinator
      |     |-- Normalizer/Validator
      |     |-- bounded bootstrap buffer
      |     |-- FeedPipeline
      |              |-- FeedLifecycle
      |              |-- StreamIntegrityMonitor
      |              |-- Ingestion
      |                       |-- SQLiteEventStore
      |-- AntiEntropyChecker
      |     |-- REST Client
      |     |-- Runtime resync request (callback/interface only)
      |-- Incident/metrics sink

No direct dependency from a transport adapter to SQLite. No direct dependency from AntiEntropyChecker to FeedLifecycle. No second lifecycle owner.

## 5. Network topology

### Direct mode

    Runtime -> HTTPS REST (Nobitex)
    Runtime -> WSS WebSocket (Nobitex)

Both clients explicitly ignore ambient proxy variables.

### Fixed proxy mode

    Runtime -> configured HTTP CONNECT proxy -> HTTPS REST (Nobitex)
    Runtime -> same configured HTTP CONNECT proxy -> WSS WebSocket (Nobitex)

TLS verification remains end-to-end. The proxy URL is injected at runtime and is never logged. The application does not rotate routes or silently switch between direct and proxy modes.

## 6. Concurrency and task model

- WebSocket callback: parse minimal envelope, enqueue without blocking, return quickly.
- Stream reader: continuously drains adapter queue into the runtime's bounded queue.
- Bootstrap coordinator: performs Snapshot B and reconciliation while the reader remains active.
- Runtime consumer: validates, applies state transitions and persists in order.
- Anti-entropy task: executes independently at configured interval and requests resync through runtime interface.
- Shutdown: cancel tasks, await cancellation, close WebSocket client, close REST client/session, flush/close storage only after pending writes are resolved.

Task cancellation and epoch teardown must be deterministic and covered by tests.

## 7. Observability architecture

Each incident/state transition should include:
- incident ID
- venue and symbol
- connection epoch
- previous/current state
- failure category and sanitized reason
- UTC timestamp and monotonic elapsed duration
- retry attempt and next delay
- queue depth/capacity
- last WS receive time
- last exchange lastUpdate
- last REST snapshot time
- reconciliation result
- software/config/schema version

Metrics required:
- connection and subscription state
- reconnect count and recovery duration
- REST request latency/status/rate-limit response
- last publication receive age (diagnostic only)
- last successful anti-entropy time/result
- queue depth and overflow count
- validation rejection count by reason
- SQLite append latency/failure count
- time spent in DEGRADED/SYNCING

No tokens, credentials or proxy authentication values may be logged.

## 8. Architecture decision record

| Decision | Selected design |
|---|---|
| Bootstrap | Two REST snapshots with confirmed subscription and bounded WS buffering |
| Transport liveness | Centrifuge SDK heartbeat and state callbacks |
| Market inactivity | Not a transport failure |
| Recovery | Outer runtime owns fresh snapshot bootstrap after any continuity break |
| Centrifugo offset | Transport metadata only |
| Queue | One bounded queue per stage; overflow fails closed |
| Anti-entropy | 60-second REST consistency check, subject to measurement |
| Route | One immutable direct or proxy route shared by REST and WS |
| Fan-out | Deferred; no Feed Hub until a second consumer exists |
| Retry owner | One outer runtime; no competing supervisor loop |
| Storage | Existing SQLiteEventStore retained and extended only as needed |

## 9. Architecture exit assessment

Module boundaries, ownership, interfaces, route topology, task lifecycle and observability surfaces are defined.

**Architecture Design: COMPLETE as proposal v0.1, pending detailed interface review and implementation planning.**

**Next active stage: Engineering** — implement the smallest coherent package beginning with the quiet-market-safe bootstrap and explicit network-route contract. Do not begin broad refactoring or multi-exchange work.
