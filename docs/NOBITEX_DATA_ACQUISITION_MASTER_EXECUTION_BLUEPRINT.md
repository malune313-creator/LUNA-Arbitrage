# LUNA — Nobitex Data Acquisition Master Execution Blueprint

- Version: 1.0
- Date: 2026-11-19
- Scope: Nobitex only; Public market data + Private account data (READ-only)
- Repository: malune313-creator/LUNA-Arbitrage
- Working branch: test/nobitex-live-connectivity
- Status: PLANNED BASELINE; this document does not claim implementation or validation.

## 1. Mission and system boundary

Deliver a reliable, normalized, provenance-preserving and freshness-controlled data layer from Nobitex to LUNA. The deliverable is not merely a socket connection. It is a trusted data service with explicit health, bounded buffering, deterministic recovery, durable evidence and a fail-closed downstream interface.

In scope:
- Public REST and documented public WebSocket market-data ingestion.
- Private REST and documented private WebSocket ingestion, strictly read-only and only with an API key whose permission is exactly READ.
- Validation, normalization, integrity, freshness, reconciliation, storage, bounded data distribution, monitoring and maintenance.

Out of scope:
- Bitpin, Ramzinex or any other exchange.
- Order placement, modification, cancellation, deposit, withdrawal, address generation, API-key management or any account mutation.
- Arbitrage strategy, profitability calculations, trading decisions and execution.

Security boundary:
- Exact method + exact path + validated typed parameters/body allowlist; deny by default.
- HTTP method alone is not a safety classification because documented read-only endpoints may use POST.
- Credentials are created and stored by the operator outside chat and outside source control.
- No credentials, signatures, JWTs, websocketAuthParam, PII or sensitive account fields in logs, fixtures, telemetry or Git.
- Private access permission must be exactly READ.
- Public and private paths have separate clients, credentials, queues, health, trust state and failure domains.

## 2. Definition of the final product

The subsystem is accepted only when it can:
1. Acquire documented data through controlled REST and WebSocket paths.
2. Preserve source values, source timestamps, receive timestamps and provenance.
3. Validate schema, types, precision, symbol identity and semantic invariants.
4. Normalize into versioned canonical events and snapshots.
5. Detect stale, missing, duplicate, out-of-order, malformed, crossed or unreconciled data.
6. Revoke trust immediately when continuity or correctness is uncertain.
7. Recover by creating a new stream epoch, obtaining an authoritative snapshot and reconciling before republishing.
8. Persist data and incident evidence without blocking transport callbacks.
9. Distribute only trusted data through bounded downstream interfaces.
10. Expose measurable health, latency, queue pressure, clock health and recovery status.
11. Support deterministic tests, fault injection, clean installation, release and rollback.
12. Detect API contract drift and operational degradation.

## 3. Work package register

One active work package at a time. Independent research may run in parallel only if it does not mutate shared implementation.

| ID | Work package | Deliverable | Dependency |
|---|---|---|---|
| NOB-01 | Official contract registry | Versioned REST/WS contract registry and source traceability | None |
| NOB-02 | Public REST ingestion | Safe clients, pacing, raw envelopes and schema validation | NOB-01 |
| NOB-03 | Public WebSocket ingestion | Session lifecycle, subscriptions, heartbeat and bounded queue | NOB-01 |
| NOB-04 | Canonical models and normalization | Versioned market/account models and deterministic normalizers | NOB-02, NOB-03 |
| NOB-05 | Integrity, freshness and reconciliation | Trust state machines, epochs, stale/gap detection, REST/WS reconciliation | NOB-04 |
| NOB-06 | Private READ-only ingestion | Signer/client, private REST/WS, reconciliation and PII minimization | NOB-01 + security approval |
| NOB-07 | Storage, Data Hub and recovery | Durable evidence, restart recovery and bounded downstream interface | NOB-04, NOB-05, NOB-06 |
| NOB-08 | Security, observability, integration and release | Metrics, alerts, runbooks, fault/soak tests, clean install and rollback | NOB-02..NOB-07 |

A package closes only after acceptance evidence, documentation and regression tests are retained.

## 4. Implementation checklist

### A. Contract and API governance
- Exact REST base URLs and WebSocket production/test hosts.
- HTTP method, exact path, path/query/body types and constraints.
- Auth mode, permission scope, signature canonicalization and timestamp tolerance.
- Response envelopes, required/optional/nullable fields, enums and error schemas.
- Rate limits, pagination, backoff fields and temporary-ban behavior.
- WebSocket channel names, payload envelopes, subscription acknowledgement, heartbeat and close behavior.
- Exchange timestamps, units, precision, ordering, deduplication and replay semantics.
- Source URL, repository ref/blob SHA, retrieval date and confidence for every contract field.
- Conflicts remain BLOCKED; no guessed contract values.

### B. Public REST
- Market/symbol discovery where documented.
- Order-book snapshot, depth, recent trades, market statistics and OHLC where documented.
- Request timeout, TLS validation, content-type and HTTP status handling.
- Exchange application-level status validation even when HTTP status is 200.
- Per-endpoint rate pacing, bounded retries and backoff.
- Pagination and completeness tracking.
- Raw response envelope with source and receive clocks.
- Strict parser and schema-version tagging.

### C. Public WebSocket
- Correct official endpoint and explicit route configuration.
- Connect, subscribe, acknowledgement, unsubscribe and shutdown lifecycle.
- SDK-managed heartbeat or contract-correct ping/pong.
- One reconnect owner; no competing nested retry loops.
- Auto-resubscribe is a continuity break unless continuity is proven.
- Bounded callback queue; overflow invalidates the stream epoch.
- Full/delta mode only when exact decoding and recovery contract are implemented.
- Preserve transport offset as metadata only; never infer exchange sequence.
- Enforce connection-per-IP and channel-count limits.

### D. Private READ-only ingestion
- Operator creates API key outside the application with exactly READ permission.
- Ed25519 implementation follows the current official guide and fixed test vectors.
- Canonical signing bytes include exact timestamp, method, full path/query and raw body according to current contract.
- Timestamp drift monitoring and safe clock synchronization.
- Exact method/path/typed payload allowlist; deny all unlisted requests.
- Wallet inventory/balances, order status/list and user trades only where required.
- Private WS JWT acquisition, expiry and channel-auth contract.
- Profile endpoint stays disabled until method ambiguity and necessity are resolved; if approved, extract only websocketAuthParam in memory and discard PII.
- No private balance WS is assumed without official documentation; REST polling is a separately approved alternative.
- Private trust state and health are independent of public feeds.

### E. Canonical models and normalization
- Versioned immutable models.
- Stable venue, symbol, market, source and stream identifiers.
- Decimal-safe monetary representation; preserve source strings.
- Separate exchange event time, UTC receive time and monotonic receive time.
- Separate exchange sequence from transport offset.
- Explicit nullable/unknown values; no silent coercion.
- Normalized order books, trades, stats, candles, balances, orders and fills.
- Schema evolution policy and compatibility tests.

### F. Integrity, freshness and trust
- Required-field and type validation.
- Positive finite Decimal validation for prices/quantities where applicable.
- Order-book sorting, duplicate-level policy and crossed-book checks.
- Timestamp validity, future skew and monotonicity checks.
- Staleness thresholds per data type; no universal threshold assumed.
- Deduplication keys and uniqueness scope documented per event type.
- Gap detection only where an actual exchange sequence/cursor is documented.
- REST/WS reconciliation with explicit comparable fields and timestamp semantics.
- Independent public/private trust state machines.
- Queue overflow, parser/schema error, disconnect, auth expiry, stale snapshot or failed reconciliation revokes trust for the affected resource.
- No downstream publication while trust is revoked.
- Recovery requires a new epoch, authoritative baseline and successful reconciliation.

### G. Time and clock
- NTP/OS synchronization status.
- Wall-clock offset measurement and drift alerts.
- Monotonic clock for durations and timeouts.
- Store exchange timestamp, receive UTC timestamp and monotonic receive timestamp separately.
- Define maximum future skew and stale thresholds per feed from observed evidence.
- Detect wall-clock jumps; do not use wall-clock for elapsed-duration measurement.

### H. Storage and recovery
- Append-only canonical event archive or equivalent durable event log.
- Atomic snapshot/checkpoint writes.
- Schema version and provenance stored with every record.
- Idempotent restart recovery and duplicate-safe replay.
- Loading storage never alone restores trust.
- Corruption detection and retention policy.
- Disk-full/write-failure behavior safely revokes trust or halts publication.
- Storage I/O isolated from WebSocket callbacks.

### I. Data Hub and downstream contract
- Bounded queues with explicit overflow policy.
- Publish only canonical, validated and trusted data.
- Per-feed health/trust metadata accompanies data.
- Backpressure metrics and consumer lag.
- Consumer isolation so one slow subscriber cannot block ingestion.
- Versioned interface and compatibility tests.
- No silent dropping, stale replay or public/private domain mixing.

### J. Security and privacy
- Secrets manager/environment injection; no hardcoded secrets.
- Redaction allowlist for logs and telemetry.
- No PII persistence from profile responses.
- TLS verification and certificate validation.
- Least privilege, READ-only key and method/path allowlist.
- Dependency pinning and vulnerability review.
- Safe auth expiry, key rotation and revocation handling.
- Security negative tests for forbidden operations.

### K. Observability and operations
- Connection/subscription state, epoch, trust state and last-good timestamp.
- REST latency, WS receive latency and end-to-end publish latency.
- Queue depth, high-water mark, overflow count and consumer lag.
- Rate-limit responses, retry counts and backoff duration.
- Schema errors, stale events, reconciliation failures and duplicate counts.
- Clock offset and time-jump incidents.
- Private auth health without exposing tokens/signatures.
- Structured incident records, alert thresholds, runbooks and recovery drills.

### L. Validation and release
- Unit, property, contract, negative, boundary and regression tests.
- Component integration tests at actual module boundaries.
- Controlled read-only live smoke tests.
- Fault injection: DNS failure, TCP reset, half-open, proxy loss, REST timeout, rate limit, auth expiry, malformed payload, queue overflow, stale snapshot and storage failure.
- Repeated soak tests under active and quiet-market conditions.
- Clean environment install, dependency lock and reproducible CI.
- Release candidate, security review, operational runbook, rollback and post-release verification.

## 5. Proposed canonical data envelope

Logical model only; not yet a finalized serialization schema.

    CanonicalEnvelope<T> {
      schema_version: string
      event_id: string
      venue: "nobitex"
      access_domain: "public" | "private"
      data_type: string
      symbol: string | null
      source_transport: "rest" | "websocket"
      source_endpoint_or_channel: string
      connection_epoch: integer
      exchange_event_time: timestamp | null
      received_at_utc: timestamp
      received_monotonic_ns: integer
      exchange_sequence: integer | null
      transport_offset: string | integer | null
      payload: T
      validation_state: "valid" | "invalid"
      trust_state: "trusted" | "untrusted"
      provenance_ref: string
    }

Model invariants:
- exchange_sequence stays null unless official evidence proves its semantics.
- transport_offset is never copied into exchange_sequence.
- monetary values use decimal strings or Decimal-compatible representation.
- raw source payload retention is subject to privacy and retention controls.
- event_id follows a documented deterministic identity strategy and does not imply exchange uniqueness without proof.

Proposed payload types:
- OrderBookSnapshot: bids, asks, last_trade_price, exchange_update_time.
- PublicTrade: documented trade identity if available, price, amount, side, event_time.
- MarketStats: market identity, prices, volume, change and closed state.
- Candle: interval, open_time, OHLCV and partial/completed state if documented.
- WalletBalance: currency, total, blocked and available (private).
- UserOrder: identity, side, type, status, amount, filled amount, average price, fee and event time.
- UserTrade: trade/order identity, market, side, price, amount, total, fee and timestamp.

## 6. Proposed trust state machine

    STOPPED -> CONNECTING -> SUBSCRIBING -> SYNCING -> LIVE_TRUSTED

    Any integrity/continuity/auth/freshness failure:
    LIVE_TRUSTED -> DEGRADED -> RESYNCING -> SYNCING
    or DEGRADED -> STOPPED after retry exhaustion.

Rules:
- Every transition has an attributable event and is recorded.
- A new transport connection creates a new epoch.
- Reconnect or SDK auto-resubscribe revokes trust until re-bootstrap.
- Queue overflow, parser failure, stale baseline, clock anomaly or reconciliation failure revokes trust.
- Only the bootstrap/reconciliation coordinator opens the trust gate.
- Public and private state machines are independent.
- Unknown states fail closed.

## 7. Time, freshness and SLO model

Do not hardcode production SLO values before measuring current behavior and defining the use case.

Measure:
- REST request latency and success rate.
- WS connection and subscription acknowledgement latency.
- Exchange-event-to-receive latency where exchange time is reliable.
- Receive-to-canonical and canonical-to-consumer latency.
- Queue depth and consumer lag.
- Time since last good snapshot/event per data type.
- Recovery time for each controlled fault.
- Clock offset and maximum observed drift.

SLO approval defines measurement window and p50/p95/p99, freshness per data type, maximum recovery time, queue utilization, availability target, exclusions, environment and evidence level.

## 8. Mandatory 14-stage execution policy

Stages are iterative, not ceremonial. Failed gates return to the earliest affected stage. No stage is skipped.

1. System Mapping — map code, runtime boundaries, data flow, dependencies, ownership, trust domains and failure modes. Output: source map and gap register.
2. Research — inspect current official Nobitex contracts, protocol and SDK semantics. Output: dated evidence register with source hashes and unresolved conflicts.
3. Exploration — compare implementation alternatives, recovery paths, parsers, storage and retry ownership. Output: alternatives and failure analysis.
4. Evaluation — score correctness, security, recoverability, maintainability, performance and operational cost. Output: selected option and rejected alternatives.
5. Requirements & Specification — define functional/non-functional requirements, invariants and measurable acceptance criteria. Output: approved specification.
6. Modeling — define schemas, state machines, sequence diagrams, timing, idempotency, concurrency, epochs and failure models. Output: reviewed logical/physical model.
7. Architecture Design — define module boundaries, interfaces, ownership, deployment, trust and security boundaries. Output: architecture decisions and interface contracts.
8. Engineering — implement the smallest coherent increment; avoid unrelated refactors. Output: code, tests and migration notes.
9. Validation — run unit, contract, static, boundary and component tests. Output: commands, environment, commit SHA and retained test results.
10. Problem Diagnosis & Resolution — isolate root cause, reproduce, fix and add regression tests. Output: incident/root-cause record and regression proof.
11. Integration & System Testing — test module boundaries, REST/WS coordination, storage, recovery and fault scenarios. Output: integration and fault matrix.
12. Optimization — optimize only after correctness; measure before/after throughput, latency, CPU, memory and queue pressure. Output: benchmark report.
13. Completion & Release — verify acceptance, security, packaging, documentation, rollback and release approval. Output: release candidate and signed checklist.
14. Monitoring & Maintenance — metrics, alerts, runbooks, contract drift, incident response, dependency/API update cadence and recovery drills. Output: operational ownership plan.

## 9. Mandatory work-package report

Every update must contain:
1. Current Stage
2. Technical Investigation
3. Research Findings
4. Engineering Changes
5. Validation Evidence
6. Root Cause Analysis
7. Acceptance Criteria
8. Remaining Work
9. Next Engineering Action

Every task uses exactly one status:
- COMPLETE AND TESTED
- IMPLEMENTED BUT NOT VALIDATED
- NOT IMPLEMENTED
- BLOCKED
- NOT SUPPORTED
- NOT RUN

Evidence labels:
- E0 design/assertion
- E1 static review
- E2 deterministic unit tests
- E3 component integration
- E4 live protocol test
- E5 fault-injection/recovery
- E6 sustained soak/load

No historical CI result proves a newer commit. Re-run tests at the exact target SHA.

## 10. Git and change-control policy

- Work only on test/nobitex-live-connectivity.
- Do not modify main without explicit approval.
- Before every write, re-read branch HEAD and target file SHA.
- If branch HEAD or target SHA differs from reviewed values, stop and re-inspect.
- One focused change per commit where practical.
- No mass rewrite, renaming or refactor without dependency mapping and tests.
- Read back every created/updated file and verify expected content.
- Never claim local test execution when only GitHub source was inspected.
- No live API request until contract, safety scope and test plan are approved.

## 11. Definition of Done

A work package is COMPLETE AND TESTED only if:
- Scope and acceptance criteria are explicit.
- Official contract evidence is traceable.
- Implementation matches approved models and interfaces.
- Positive, negative, boundary and failure tests pass.
- Integration tests cover relevant real boundaries.
- Required live read-only tests have run and sanitized evidence is retained.
- No unresolved critical/high issue remains in scope.
- Secrets/PII review passes.
- Logs, metrics, trust state and recovery are documented.
- Clean install/dependency state is reproducible where applicable.
- Rollback/recovery steps exist.
- Results identify exact commit SHA, command, environment and test run.

Otherwise status remains IMPLEMENTED BUT NOT VALIDATED, NOT IMPLEMENTED, BLOCKED or NOT RUN.

## 12. Initial execution order

1. NOB-01: finish official contract registry, API-key guide verification, conflict resolution and machine-readable schema validation.
2. NOB-02: public REST clients and endpoint contract tests.
3. NOB-03: public WebSocket sessions and channel contract tests.
4. NOB-04: canonical versioned models and Decimal-safe normalization.
5. NOB-05: integrity, freshness, trust lifecycle and REST/WS reconciliation.
6. NOB-06: private READ-only signer/client/REST/WS only after security and contract approval.
7. NOB-07: durable storage, restart recovery and bounded Data Hub.
8. NOB-08: observability, fault matrix, repeated soaks, release and maintenance.

The order changes only when a documented dependency or evidence finding justifies it. Private API must not block public market-data work, but cannot be enabled before its security gate.

## 13. Current baseline at creation

- Branch HEAD before this document: fc106df4d8e7606cf55673c06c09cbc5970edce6.
- Machine-readable endpoint/channel registry: created and read back; contract tests NOT RUN.
- Production WebSocket hostname correction: committed and read back; tests NOT RUN.
- Public order-book runtime, bridge, anti-entropy and integrity modules exist and require revalidation at current HEAD.
- Public endpoint coverage beyond order book is incomplete.
- Private signer/client and private account ingestion are not established by current source inspection.
- Full current-HEAD test suite: NOT RUN in this work package.
- Live smoke test against the new production hostname: NOT RUN.
- No claim of production readiness is made.

## 14. Immediate next engineering actions

1. Revalidate current HEAD and run a clean baseline of targeted existing tests.
2. Verify the current official API Key signing guide and construct sanitized fixed test vectors.
3. Resolve each BLOCKED/PARTIAL contract field or preserve it as a hard implementation block.
4. Complete NOB-01 machine-readable schema validation and contract-test harness.
5. Begin NOB-02 public REST incrementally, starting with order-book contract, then trades/stats/OHLC.
6. Keep private API disabled until signing, endpoint allowlist and privacy review are accepted.
