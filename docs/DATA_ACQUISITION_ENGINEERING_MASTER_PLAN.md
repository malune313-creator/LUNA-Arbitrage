# LUNA Data Acquisition — Engineering Master Plan & Execution Policy

- Version: 1.0
- Date: 2026-11-18
- Repository: `malune313-creator/LUNA-Arbitrage`
- Working branch: `test/nobitex-live-connectivity`
- Reviewed branch HEAD before this plan: `f51ed9175e51fe75c01f0ba959d650e0657651c7`
- Scope authority: `docs/DATA_ACQUISITION_SCOPE_AND_GAP_ANALYSIS.md`
- Venues: Nobitex (pilot), Bitpin, Ramzinex
- Access: Public API + authenticated Private API, read-only only

## 1. Purpose and binding scope

This plan governs engineering work only for LUNA's Data Acquisition & Exchange Connectivity subsystem. The subsystem connects to approved exchange APIs, collects permitted public and private data, validates and normalizes it, preserves provenance/freshness, and publishes it through a stable interface to downstream LUNA modules.

Out of scope: arbitrage logic, strategy, opportunity detection, profitability calculations, trading decisions, risk decisions, order placement/amend/cancel, deposits, withdrawals, account changes and API-key permission changes.

A private API key must be configured with the minimum read-only permissions supported by the exchange. The application must independently enforce a code-level endpoint/channel allowlist. No order-write, fund-transfer, withdrawal, address-generation, account-control or API-key-management operation may be implemented or invoked. A documented authentication/session handshake may use a POST only when its sole effect is issuing/refreshing a read session and the official contract confirms this.

## 2. Engineering inventory — workstreams and required controls

### WS-01 Exchange contract and API research
- Official API documentation and version/date.
- Base URLs, environments and TLS requirements.
- REST paths, methods, query/path parameters and pagination.
- WebSocket URL, protocol, channel naming, subscription acknowledgement and heartbeat.
- Authentication method, signature canonicalization, timestamp/nonce rules, token lifecycle and expiry.
- Permission/scope matrix and IP allowlist behavior.
- Rate limits by endpoint, IP, API key and WebSocket connection.
- Error codes, retry semantics, maintenance/deprecation notices.
- Exact field definitions, units, decimal precision, timestamps and symbol mapping.
- Source provenance and confidence per claim.
Acceptance: every implemented operation has an official source, documented request/response schema, permission requirement and test fixture. Unverified behavior is explicitly blocked, never guessed.

### WS-02 Public REST transport
- Connection/session lifecycle, timeouts, TLS verification and deterministic proxy policy.
- GET-only public request allowlist.
- HTTP status/content-type/body-size/JSON validation.
- Pagination, cursor handling and snapshot semantics.
- Rate pacing, 429 handling, Retry-After only where semantics are verified.
- Bounded retries with exponential backoff and jitter; no retry storms.
- Request IDs, sanitized errors and latency metrics.
Acceptance: malformed, oversized, wrong-content-type, timeout, 429 and 5xx responses fail safely; no unbounded retry or uncontrolled request loop.

### WS-03 Public WebSocket transport
- Connection, subscribe, acknowledgement and unsubscribe lifecycle.
- Heartbeat/ping-pong and transport liveness separate from market activity.
- Reconnect and resubscribe semantics.
- Publication parsing and bounded non-blocking callback queue.
- Queue overflow invalidates the affected stream epoch; never silently drop data.
- Offset/sequence semantics: transport offsets must not be misrepresented as exchange sequence.
- Snapshot bootstrap, stream reconciliation and resynchronization.
Acceptance: reconnect, disconnect, malformed publication, duplicate, out-of-order, queue overflow and quiet-market scenarios are tested. Trust is revoked on continuity loss.

### WS-04 Private authentication and authorization
- Credential type, key identifier, secret storage and rotation.
- Signature algorithm and exact canonical signing string.
- Timestamp/nonce generation, drift tolerance and replay protection.
- Token issuance/refresh/expiry only where officially documented.
- Read-only permission selection and IP allowlist.
- Private endpoint/channel allowlist enforced before network call.
- Separate public/private sessions, queues, metrics and error handling.
- Secret/token redaction in logs, exceptions, traces and crash reports.
- Credential invalidation and safe shutdown.
Acceptance: positive auth, wrong key, wrong secret, expired token, bad signature, timestamp drift, replay, missing permission, IP rejection and secret-redaction tests pass. Tests prove forbidden write endpoints/channels cannot be called.

### WS-05 Private REST data acquisition
Where officially supported and permitted:
- Account/profile metadata only when necessary.
- Wallet/balance: total, available, locked/in-orders and asset identifier.
- Open orders and order status as read-only observations.
- Order history with pagination.
- User fills/trade history with pagination and deduplication.
- Fee/account limits only if official read endpoints exist and are needed.
- Snapshot reconciliation and polling cadence within rate limits.
Acceptance: each resource has schema, pagination, timestamp, identity key, deduplication key and consistency tests. Unsupported resource is marked NOT SUPPORTED, not emulated.

### WS-06 Private WebSocket data acquisition
- Private token/session handshake and channel authorization.
- User/order/fill/balance channels only when officially documented.
- Subscription confirmation, heartbeat and reconnect.
- Event identity, sequence/offset and replay/recovery behavior.
- Snapshot + stream reconciliation and REST anti-entropy where appropriate.
- Private stream isolation and access revocation.
Acceptance: no private stream is enabled without verified auth/channel contract and event schema. Missing events or continuity ambiguity force resync or untrusted state.

### WS-07 Canonical data model and normalization
Canonical domains:
- Venue, account reference (non-secret), market/symbol and asset metadata.
- Ticker, bid/ask, order-book snapshot/update, public trade.
- Balance and balance snapshot/update.
- Open order, order-history record, user fill.
- Connection/authentication state and incident.
Common envelope fields:
- `venue`, `source`, `resource_type`, `symbol/asset`, `account_ref` (private only).
- `exchange_event_id` / documented sequence when available.
- `exchange_timestamp`, `received_at_utc`, `received_monotonic_ns`.
- `connection_epoch`, `schema_version`, `is_snapshot`, `trust_state`.
- `raw_payload_hash` and safe provenance metadata where useful.
Rules:
- Preserve raw numeric strings at transport boundary; parse prices, quantities and balances with Decimal.
- Never infer units, quote currency, asset precision or symbol equivalence.
- Keep exchange time separate from local UTC and monotonic receive time.
- Use immutable typed models and explicit schema versions.
Acceptance: round-trip, precision, unit, missing-field, unknown-field, symbol mapping, timestamp and venue-isolation tests pass.

### WS-08 Validation, freshness and integrity
- Structural and semantic schema validation.
- Positive/finite Decimal values and exchange-specific precision constraints.
- Timestamp type, timezone and future-skew validation.
- Stale-data thresholds by resource class.
- Duplicate detection and idempotency.
- Sequence/offset continuity only where contract proves semantics.
- Order-book sorting, crossed-book and snapshot/update consistency.
- Balance and order identity consistency.
- Trust states: TRUSTED, STALE, INCOMPLETE, UNAUTHENTICATED, UNRECONCILED, INVALID.
Acceptance: invalid/stale/incomplete/unauthenticated data cannot cross the downstream trust gate. All time-dependent logic supports injected clocks for deterministic tests.

### WS-09 Resilience and lifecycle
- Bounded queues and explicit backpressure.
- Single owner for retries and connection epochs.
- Retryable vs permanent error classification.
- Bounded exponential backoff with jitter and caps.
- Circuit-breaker or cooldown only where justified by measured failure behavior.
- Clean cancellation, shutdown and resource closure.
- REST anti-entropy and snapshot recovery.
- No random proxy rotation or silent route fallback.
Acceptance: deterministic fault-injection proves recovery, fail-closed behavior, no duplicate concurrent retry owners, no task leaks and no silent loss.

### WS-10 Storage, replay and downstream interface
- Append-only event persistence for audit/replay where required.
- Safe storage schema and migrations.
- Idempotency keys and duplicate handling.
- Retention, rotation, disk-full and corruption behavior.
- Read API / event interface for downstream consumers.
- Bounded dispatcher and consumer backpressure.
- Contract versioning and compatibility tests.
Acceptance: downstream consumers receive only validated canonical events; persistence failures are observable and do not silently claim delivery.

### WS-11 Security and privacy
- Secret manager/environment injection; never store secrets in repository.
- Least privilege and key rotation runbook.
- TLS verification; no disabled certificate checks.
- Redaction of API keys, signatures, tokens, account identifiers and sensitive payload fields.
- No secrets in test snapshots, CI logs, telemetry or exception strings.
- Dependency pinning, lock file, vulnerability review and reproducible install.
- Minimize personal/account data collection and retention.
- Separate credentials per venue/environment.
Acceptance: automated secret scan, redaction tests, dependency reproducibility and security review pass.

### WS-12 Observability and operations
- Connection state, auth state and stream trust state.
- Request/response counts, latency, rate-limit responses and retry counts.
- Queue depth/overflow, reconnects, epoch changes and resync counts.
- Last successful public/private read per resource.
- Data age and event lag.
- Durable incident records, structured logs, metrics and actionable alerts.
- Runbooks for invalid credentials, rate limits, API changes, stale data and exchange outage.
Acceptance: incidents are durable and actionable; alerting does not expose secrets; operators can identify venue, resource and failure reason.

### WS-13 Test engineering and release
- Unit tests with deterministic fixtures.
- Contract/schema tests against official examples.
- Negative and boundary tests.
- Integration tests with mocks/sandbox where available.
- Live tests only with explicit approval, read-only credentials and controlled limits.
- Fault injection: DNS, TLS, timeout, 429, 5xx, disconnect, malformed payload, clock skew, queue saturation, disk failure.
- Regression suite and clean-install CI.
- Soak tests and measured SLOs before production readiness.
Acceptance: every test result is reproducible and linked to commit/workflow evidence. Historical results do not validate new private scope.

## 3. Venue-by-venue execution order

### Pilot 1 — Nobitex
1. Complete official API-key contract extraction and permission matrix.
2. Verify read-only REST resources and private WebSocket contract.
3. Write endpoint/channel allowlist and threat model.
4. Extend requirements and canonical private data models.
5. Implement private auth client and read-only REST in isolation.
6. Add private WS only if officially supported and verified.
7. Integrate through trust-gated pipeline and storage.
8. Run mock, negative, integration, live read-only and soak tests.
9. Close acceptance gates before starting the next venue.

### Venue 2 — Bitpin
Repeat the same gates using Bitpin's own official authentication/token and private endpoint contracts. Reuse only proven generic abstractions; retain venue-specific behavior.

### Venue 3 — Ramzinex
Remain research-only until official private API documentation or written confirmation establishes authentication, read-only permission, endpoint and event contracts. No guessed private calls or credential use.

## 4. Canonical system model

```text
                    CONFIG / SECRET PROVIDER
                       |             |
                 Public config   Read-only credentials
                       |             |
              +--------v-------------v---------+
              |      Venue Connector Host     |
              |  (Nobitex / Bitpin / Ramzinex) |
              +--------+-------------+---------+
                       |             |
                 PUBLIC PATH     PRIVATE PATH
                 REST / WS       Auth REST / WS
                       |             |
                 Raw ingestion  Raw ingestion
                       |             |
                 Schema parse   Schema parse
                       +------v------+
                       | Normalization|
                       +------v------+
                       | Validation & |
                       | Integrity     |
                       +------v------+
                       | Freshness /  |
                       | Trust Gate    |
                       +------+-------+
                              |
                    Canonical Data Events
                              |
                 +------------+-------------+
                 |                          |
            Event Storage             Bounded Data Hub
                 |                          |
             Replay/Audit             LUNA Data Interface
                                            |
                                      Downstream modules

   Cross-cutting: Rate Limiting | Retry/Recovery | Metrics/Logs/Alerts
                  Security/Redaction | Schema Versioning | Tests
```

### Trust-state transitions
- Raw data starts UNVALIDATED.
- Schema/semantic validation success moves it to VALIDATED.
- Freshness, identity, sequence/reconciliation and auth checks move it to TRUSTED.
- Any disconnect, overflow, expired auth, stale timestamp, sequence ambiguity or reconciliation failure revokes trust for the affected resource/epoch.
- A fresh snapshot and successful reconciliation are required before trust is restored.
- Public and private trust states are independent; one path cannot silently certify the other.

## 5. Fourteen-stage execution governance

Each venue and each bounded work package must pass through the same stages. Stages are not marked complete merely because a document exists.

1. System Mapping — map code, dependencies, data flow, API operations, ownership and gaps.
   Exit: reviewed inventory and dependency map.
2. Research — official docs, protocol, auth, limits, schema, errors and version evidence.
   Exit: source-backed contract; unknowns explicitly blocked.
3. Exploration — compare implementation options, SDKs, transports, recovery and storage choices.
   Exit: alternatives and trade-offs recorded.
4. Evaluation — score options on security, correctness, maintainability, testability and operational risk.
   Exit: documented decision and rejected alternatives.
5. Requirements & Specification — functional, non-functional, security, data and acceptance requirements.
   Exit: versioned spec and endpoint/channel allowlist.
6. Modeling — canonical entities, state machines, event envelopes, failure and trust transitions.
   Exit: model and invariants reviewed.
7. Architecture Design — component boundaries, interfaces, task ownership, data flow and failure isolation.
   Exit: architecture decision record and test plan.
8. Engineering — implement one bounded increment on working branch; preserve healthy code.
   Exit: code review-ready diff and unit tests.
9. Validation — run deterministic unit, contract, security and relevant integration tests.
   Exit: evidence attached to commit; failures logged.
10. Problem Diagnosis & Resolution — root cause, reproduce, fix, regression test.
    Exit: root cause and fix verified; no symptom-only patch.
11. Integration & System Testing — end-to-end, cross-resource, cross-venue contract and fault tests.
    Exit: all integration acceptance gates pass.
12. Optimization — profile real measurements; tune queues, polling, latency and resource usage.
    Exit: before/after metrics and no correctness regression.
13. Completion & Release — security review, documentation, reproducible package, rollback and release gates.
    Exit: explicit sign-off; no production claim without evidence.
14. Monitoring & Maintenance — metrics, alerts, incident response, API drift and dependency updates.
    Exit: operational owner, runbooks and review cadence defined.

## 6. Work-package execution template

Every increment must record:
1. Work Package ID and venue/resource.
2. Current stage (1–14).
3. Scope and explicit exclusions.
4. Technical investigation and official sources.
5. Findings and unknowns.
6. Design/model changes.
7. Engineering changes and files touched.
8. Tests executed (exact command/workflow and result).
9. Validation evidence and commit SHA.
10. Root cause and regression evidence when applicable.
11. Acceptance criteria: PASS / FAIL / BLOCKED.
12. Remaining work and next bounded action.

No test is reported as passed unless it was actually executed. If execution is unavailable, status is NOT RUN / BLOCKED, with the reason.

## 7. Definition of Done

A venue is complete only when:
- Public and officially supported private read-only resources in scope are implemented.
- Unsupported resources are explicitly documented as NOT SUPPORTED.
- The endpoint/channel allowlist is enforced and negative tests prove write operations are unreachable.
- Authentication, token expiry/renewal, permission failures and secret redaction are tested.
- Data schemas, precision, timestamps, freshness, deduplication and recovery are validated.
- Bounded queues, resync, persistence and downstream delivery are tested.
- CI, clean install, dependency pinning and security checks pass.
- Live read-only tests and soak evidence meet explicitly agreed operational thresholds.
- Runbooks, metrics, alerts, release and rollback instructions exist.
- No unresolved critical/high issue remains.

## 8. Status vocabulary

- COMPLETE AND TESTED — implementation and relevant evidence are present.
- IMPLEMENTED BUT NOT VALIDATED — code exists but acceptance tests/evidence are incomplete.
- NOT IMPLEMENTED — no implementation exists.
- BLOCKED — cannot proceed safely because an official contract, permission or external dependency is missing.
- NOT SUPPORTED — venue explicitly does not offer the resource/capability.
- NOT RUN — test was not executed.

## 9. Immediate next bounded work package

`NOB-PRIV-01 — Nobitex Private API Contract Verification`

Scope:
- Extract current official API Key guide and current official API docs.
- Record signing algorithm, canonical request string, headers, timestamp/nonce rules, clock tolerance, error codes and token/session lifecycle.
- Build a read-only endpoint/channel permission matrix for balances, open orders, order history, fills and private user events.
- Confirm which endpoints require a specific READ permission and which operations are authentication-only.
- Identify all undocumented or ambiguous behavior as BLOCKED.
- Produce fixture-backed request/response examples without real credentials.

Out of scope for this increment:
- No production credential.
- No private network call.
- No code implementation until contract review and allowlist approval.
- No order-write or fund operation.

Exit gate:
A second engineer can independently implement a read-only Nobitex client from the recorded official contract without guessing authentication, permissions, field semantics or endpoint behavior.
