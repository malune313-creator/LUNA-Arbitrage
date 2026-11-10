# Connectivity implementation roadmap and acceptance gates

## Approved scope
Exactly three venues are in scope: Nobitex, Bitpin, and Ramzinex. Each venue is evaluated for two independent read-only data paths: Public and Authenticated. Authenticated market-data endpoints and scopes must be proven per venue; do not assume that private account APIs expose market data.
This workstream ends at trusted, observable delivery and durable archive/replay. Trading strategy, arbitrage evaluation, account control, and exchange write operations are out of scope.

## Architecture layers
1. Venue adapters: one isolated adapter per exchange; REST and WebSocket transports are separate.
2. Raw evidence: preserve sanitized response/publication samples and source metadata.
3. Canonical models: immutable ticker, trade, and order-book events; exact decimal strings; exchange and receive timestamps; venue-scoped sequence/offset.
4. Normalization: explicit per-venue symbol mapping, units, timestamps, side semantics, and schema version.
5. Validation: schema, timestamp, sequence, sorting, spread, freshness, and gap checks.
6. Reconciliation: REST snapshot plus WS stream using documented venue-specific rules; no guessed sequence semantics.
7. Ingestion: bounded queues, backpressure, deduplication, connection epochs, and per-market feed state.
8. Storage: append-only raw/normalized events, restart recovery, retention, and deterministic replay.
9. Operations: structured logs, health, metrics, alerts, incident register, and recovery runbooks.

## Venue evidence and implementation status
- Nobitex: official public REST order-book and public Centrifugo channel documentation exists. A historical short BTCIRT live run is recorded; multi-symbol soak, disconnect recovery, and end-to-end archive delivery remain unverified.
- Bitpin: official SDK specification is the source of truth for REST/WS URLs, public endpoint paths, rate limits and public channels. Current spec lists api.bitpin.org and centrifugo.bitpin.org as the default org domain; alternative ir/market domains also exist. Existing adapter payloads remain raw pending live semantic verification.
- Ramzinex: current probe uses community-sourced endpoint candidates. Official contract, current live response schema, unit/timestamp semantics and WebSocket availability remain unverified. Do not infer a WebSocket interface.

## Acceptance gates
- G1 Discovery: official documentation or explicitly labelled community evidence for every endpoint and protocol.
- G2 Connectivity: live HTTP/TLS/WS handshake with timestamped evidence.
- G3 Semantics: verified symbol mapping, units, precision, timestamps, side semantics and depth ordering.
- G4 Integrity: deterministic tests plus live snapshot/stream consistency, duplicate and gap handling.
- G5 Resilience: deliberate disconnect, resubscribe, fresh snapshot recovery, bounded retries and per-venue fault isolation.
- G6 Delivery and storage: bounded queue behavior, durable writes, restart recovery, retention and deterministic replay.
- G7 Observability: feed state, health, metrics, structured incidents, alerts and runbooks.
- G8 Load and soak: representative multi-symbol load, bounded memory/queues, latency and recovery measurements.
- G9 Release: clean install, CI, dependency/security review, configuration validation, backup/restore and rollback instructions.
A gate is not complete merely because code exists or a probe returns HTTP 200. It requires retained evidence.

## Current known gaps
- Nobitex adapter currently needs explicit lifecycle supervisor and verified reconnect/snapshot reconciliation.
- Bitpin WS transport currently has no explicit resubscribe/snapshot reconciliation guarantee; raw payload semantics are not normalized.
- Ramzinex still requires authoritative contract discovery and live schema capture before a normalized adapter is safe.
- Shared integrity monitoring reports sequence gaps, but each adapter must declare whether a sequence is contiguous and what recovery action is valid.
- Existing per-instance rate pacing is not a distributed limiter and does not yet establish multi-process safety.
- Queue overflow, reconnect epochs, stale feed state and incident records need end-to-end tests.
- Shared modules and adapter scripts must be integrated into a reproducible package/CI path.

## Next sequence
1. Review all adapter, model, integrity, storage and workflow files on this branch; record defects and stale assumptions.
2. Freeze canonical event schema and adapter lifecycle contracts.
3. Implement connection supervisor, per-venue feed state and incident reporting.
4. Add venue-specific snapshot/stream reconciliation and bounded delivery.
5. Validate Bitpin live schemas and protocol against official spec.
6. Confirm Ramzinex official/live contract; only then normalize its data.
7. Integrate three adapters with event archive and deterministic replay.
8. Run fault-injection, cross-venue isolation, soak and resource-bound tests.
9. Complete monitoring, runbooks, clean CI and release gates.

## Branch policy
All changes stay on test/nobitex-live-connectivity. No merge to the default branch without explicit approval.