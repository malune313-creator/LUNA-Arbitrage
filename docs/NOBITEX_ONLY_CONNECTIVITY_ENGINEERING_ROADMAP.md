# LUNA Nobitex-Only Connectivity — Engineering Roadmap & Execution Policy

- Version: 1.0
- Date: 2026-11-18
- Scope: Nobitex only
- Repository: `malune313-creator/LUNA-Arbitrage`
- Working branch: `test/nobitex-live-connectivity`
- Related research: `docs/NOBITEX_PRIVATE_API_CONTRACT_RESEARCH.md`
- Governing framework: 14-stage engineering lifecycle supplied by the project owner

## 0. Mission, scope and non-negotiable boundaries

This plan governs the LUNA Data Acquisition & Nobitex Connectivity subsystem only. No work on Bitpin, Ramzinex, other exchanges, arbitrage strategy, opportunity detection, profitability, trading decisions, risk decisions or execution is included.

Mission: acquire Nobitex public market data and permitted private account data; validate, normalize, preserve provenance and freshness; persist safely; and expose trusted canonical data to downstream LUNA components.

### Allowed
- Public market REST: markets/symbols, tickers, order books, public trades and market statistics where officially documented.
- Public market WebSocket: documented order-book, trades and market-stat channels.
- Private read-only REST: wallet inventory/balances, order state/history and user trade/fill history.
- Private read-only WebSocket: user order and trade events where officially documented.
- Read-only account metadata strictly necessary for the above, minimized at source.

### Forbidden
- Any order create, amend, cancel or batch-order operation.
- Any deposit, withdrawal, address generation, address-book, bank-card/account change or account-management operation.
- API-key creation/update/deletion from LUNA.
- Any permission other than READ on the private API key.
- Credential collection in chat, source code, Git, fixtures, logs or telemetry.
- Any undocumented endpoint, undocumented channel, guessed signature, inferred cursor, or unsupported replay behavior.

A method-only filter is insufficient: Nobitex has read-only endpoints using POST. Enforce an exact method + path + typed-parameter allowlist at the application boundary.

## 1. System Mapping — Stage 1

### Target system boundary

```text
Nobitex Public REST ─┐
Nobitex Public WS ───┤
                    ├─> Raw Ingestion
Nobitex Private REST ┤       |
Nobitex Private WS ──┘       v
                       Schema Validation
                              |
                       Normalization
                              |
                    Integrity / Freshness Gate
                              |
                       Trust State Machine
                              |
                  Canonical Events + Snapshots
                         /           \
                   Durable Store    Bounded Data Hub
                                         |
                                   LUNA Data Interface
```

Cross-cutting controls: TLS, signing, secret redaction, rate limiting, retry ownership, connection supervision, metrics, incident logs, schema versioning, test fixtures and release/rollback.

### Separate trust domains
- Public and private credentials, clients, queues, metrics, health and trust state remain isolated.
- Public data must never be mistaken for authenticated account data.
- A private authentication failure must not silently fall back to a legacy session token.
- Every stream has a connection epoch; reconnect, queue overflow, parser error, auth expiry or reconciliation failure revokes trust for the affected resource.

## 2. Research — Stage 2

Use official Nobitex API documentation, official API-news announcements and official source repository only. Third-party SDKs can be discovery aids but cannot establish an API contract.

Research checklist:
1. Current REST base URLs, environment hosts, TLS and source IP constraints.
2. Current WebSocket host and protocol.
3. API Key permissions, Ed25519 signing bytes, timestamp tolerance and key lifecycle.
4. Public REST paths, methods, parameters, schema, precision, pagination, timestamps and rate limits.
5. Public WS channel names, full/delta payloads, subscription acknowledgements and heartbeat.
6. Private REST paths and exact READ permission requirements.
7. Private WS JWT acquisition, expiry, channel identity and event schemas.
8. Error codes, backoff fields, temporary blocks, deprecation and maintenance notices.
9. OpenAPI documents, version hashes and contract fixtures.
10. Any ambiguity is recorded as BLOCKED with source and owner; never fill gaps by guessing.

### Known official-source facts to revalidate during implementation
- API Key signing uses Ed25519 over `timestamp + METHOD + full_path_with_query + raw_body`.
- Required headers: `Nobitex-Key`, `Nobitex-Signature`, `Nobitex-Timestamp`.
- Production timestamp drift tolerance is documented as 30 seconds.
- API Key permission for this project is READ only.
- Private WS uses a connection JWT and a user-specific `websocketAuthParam`.
- Official API News announced the current production WebSocket address as `wss://wss.nobitex.ir/connection/websocket`, with the previous `wss://ws.nobitex.ir/connection/websocket` address disabled. The old repository adapter currently references the old address and must be corrected in a dedicated implementation package after endpoint smoke test.
- Public REST base URL: `https://apiv2.nobitex.ir`.
- Do not rely on old Token login flow; official API News announced migration to API Key signing for authenticated API use.

## 3. Exploration — Stage 3

Explore the existing repository before modifying it:
- Existing public REST/WS adapter, runtime, feed bridge, anti-entropy and network route.
- Existing canonical market-data models, integrity validators, lifecycle and pipeline.
- Existing storage, metrics, logging and test fixtures.
- Current CI workflows and supported Python/runtime versions.
- Current branch HEAD, uncommitted/committed status and test baseline.

Deliverable: component inventory, dependency map, current gaps, file-level change proposal and no-write baseline report.

Do not assume a component is production-ready merely because it exists or historical CI once passed. Re-run the relevant tests at the current HEAD before relying on them.

## 4. Evaluation — Stage 4

Evaluate each feature on:
- Official support and source confidence.
- Security and permission impact.
- Correctness and data integrity.
- Recovery behavior and failure containment.
- Rate-limit and operational cost.
- Maintainability, testability and dependency risk.
- Downstream value to LUNA.

Prioritize in this order:
1. Public market data correctness and endpoint migration.
2. Canonical market data, integrity and trusted delivery.
3. Private API Key signing and read-only permission enforcement.
4. Private balances, orders and fills.
5. Private WebSocket orders/trades.
6. Persistence, observability, soak and release.

## 5. Requirements & Specification — Stage 5

### Functional requirements
- FR-01: retrieve supported Nobitex public market metadata and symbol definitions.
- FR-02: retrieve ticker/market statistics using documented endpoints.
- FR-03: retrieve full order-book snapshots.
- FR-04: subscribe to public order-book/trade/market-stat streams as supported.
- FR-05: authenticate private REST using API Key + Ed25519 only.
- FR-06: read wallet inventory and balances.
- FR-07: read open orders/order status/history.
- FR-08: read user fills/trades.
- FR-09: subscribe to documented private order/trade channels.
- FR-10: normalize all accepted data into versioned canonical models.
- FR-11: persist snapshots/events with idempotency and provenance.
- FR-12: expose only trusted, fresh data to downstream consumers.

### Non-functional requirements
- NFR-01: no write-capable exchange operation exists in the connector.
- NFR-02: private key permission is READ only; endpoint allowlist is independently enforced.
- NFR-03: TLS certificate verification is mandatory.
- NFR-04: bounded timeouts, queues, retries, pages and response sizes.
- NFR-05: financial values use Decimal/string-preserving parsing; never binary float.
- NFR-06: all timestamps include unit, source and receive time.
- NFR-07: stale, malformed, unauthenticated or unreconciled data is never TRUSTED.
- NFR-08: secrets, personal profile data and private channel identifiers are redacted/minimized.
- NFR-09: deterministic tests cover normal, boundary and fault behavior.
- NFR-10: public and private data trust domains remain isolated.

### Canonical entities
- Venue / environment / connection epoch.
- MarketSymbol / Asset / CurrencyPair.
- Ticker / MarketStatistics.
- OrderBookSnapshot / OrderBookLevel.
- PublicTrade.
- Wallet / BalanceSnapshot.
- UserOrder / OrderStateEvent.
- UserFill.
- RawEnvelope / CanonicalEvent.
- SourceProvenance / TimestampSet / TrustState.

Each record includes: venue, resource type, source endpoint/channel, source event ID when documented, symbol or account scope, schema version, exchange timestamp and unit, local receive wall time, local monotonic receive time, connection epoch, trust state, validation result and raw-payload hash. Never invent an exchange sequence field where none exists.

## 6. Modeling — Stage 6

### Trust state machine

```text
DISCONNECTED
   | connect
   v
CONNECTING -> AUTHENTICATING (private only)
   |                 |
   v                 v
SUBSCRIBING       AUTHENTICATED
   |                 |
   v                 v
SYNCING <------ REST SNAPSHOT
   |
   | schema + identity + freshness + reconciliation pass
   v
LIVE_TRUSTED
   |
   | disconnect / overflow / stale / auth expiry / gap / conflict
   v
DEGRADED (revoke publication trust)
   |
   | bounded retry + fresh snapshot + reconciliation
   v
CONNECTING / SYNCING
```

No direct transition from DEGRADED to LIVE_TRUSTED. Every recovery creates a new epoch and fresh baseline.

### Data freshness model
- Exchange timestamp: source time, unit explicitly recorded.
- Receive wall-clock timestamp: diagnostic/audit.
- Receive monotonic timestamp: age/timeout calculations.
- Maximum age is resource-specific and configured, not hard-coded globally.
- Quiet markets are not stale solely because no publication arrived if transport heartbeat is healthy and exchange documentation says publication is change-driven.
- Private balances/orders are reconciled by REST polling because no private balance channel is currently confirmed.

### Event identity and deduplication
- Prefer documented exchange event/trade/order IDs.
- If a stable event ID is not documented, do not fabricate a globally unique exchange ID. Use a scoped deterministic fingerprint only for best-effort duplicate suppression, retaining the fact that identity is inferred.
- Centrifugo offsets are transport metadata until Nobitex documents their semantics; never treat them as exchange sequence numbers.

### Balance model
At minimum keep available, locked/in-order and total only where the official schema defines them. Preserve currency precision and source timestamp. Do not derive missing fields from assumptions.

## 7. Architecture Design — Stage 7

### Logical modules
1. NobitexConfig — immutable endpoint, timeout, rate and symbol config.
2. NobitexPublicRestClient — exact public endpoint allowlist.
3. NobitexPublicWsClient — public channels, heartbeat and lifecycle.
4. NobitexApiKeySigner — isolated deterministic Ed25519 signer.
5. NobitexPrivateRestClient — exact private read-only allowlist.
6. NobitexPrivateWsClient — JWT, private subscriptions and token refresh.
7. RawIngestion — bounded raw envelopes and provenance.
8. SchemaValidator — endpoint/channel-specific schema.
9. Normalizer — canonical Decimal-safe data models.
10. IntegrityGate — identity, timestamp, precision, ordering and consistency.
11. TrustCoordinator — per-resource/per-epoch state.
12. SnapshotReconciler — REST/WS reconciliation and anti-entropy.
13. DurableStore — append-only events and snapshots.
14. BoundedDataHub — bounded dispatch to downstream LUNA.
15. Observability — structured metrics, incident records and alert hooks.
16. TestHarness — fixtures, fault injection, contract and integration tests.

### Isolation
- Public REST/WS and private REST/WS are separate client instances and trust domains.
- Signing service receives only the exact request bytes and typed endpoint request.
- No generic arbitrary-path authenticated request method is exposed.
- No business logic or trading execution is embedded in connectivity.

## 8. Engineering — Stage 8

Implementation is divided into small packages, each with one purpose and acceptance gate:

| Package | Deliverable | Dependency |
|---|---|---|
| NOB-01 | Official contract/OpenAPI schema registry | none |
| NOB-02 | Public endpoint migration and transport hardening | NOB-01 |
| NOB-03 | Public WS current-host correction, lifecycle and channel validation | NOB-01 |
| NOB-04 | Canonical models and schema validators | NOB-01 |
| NOB-05 | API Key Ed25519 signer + deterministic vectors | NOB-01 |
| NOB-06 | Private REST read-only client + allowlist | NOB-05 |
| NOB-07 | Private WS JWT/session and private channels | NOB-05, NOB-01 |
| NOB-08 | Private snapshot reconciliation and anti-entropy | NOB-06, NOB-07 |
| NOB-09 | Durable storage, idempotency and bounded Data Hub | NOB-04, NOB-08 |
| NOB-10 | Metrics, alerts, incident handling and runbooks | NOB-02..09 |
| NOB-11 | Full integration, fault, security and soak suite | NOB-01..10 |
| NOB-12 | Release packaging, rollback and operations handover | NOB-11 |

No package may start before its dependencies pass their gates.

## 9. Validation — Stage 9

Required test levels:
- Unit: signer, parsers, normalizers, validators, state transitions.
- Contract: official OpenAPI schemas and saved response fixtures.
- Negative: forbidden paths, wrong permission, invalid signature, stale timestamp, malformed responses.
- Integration: testnet first where API Key feature and endpoint coverage are confirmed.
- Read-only production smoke: only after contract approval and explicit owner authorization; no writes.
- Fault injection: timeout, DNS failure, TLS failure, 429, 5xx, half-open WS, reconnect, auth expiry, queue overflow, duplicate/out-of-order events, store failure.
- Soak: sustained REST + WS operation, no unbounded memory/queue growth, periodic reconciliation and recovery evidence.
- Security: secret redaction, dependency audit, key isolation, denylist verification.

A test is successful only when the run result, commit SHA, environment, test command and artifact/log evidence are recorded.

## 10. Problem Diagnosis & Resolution — Stage 10

For every failure:
1. Stop/revoke trust for the affected resource.
2. Preserve sanitized evidence and exact correlation/epoch.
3. Reproduce with deterministic fixture or fault injection.
4. Identify root cause; separate exchange-side, network, auth, schema, parser, storage and downstream failure.
5. Correct the smallest responsible component.
6. Run focused test, full regression and relevant fault test.
7. Reconcile data before restoring trust.
8. Update issue register, runbook and acceptance evidence.

Never hide a failure by increasing retries or widening timeouts without root-cause evidence.

## 11. Integration & System Testing — Stage 11

Integration order:
1. Public REST baseline.
2. Public WS + REST snapshot reconciliation.
3. Canonical model/storage/Data Hub.
4. API Key signer in isolated unit/contract harness.
5. Private REST on Nobitex test environment if the official API Key workflow is supported there.
6. Private WS JWT + order/trade subscriptions.
7. Private REST/WS reconciliation.
8. Full pipeline with downstream consumer contract tests.

Private live test must remain blocked until user has manually created a dedicated READ-only key and deployment IP is allowlisted. Never ask the user to send key material in chat.

## 12. Optimization — Stage 12

Only after correctness:
- Tune polling cadence from measured rate limits and freshness needs.
- Reduce redundant REST snapshots without weakening reconciliation.
- Reuse connections safely; bound concurrent requests.
- Tune queue sizes from measured throughput and memory.
- Optimize parsing only after profiling.
- Maintain deterministic backoff and single retry ownership.
- Do not optimize by enabling undocumented delta/replay modes or reducing validation.

## 13. Completion & Release — Stage 13

Release gates:
- All P0 acceptance criteria passed.
- No forbidden exchange operation is reachable from connector API.
- API Key READ-only permission confirmed.
- Public/private isolation and secret redaction tests pass.
- No unresolved critical/high issue.
- Clean environment install and reproducible dependency lock.
- Integration, fault and soak evidence attached.
- Runbooks for auth expiry, IP rejection, rate limit, WS reconnect, reconciliation failure and rollback approved.
- Release tag points to tested commit; main branch is untouched unless separately approved.
- Rollback restores last known-good connector configuration and code.

## 14. Monitoring & Maintenance — Stage 14

Monitor per endpoint/channel/resource:
- connection state, authentication state, subscription acknowledgements.
- request latency, HTTP status and API error code.
- rate-limit backoff, retries and circuit state.
- WebSocket reconnects, token refresh and subscription resync.
- queue depth, overflow and dispatcher lag.
- event age, snapshot age and reconciliation drift.
- trusted/untrusted duration and epoch changes.
- persistence latency, failures and duplicate suppression.
- process memory, CPU and dependency/security advisories.

Alerts must be actionable and avoid including secrets or personal account data. Every incident has timestamp, affected resource, epoch, sanitized reason, recovery status and runbook reference.

## 15. Engineering governance and reporting policy

- Work strictly in the 14-stage order. Stages may overlap only when dependencies and evidence justify it.
- Complete one bounded work package at a time; do not spread attention across unrelated components.
- Inspect before edit. Preserve healthy code. Make the smallest safe change.
- Before every repository write, re-fetch branch HEAD and target file SHA. Never write to main.
- After each write, re-fetch the file and branch HEAD and verify the exact content.
- Record tests as NOT RUN unless actually executed.
- Never label a package complete from code presence alone.
- Keep public and private status separate.
- No production credentials or live private calls without explicit authorization and a documented approved test plan.
- Do not ask for API key/secret in chat.

### Required report template for every package
1. Current Stage
2. Technical Investigation
3. Research Findings
4. Engineering Changes
5. Validation Evidence
6. Root Cause Analysis
7. Acceptance Criteria
8. Remaining Work
9. Next Engineering Action

### Allowed status vocabulary
- `COMPLETE AND TESTED`
- `IMPLEMENTED BUT NOT VALIDATED`
- `NOT IMPLEMENTED`
- `BLOCKED`
- `NOT SUPPORTED`
- `NOT RUN`

## 16. Initial repository gap snapshot

Based on the current branch review:
- Existing Nobitex public REST orderbook + Centrifugo WS adapter: present.
- Existing public runtime with bounded reconnect/bootstrap/anti-entropy: present.
- Existing public trust bridge and canonical order-book path: present.
- Existing Nobitex network route abstraction: present.
- Existing private API Key signer/client: not found in reviewed files.
- Existing private REST account reader: not found.
- Existing private WebSocket JWT/channel client: not found.
- Existing current WebSocket host: mismatch found; source code uses `wss://ws.nobitex.ir`, while official API News announces `wss://wss.nobitex.ir` and says old host disabled.
- Public adapter currently covers order book; ticker/trade/market-stat coverage must be inventoried separately.
- Full account data models, private reconciliation, durable incident sink, bounded downstream Data Hub and release runbooks require focused audit.

This is an initial gap snapshot, not a test result. Current test baseline must be run at the current HEAD before any code change.

## 17. Immediate next work package

`NOB-01 — Nobitex Official Contract & OpenAPI Registry`

Tasks:
1. Retrieve current official OpenAPI files for public REST, private REST and WebSocket where available.
2. Pin source URLs, retrieval date, version/hash and schema files.
3. Build an endpoint/channel inventory with method, path, auth, permission, rate limit, request/response schema, timestamp units, decimal fields and pagination.
4. Classify each operation as ALLOW, DENY or BLOCKED.
5. Identify all current code references to the old WebSocket host.
6. Define deterministic contract fixtures and acceptance tests.
7. No production credentials, no live private API calls and no code implementation in this package.

Exit: an independently implementable, version-pinned Nobitex contract with no guessed endpoint, permission, field or protocol behavior.
