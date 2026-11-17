# Nobitex Connectivity — Exploration Record

- Date: 2026-11-17
- Active scope: one Nobitex public order-book feed, REST + WebSocket, one fixed configured network route.
- Inputs: `docs/NOBITEX_SYSTEM_MAPPING_AUDIT.md`, `docs/NOBITEX_RESEARCH.md`.
- This document explores alternatives. Final selection belongs to the Evaluation stage.

## 1. Problem statement

The current runtime uses a publication timeout while waiting for the first and subsequent WebSocket order-book updates. Official Nobitex documentation states that the public order-book channel publishes only when the book changes and that quiet markets can have long gaps between publications. The official Centrifuge SDK separately handles PING/PONG and transport reconnect state.

Therefore:
- publication silence must not be treated as transport failure;
- `lastUpdate` must not be used as a heartbeat;
- a quiet market must still be able to reach a trusted snapshot state;
- the bootstrap process must close the race between REST snapshot acquisition and WebSocket subscription;
- every queue overflow or ambiguous reconciliation must fail closed.

## 2. Bootstrap alternatives

### Alternative A — Current: REST snapshot → subscribe → wait for first WS publication

Flow:
1. Fetch REST snapshot.
2. Connect and subscribe.
3. Wait for first full-book publication.
4. Compare timestamps and content; then open trust gate.

Advantages:
- Matches Nobitex's documented recommendation to fetch the initial REST snapshot before subscribing.
- A newer full-book publication can establish a post-snapshot state.

Disadvantages:
- It cannot become trusted in a quiet market if no book change occurs after subscription.
- A publication timeout incorrectly turns a quiet channel into a reconnect event.
- The interval between the REST snapshot and subscription can contain a book change not represented in the snapshot.
- It couples bootstrap success to market activity rather than subscription success and snapshot consistency.

### Alternative B — Subscribe → wait for first WS publication → fetch REST snapshot

Flow:
1. Connect and confirm subscription.
2. Wait for the first publication.
3. Fetch REST snapshot and reconcile.

Advantages:
- Subscription is active before the REST snapshot, reducing the initial race window.
- The first publication is available for comparison.

Disadvantages:
- Still cannot bootstrap in a quiet market.
- Waiting for a first publication remains an invalid liveness dependency.
- The REST request is delayed by market activity and may be unnecessarily late.

### Alternative C — REST snapshot → subscribe acknowledgement → second REST snapshot, while buffering WS publications

Flow:
1. Fetch an initial REST snapshot before subscription, as Nobitex recommends.
2. Connect and wait for server-confirmed subscription acknowledgement.
3. Keep the WebSocket reader active and buffer full-book publications in a bounded queue.
4. Fetch a second REST snapshot after subscription is confirmed.
5. Install the second snapshot as the baseline.
6. Reconcile buffered full-book publications against that baseline:
   - publication timestamp lower than baseline: discard as older only if the documented timestamp comparison is valid;
   - equal timestamp and identical book: deduplicate;
   - equal timestamp but different book: mark ambiguous, revoke trust and restart bootstrap;
   - newer timestamp: accept the full book through validation and persistence;
   - queue overflow or invalid payload: abort bootstrap and resynchronize.
7. After buffered events are processed, continue consuming the stream without a publication-inactivity timeout.

Advantages:
- Retains Nobitex's recommended pre-subscription snapshot.
- The second snapshot is obtained after the subscription is active, closing the main snapshot-to-subscribe race.
- Does not require an order-book change to reach LIVE_TRUSTED.
- Keeps the stream reader active while REST is fetched, so intervening publications are buffered.
- Makes overflow visible and fail-closed.

Disadvantages:
- Uses two REST calls per successful bootstrap/reconnect.
- Requires an explicit bootstrap buffer and a careful event-ordering contract.
- Depends on the REST endpoint returning a coherent full snapshot and the WebSocket payload being a full book.
- Timestamp equality/regression must be handled conservatively.

### Alternative D — Subscribe acknowledgement → one REST snapshot, while buffering WS publications

Flow:
1. Connect and confirm subscription.
2. Start buffering publications.
3. Fetch one REST snapshot.
4. Install it and reconcile buffered publications.

Advantages:
- Only one REST call per bootstrap.
- The subscription is active before the snapshot, so the main race can be closed by the buffer.
- Quiet markets can bootstrap without waiting for a publication.

Disadvantages:
- Deviates from Nobitex's explicit recommendation to fetch the initial REST snapshot before subscribing.
- Requires validation that the REST endpoint and subscription ordering behave consistently in live tests.

## 3. Liveness alternatives

### Liveness Option L1 — Publication inactivity timeout

Use a fixed timeout since the last order-book publication to declare the connection dead.

**Reject as transport-health logic.** Nobitex explicitly publishes only on book changes; a quiet book can legitimately produce no messages for a long time.

### Liveness Option L2 — SDK connection and subscription lifecycle

Use the Centrifuge SDK's connection states, ping/pong handling, automatic reconnect callbacks, and subscription state callbacks. Treat an SDK reconnect/resubscribe as a continuity break and force a fresh application-level bootstrap unless server-side recovery is proven.

Advantages:
- Uses the official protocol implementation.
- Separates transport liveness from market activity.
- SDK feature documentation confirms Python support for ping/pong, automatic reconnect, automatic resubscribe and state callbacks.

Disadvantages:
- Exact behavior must be pinned to a tested SDK version.
- Application still needs a bounded bootstrap/recovery policy and must not trust SDK reconnection alone.

### Liveness Option L3 — Application-level periodic REST anti-entropy

Periodically fetch a REST order-book snapshot while WebSocket remains connected and compare it with the locally trusted book. On a material mismatch, revoke trust and resynchronize.

Advantages:
- Can detect silent missed publications even if the transport still appears connected.
- Does not confuse a quiet channel with a dead connection.

Disadvantages:
- Adds REST load and rate-limit coordination.
- Requires a comparison policy for timestamps, depth and cached REST responses.
- The appropriate interval and mismatch policy require measurement.

## 4. Timestamp and state-freshness alternatives

### T1 — Treat `lastUpdate` age as feed liveness

Reject. `lastUpdate` means last order-book update time. An unchanged book can be valid while this timestamp remains old.

### T2 — Separate time dimensions

Carry distinct fields:
- exchange `lastUpdate` (Unix milliseconds);
- local UTC receive time for each REST/WS observation;
- local monotonic receive time for elapsed-time measurement;
- last successful REST snapshot time;
- last WS publication receive time;
- transport connection/subscription state.

Use SDK heartbeat/connection state for transport liveness. Use exchange timestamp only for order-book ordering and reconciliation. Use monotonic time for local timeout and duration calculations. Detect implausible future timestamps with an explicit clock-skew policy; do not let negative age imply freshness.

## 5. Offset and recovery alternatives

### O1 — Treat Centrifugo offset as exchange sequence

Reject. It is not an exchange-generated order-book sequence and Nobitex documentation does not establish that it is contiguous or sufficient for book reconstruction.

### O2 — Use Centrifugo history recovery

Potential future option only if Nobitex's channel is confirmed recoverable and the SDK's `wasRecovering/recovered` result is captured and tested. Generic Centrifugo docs state that history must be enabled and recovery depends on both epoch and offset. Nobitex's public API documentation reviewed here does not establish that configuration.

### O3 — Fresh REST snapshot after every transport discontinuity

Conservative baseline and current safe fallback. Do not resume trust solely because the SDK reconnected or re-subscribed. Obtain a fresh snapshot and pass the application reconciliation gate.

## 6. Queue and delivery alternatives

- **Q1 — Single bounded adapter queue + single consumer:** simplest for one symbol and one downstream runtime; overflow must invalidate trust and restart bootstrap.
- **Q2 — Bounded fan-out dispatcher:** required only if multiple independent consumers are introduced. Each consumer needs explicit backpressure and overflow behavior; one slow consumer must not silently block the socket reader or corrupt another consumer's feed.
- **Q3 — Unbounded queue:** reject; memory growth under slow consumers is uncontrolled.
- **Q4 — Drop oldest/newest and continue:** reject for trusted order-book delivery; silent loss can corrupt state.

## 7. Preliminary candidate for Evaluation

The strongest candidate to carry into Evaluation is:
- Bootstrap: Alternative C (pre-snapshot, confirmed subscription, second REST snapshot, bounded WS buffering and reconciliation).
- Liveness: L2 (official SDK heartbeat/connection/subscription state); no publication inactivity timeout for transport failure.
- Optional anti-entropy: L3 only after measured need and REST load assessment.
- Time model: T2.
- Recovery: O3 until Nobitex-specific Centrifugo history/recovery is verified.
- Queue: Q1 for the current single-feed scope, with explicit overflow-to-DEGRADED behavior; Q2 only if actual fan-out becomes a requirement.

This is a candidate, not an approved final architecture. Evaluation must compare correctness, rate-limit cost, complexity, latency, recovery guarantees and testability before selection.

## 8. Exploration exit assessment

The viable bootstrap, liveness, timestamp, offset/recovery and queue alternatives have been identified, including rejected unsafe options and their failure modes.

**Exploration: COMPLETE.**

**Next active stage: Evaluation** — score the candidates against explicit criteria and decide the smallest safe design for the current one-symbol Nobitex public feed.
