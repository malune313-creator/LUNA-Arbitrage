<!-- HISTORICAL DOCUMENT: this multi-venue architecture is not the active scope. The current workstream is Nobitex public market-data only; see docs/NOBITEX_ARCHITECTURE_DESIGN.md. -->

# Connectivity Architecture and Data-Delivery Contract

## 1. Scope
Three venue adapters: Nobitex, Bitpin, and Ramzinex. Each venue may expose independent Public and Authenticated read-only data routes, but authenticated market-data support must be verified per venue. The system has no exchange write path and does not manage private accounts.

## 2. Pipeline
Venue REST/WS → connection supervisor → raw envelope capture → venue parser → canonical normalizer → semantic/integrity validator → snapshot/stream reconciler → bounded dispatcher → durable event archive and consumers → health/incident telemetry.

Each boundary has an explicit input/output contract. A failure must be visible and must not silently advance trusted state.

## 3. Canonical envelope
Required fields:
- schema_version
- venue
- native_symbol
- canonical_market_id (nullable until verified)
- event_type
- exchange_timestamp_ms (nullable only with a recorded reason)
- received_at_utc
- received_monotonic_ns
- source_transport
- connection_epoch
- native_sequence_or_offset (nullable; venue-scoped)
- raw_payload_reference or raw_payload
- normalized_payload
- validation_status and validation_reasons

Never coerce prices or quantities through binary float. Preserve exact strings and parse with Decimal only at a validated boundary.

## 4. Feed state machine
States: STOPPED → CONNECTING → CONNECTED → SUBSCRIBING → SYNCING → LIVE_TRUSTED.
Degradation paths: LIVE_TRUSTED → DEGRADED → RESYNCING → LIVE_TRUSTED.
Terminal/configuration paths: any state → BLOCKED (permanent schema/auth/config/protocol error) or STOPPED (operator shutdown).

A transport heartbeat may establish connection liveness, but it does not establish market-data freshness. A quiet symbol is not by itself a dead connection.

## 5. Recovery protocol
1. Mark affected feed DEGRADED immediately on disconnect, queue overflow, detected sequence gap, parser failure, or stale-state threshold breach.
2. Stop publishing the affected market as trusted/current.
3. Reconnect with bounded exponential backoff and jitter; cap retries and expose retry state.
4. Recreate subscriptions and increment connection_epoch.
5. Fetch a fresh REST snapshot where supported.
6. Reconcile using documented venue-specific sequence/offset semantics. If no comparable sequence exists, use conservative timestamp and snapshot rules and disclose the weaker guarantee.
7. Resume trusted publication only after the reconciliation gate passes.
8. Persist an incident record with cause, timestamps, last-good event, recovery action and outcome.

Never replay stale queued deltas onto a new snapshot unless the venue protocol explicitly guarantees that operation.

## 6. Ordering and delivery
- Preserve arrival order within one connection/channel.
- Do not claim global order across venues.
- Use idempotency keys only when native identity/sequence semantics support them; otherwise use a documented conservative fingerprint and do not treat it as perfect deduplication.
- Bounded queues are mandatory. Overflow is an integrity incident, not a drop-and-continue condition.
- Consumers must receive feed state and validation metadata with data.
- Distinguish at-most-once, at-least-once and effectively-once behavior per boundary; do not promise exactly-once transport.

## 7. Diagnostics
Every incident should record:
- incident_id, venue, symbol/channel, connection_epoch
- state transition and failure category
- exception/protocol code and sanitized message
- detected_at, last_good_event_at, last_receive_at
- queue depth/capacity and sequence/offset context
- retry count, reconnect result, resync result
- corrective action and final resolution
- software/config/schema versions

No credentials, tokens, or private payloads may be recorded.

## 8. Per-venue current capability matrix

| Venue | REST evidence | WS evidence | Current limitation |
|---|---|---|---|
| Nobitex | Public orderbook documented | Public Centrifugo documented | One short BTCIRT sample; reconnect/resync and soak still required |
| Bitpin | Official spec documents public markets/tickers/orderbook/matches | Official spec documents market/orderbook/matches channels | Existing transport uses raw payloads; live schema/recovery/reconciliation unverified |
| Ramzinex | Community-sourced endpoint candidates in repo | Not established | Official contract and live schema must be confirmed before adapter normalization |

## 9. Acceptance test matrix
- HTTP timeout, DNS/TLS failure, 4xx, 429, 5xx, malformed JSON, unexpected content type.
- WS handshake failure, server close, heartbeat timeout, subscription rejection, quiet market, reconnect storm.
- Duplicate, out-of-order, missing sequence, timestamp regression, stale snapshot, crossed/unsorted book.
- Queue saturation and slow consumer.
- Snapshot/stream race and reconnect epoch boundary.
- One venue failing while the other two remain healthy.
- Process restart, archive recovery and deterministic replay.
- Multi-symbol sustained load with bounded memory and queue depth.

## 10. Trust rule
Only data passing the venue-specific schema, semantic, freshness and reconciliation checks may be published as LIVE_TRUSTED. Everything else is raw, provisional, degraded or blocked and must be labelled accordingly.

## 11. Independent access paths (approved architecture, 2026-11-10)

Every venue may expose two separately supervised routes:

- **Public path:** unauthenticated public REST and, only where verified, public WebSocket feeds.
- **Authenticated path:** a separate client/session using credentials supplied at runtime through a secret manager or environment. It may call only endpoints whose read-only purpose and granted scope have been verified.

The paths must not share connection state, retry counters, sockets, credential lifecycle, rate-limit budgets, or failure state. Failure or authentication expiry on one path must not stop the other. Each event must retain access_path, transport, endpoint_id, connection_epoch, and a non-secret credential-profile identifier where applicable. Never persist credential values in events, logs, fixtures, Git history, or diagnostics.

Both routes normalize into the same canonical event types, but route provenance is immutable. Reconciliation compares only semantically comparable observations (same market identity, units, depth, time basis and event meaning). A mismatch is recorded; values are never silently merged or overwritten. Authenticated observations remain provisional until the endpoint contract and read-only scope are verified. The connection supervisor now tracks independent route state by (venue, symbol, access_path, transport). Adapter integration and live concurrent-failure evidence remain pending.

### Ramzinex-specific evidence boundary

Community-maintained references report public REST market endpoints under https://publicapi.ramzinex.com and private authentication using Authorization2: Bearer ... plus x-api-key. These are discovery leads, not official contract proof. The reported private surface includes account/order/funds operations; this does not establish an authenticated duplicate market-data feed. Do not call the token endpoint or any private endpoint until official documentation and exact read-only scope are verified. No trading, wallet, deposit, withdrawal, or API-key-management endpoint is permitted in this workstream.

### Rollout order

For Ramzinex: (1) verify public REST contract and capture sanitized live fixtures; (2) independently verify whether an authenticated read-only market-data endpoint actually exists; (3) implement each path separately; (4) compare canonical observations; (5) fault-inject each path independently; (6) only then mark the venue gate complete. WebSocket support remains unknown until independently evidenced.
