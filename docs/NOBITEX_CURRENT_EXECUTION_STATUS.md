# LUNA — Nobitex Current Engineering Execution Status

- Review date: 2026-11-19
- Repository: `malune313-creator/LUNA-Arbitrage`
- Working branch: `test/nobitex-live-connectivity`
- Reviewed HEAD before this commit: `277251af3d068c9f659318fd1b75eac9587cc6bf`
- Scope: Nobitex only; Public market data + Private account data, strictly READ-only
- Authority: This file is the current execution-status supplement to `NOBITEX_DATA_ACQUISITION_MASTER_EXECUTION_BLUEPRINT.md`.
- Legacy note: `NOBITEX_14_STAGE_STATUS.md` describes an earlier Public-only scope and must not be used as the current scope definition without reconciliation.

## 1. Scope and safety boundary

- Exchange: Nobitex only.
- Public REST and documented public WebSocket market data are in scope.
- Private REST and documented private WebSocket are in scope only after security and contract approval.
- Private API key permission must be exactly `READ`.
- LUNA must not create/manage keys or perform order placement, amendment, cancellation, deposits, withdrawals, address generation, or account mutation.
- Enforce exact method + exact path + validated typed parameters/body allowlisting; deny by default.
- Never request credentials in chat or commit credentials, signatures, JWTs, websocketAuthParam, PII, or private response dumps.
- Preserve financial precision as source strings or Decimal; never use binary float for financial values.
- Public and Private paths must have separate clients, queues, health, trust states, and failure domains.

## 2. Current repository evidence

The following files were fetched from the working branch and their contents inspected:
- `tools/nobitex_adapter.py` — public order-book REST/WebSocket adapter exists; production WebSocket hostname is set to `wss://wss.nobitex.ir/connection/websocket`.
- `tools/nobitex_feed_runtime.py` — bounded public feed runtime exists.
- `tools/nobitex_feed_bridge.py` — public order-book trust bridge exists.
- `tests/test_nobitex_adapter.py` — contains a hostname assertion and adapter tests.
- `docs/NOBITEX_ENDPOINT_CONTRACT_REGISTRY.json` — machine-readable registry exists, status is `IMPLEMENTED BUT NOT VALIDATED`.
- `docs/NOBITEX_PRIVATE_API_CONTRACT_RESEARCH.md` — private API research exists, but signing and endpoint-specific contract details still require authoritative closure.
- `docs/NOBITEX_DATA_ACQUISITION_MASTER_EXECUTION_BLUEPRINT.md` — master scope, architecture and work-package plan exists.

Important evidence limitation:
- This review inspected files and repository metadata only.
- No test suite was executed in this review.
- No live REST or WebSocket smoke test was executed in this review.
- Historical CI/live-run identifiers in older status documents are historical evidence only and are not re-certified against the reviewed HEAD.

## 3. Fourteen-stage status

| # | Stage | Current status | Exit condition |
|---:|---|---|---|
| 1 | System Mapping | IMPLEMENTED BUT NOT VALIDATED | Reconcile current source tree, modules, dependencies and the legacy Public-only status document. |
| 2 | Research | IMPLEMENTED BUT NOT VALIDATED | Close official API-key guide evidence, endpoint-level auth support, signing canonicalization and unresolved schema conflicts. |
| 3 | Exploration | IMPLEMENTED BUT NOT VALIDATED | Record viable signer, REST client, SDK and recovery alternatives with evidence. |
| 4 | Evaluation | IMPLEMENTED BUT NOT VALIDATED | Approve selected approaches only after contracts and security constraints are resolved. |
| 5 | Requirements & Specification | IMPLEMENTED BUT NOT VALIDATED | Convert each endpoint/channel into typed requirements and measurable acceptance criteria. |
| 6 | Modeling | IMPLEMENTED BUT NOT VALIDATED | Finalize canonical envelopes, trust state machines, error taxonomy and recovery models. |
| 7 | Architecture Design | IMPLEMENTED BUT NOT VALIDATED | Reconcile public implementation with the complete Public + Private architecture and review interfaces. |
| 8 | Engineering | IMPLEMENTED BUT NOT VALIDATED | Existing public components are present; remaining work includes contract completion and unimplemented subsystems. |
| 9 | Validation | NOT RUN | Execute current-HEAD unit, contract, integration and protocol tests; retain machine-readable evidence. |
| 10 | Problem Diagnosis & Resolution | NOT RUN | Diagnose actual current-HEAD failures and close root causes with regression tests. |
| 11 | Integration & System Testing | NOT RUN | Prove REST/WS, trust gate, recovery, storage and downstream delivery together. |
| 12 | Optimization | NOT IMPLEMENTED | Measure latency, throughput, queue pressure, memory and recovery before optimizing. |
| 13 | Completion & Release | NOT IMPLEMENTED | Clean install, pinned dependencies, security review, runbooks, release candidate and rollback evidence. |
| 14 | Monitoring & Maintenance → Re-plan | NOT IMPLEMENTED | Metrics, alerts, incident persistence, protocol drift checks and recurring recovery drills. |

## 4. Active work package — NOB-01 Official Contract Registry

Status: `BLOCKED` for API-key signer implementation pending authoritative closure of the signing contract; remaining registry work continues.

### Required closure items
1. Re-fetch the current official API-key guide and archive its exact source/version or dated evidence.
2. Confirm canonical message construction: timestamp representation, HTTP method casing, exact path, query inclusion/order/encoding, and raw body bytes.
3. Confirm signature encoding, key decoding and Ed25519 key-size expectations.
4. Confirm timestamp tolerance and clock requirements from official evidence.
5. Confirm API-key READ support for every intended private endpoint individually.
6. Resolve documented method/schema conflicts before adding endpoints to the executable allowlist.
7. Create sanitized deterministic signing test vectors; never use a user's real private key.
8. Build negative tests for altered body, query, method, timestamp, missing headers, invalid signature and disallowed routes.
9. Validate the JSON registry against a versioned schema and generate contract tests from approved entries.

### Explicit hold points
- Do not implement a production signer while canonicalization is ambiguous.
- Do not call private endpoints or request credentials as part of this research phase.
- Do not infer replay, sequence, or recovery semantics from transport offsets.
- Do not treat HTTP 200 alone as application success; validate the response status and error code.

## 5. Work-package sequence

1. NOB-01 — official contract registry and contract tests.
2. NOB-02 — Public REST ingestion.
3. NOB-03 — Public WebSocket ingestion and channel contracts.
4. NOB-04 — canonical models and normalization.
5. NOB-05 — integrity, freshness, snapshot and reconciliation.
6. NOB-06 — Private READ-only connector, only after NOB-01 and security approval.
7. NOB-07 — durable storage, bounded data hub and recovery.
8. NOB-08 — security, monitoring, integration, release and maintenance.

Parallel research is permitted only when it does not mutate shared implementation or bypass a dependency gate.

## 6. Engineering policy and acceptance evidence

Every work package must report:
1. Current Stage
2. Technical Investigation
3. Research Findings
4. Engineering Changes
5. Validation Evidence
6. Root Cause Analysis
7. Acceptance Criteria
8. Remaining Work
9. Next Engineering Action

Use only these status labels:
- `COMPLETE AND TESTED`
- `IMPLEMENTED BUT NOT VALIDATED`
- `NOT IMPLEMENTED`
- `BLOCKED`
- `NOT SUPPORTED`
- `NOT RUN`

Evidence levels:
- E0 — design or assertion
- E1 — static inspection
- E2 — unit test
- E3 — component integration test
- E4 — live protocol test
- E5 — controlled fault injection and recovery proof
- E6 — sustained soak and load test

A stage may advance only when its acceptance criteria are supported by the required evidence. Failed validation returns to Problem Diagnosis & Resolution; the root cause determines whether work returns to Research, Requirements, Modeling, Architecture or Engineering.

## 7. Next engineering action

Continue NOB-01 by resolving the official API-key signing contract and endpoint-specific READ authorization evidence. Then implement deterministic signer contract tests using synthetic fixed vectors. Do not implement live private access until NOB-01 is accepted and the security gate is approved.
