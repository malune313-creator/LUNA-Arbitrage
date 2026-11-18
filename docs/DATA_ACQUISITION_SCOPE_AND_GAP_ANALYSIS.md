# LUNA Data Acquisition — Approved Scope & Initial Gap Analysis

- Review date: 2026-11-18
- Repository: `malune313-creator/LUNA-Arbitrage`
- Working branch: `test/nobitex-live-connectivity`
- Baseline HEAD reviewed: `0a067a39503abbdc5b24d9036140ffcc74d91bb7`
- Approved venues: Nobitex, Bitpin, Ramzinex
- Pilot venue: Nobitex
- Approved access: Public API + authenticated Private API, strictly read-only

## 1. Binding scope

This work package owns only exchange data acquisition and connectivity:
- Public REST and WebSocket market data.
- Authenticated read-only account data, where the exchange officially supports it.
- API-key authentication, signing/token acquisition and renewal required to read approved data.
- Normalization, validation, freshness/integrity checks, buffering, persistence, recovery and delivery through a stable data interface.

Explicitly excluded:
- Creating, editing or cancelling orders.
- Placing trades or withdrawals, generating deposit addresses, or changing API-key permissions.
- Any exchange write operation other than a narrowly documented authentication/token-issuance handshake required to establish a read-only session.
- Arbitrage strategy, opportunity detection, profit calculation, risk decisions, execution and position management.

Read-only is an operation-level allowlist, not merely a credential label. Only approved read endpoints and read subscriptions may be called. No withdrawal/trade/account-control scope is to be requested. If an exchange cannot provide sufficiently restricted credentials, its private connector remains disabled until a safe arrangement is confirmed.

## 2. Repository baseline and existing implementation

The working branch is `test/nobitex-live-connectivity`, currently 354 commits ahead of and 0 behind `main` at the reviewed comparison. The branch HEAD at review time was `0a067a39503abbdc5b24d9036140ffcc74d91bb7`. No changes to `main` were made.

### Nobitex
Existing implementation:
- Public REST order-book adapter.
- Public Centrifugo WebSocket subscription.
- Snapshot/stream bootstrap and trust bridge.
- Feed lifecycle, integrity validation, bounded runtime/reconnect and SQLite event storage.
- Existing tests and historical live-probe evidence.

Not present in the reviewed implementation:
- API-key signer/authentication module.
- Private REST account-data adapter.
- Private WebSocket authenticated session/subscriptions.
- Account-data canonical models and private-data persistence contract.

The existing Nobitex research/spec/status documents explicitly describe the former public-only scope and must not be treated as the approved scope going forward.

### Bitpin
Existing implementation:
- Public REST adapter for markets, tickers, order books and recent trades.
- Public Centrifugo WebSocket transport.
- Existing adapter tests and a live-probe workflow.

Not present in the reviewed implementation:
- Credential/token lifecycle for private requests.
- Private read-only REST adapter for wallets, orders, fills and order history.
- Authenticated WebSocket session and private user-channel validation.
- Integrated canonical data pipeline for private account events.

### Ramzinex
Existing implementation:
- A bounded public endpoint reachability probe only.
- Candidate public paths are documented as community-sourced and not yet confirmed against an authoritative official contract.

Not present / not verified:
- A normalized production public adapter.
- Officially verified private authentication and read-only endpoint contract.
- Officially verified private WebSocket support or authenticated market-data feed.

The current Ramzinex status document explicitly blocks authenticated market-data implementation pending authoritative evidence. Community integrations are research leads only and are not accepted as API specifications.

## 3. Initial official-contract research

### Nobitex
- Official API documentation repository: https://github.com/nobitex/docs-api
- Official API documentation site: https://apidocs.nobitex.ir/
- Official API-key guide referenced by Nobitex API News: https://apidocs.nobitex.ir/api_key/api-key-guide
- Official API News channel: https://t.me/s/NobitexAPINews
- Official WebSocket documentation describes authenticated private channels, a WebSocket connection token and user-specific channel parameters.
- Official API News announces API Key support, per-key permission selection, IP allowlists and expiry, and states that authenticated service requests are moving to API Key + digital signature.

Engineering decision:
- Existing token-only authentication notes are stale for the new target.
- The exact current API-key signing contract, permission names, endpoint-level permission matrix, private REST read endpoints and WebSocket token flow must be extracted from the current official API-key guide/OpenAPI before implementation.
- Do not infer the exact READ permission label or signature canonicalization from third-party SDKs.

### Bitpin
- Official developer SDK/specification: https://github.com/bitpin-dev/bitpin-sdk
- Official docs site: https://docs.bitpin.ir/
- The official SDK specification identifies public endpoints and authenticated endpoints using Bearer access tokens, with a credentials/token refresh flow.
- It lists read-only private GET routes for order listing/details, fills, order history, wallets and wallet account numbers.
- It also documents a credential-based WebSocket-info handshake and capability support for private order/trade streams; the exact current private-channel contract must be verified before implementation.
- The same specification also contains POST/DELETE endpoints that can create or cancel orders, create addresses or withdraw. Those are strictly excluded.

Engineering decision:
- Use the official SDK specification as a discovery index, then validate each endpoint's current documentation and request/response schema.
- Do not implement the credential flow until its required fields and credential type are verified from official docs.
- Private WebSocket balance streaming is not assumed; the SDK capability map says watchBalance is unsupported.

### Ramzinex
- Official API documentation entry point: https://ramzinex.com/exchange/apidocs
- The official documentation endpoint could not be retrieved in this review.
- The repository's existing Ramzinex status note and public community integrations describe possible private authentication and account endpoints, but this is not authoritative evidence.

Engineering decision:
- Private Ramzinex remains BLOCKED/UNVERIFIED.
- Do not call candidate private endpoints, request credentials, issue tokens or build a private adapter based solely on community-maintained code.
- Obtain an accessible official API contract or written confirmation from Ramzinex before progressing this adapter.

## 4. Initial data-domain inventory

The target canonical data domains are:
1. Market metadata and supported symbols.
2. Tickers and best bid/ask.
3. Full order-book snapshots and stream updates.
4. Public recent trades and market statistics where supported.
5. Account profile/identity metadata only where required and explicitly approved.
6. Wallet balances (total, available, locked/in-orders where supported).
7. Open orders and order status.
8. Order history.
9. User fills/trade history.
10. Private user trade/order event streams where officially supported.
11. Connection health, authentication health, freshness and provenance metadata.

Sensitive data minimization applies: collect only fields needed by downstream LUNA data consumers. Do not ingest credentials, payment-card data, bank-account data, withdrawal secrets, OTPs or identity documents.

## 5. Cross-venue architecture constraints

- Keep venue-specific adapters separate; do not assume identical authentication or WebSocket semantics.
- Expose common canonical interfaces only after venue-specific validation.
- Keep public and private access paths logically and operationally isolated.
- Use a read-only endpoint/channel allowlist enforced in code, not only configuration.
- Use a separate secret provider; never commit secrets or emit them in logs/errors.
- Preserve exact decimal representations at ingestion; avoid binary float for prices, quantities and balances.
- Preserve exchange time, UTC receive time and monotonic receive time separately.
- Mark data stale, incomplete, unauthenticated or unreconciled as untrusted; fail closed.
- Do not silently merge public and private observations with incompatible symbols, units, timestamps or semantics.
- Never treat an HTTP method alone as proof of safety: a POST authentication/token request may be allowed only if its documented effect is limited to session establishment; any operation that changes orders, funds, addresses, permissions or account state is forbidden.

## 6. Initial issue register

| ID | Venue | Finding | Initial status |
|---|---|---|---|
| DA-001 | All | New approved scope is not reflected in the former Nobitex public-only requirements/spec/status documents | OPEN |
| DA-002 | Nobitex | API-key signing, exact READ scope and current private endpoint permission matrix require official-contract extraction | OPEN |
| DA-003 | Nobitex | Private REST and authenticated WebSocket adapters are not present in the reviewed code inventory | NOT IMPLEMENTED |
| DA-004 | Bitpin | Existing adapter is public-only; private credentials, account reads and authenticated streams are absent | NOT IMPLEMENTED |
| DA-005 | Bitpin | Exact credentials/token and private WebSocket schemas require official documentation validation | OPEN |
| DA-006 | Ramzinex | Official private API contract is not accessible/verified; community references are insufficient | BLOCKED |
| DA-007 | All | Shared read-only allowlist and negative tests preventing write operations are not demonstrated | OPEN |
| DA-008 | All | Canonical private account-data models, provenance and persistence contract are not specified | OPEN |
| DA-009 | All | Venue isolation, secret redaction and authenticated-path observability need cross-venue validation | OPEN |

## 7. 14-stage status after this scope change

| # | Stage | Status | Notes |
|---:|---|---|---|
| 1 | System Mapping | PARTIAL / UPDATE REQUIRED | Existing Nobitex public mapping is useful; cross-venue public+private mapping has begun but is not complete. |
| 2 | Research | IN PROGRESS | Nobitex and Bitpin official-source leads identified; exact auth contracts still need extraction. Ramzinex private contract blocked. |
| 3 | Exploration | NOT STARTED | Compare safe auth/session, private stream and reconciliation approaches after contracts are verified. |
| 4 | Evaluation | NOT STARTED | Select venue-specific designs using documented behavior and test evidence. |
| 5 | Requirements & Specification | NOT STARTED | Produce approved cross-venue read-only requirements and endpoint allowlists. |
| 6 | Modeling | NOT STARTED | Model public/private identities, event envelopes, balances, orders, fills and lifecycle states. |
| 7 | Architecture Design | NOT STARTED | Extend the existing public-feed design without duplicating healthy components. |
| 8 | Engineering | NOT STARTED FOR PRIVATE SCOPE | Existing public Nobitex/Bitpin components remain reusable but are not proof of private connectivity. |
| 9 | Validation | NOT STARTED FOR PRIVATE SCOPE | No private endpoint or authenticated stream test evidence is claimed. |
| 10 | Problem Diagnosis & Resolution | NOT STARTED FOR PRIVATE SCOPE | Diagnose issues as evidence is collected. |
| 11 | Integration & System Testing | NOT STARTED FOR PRIVATE SCOPE | Requires venue-specific and cross-venue tests. |
| 12 | Optimization | NOT STARTED | Requires measured performance data. |
| 13 | Completion & Release | NOT STARTED | Requires security review, acceptance evidence and release gates. |
| 14 | Monitoring & Maintenance | NOT STARTED | Requires metrics, alerts, incident retention and API drift monitoring. |

## 8. Immediate next work package

1. Complete the Nobitex official API-key contract extraction: signing input, headers, timestamp tolerance, READ permission, read-only REST endpoints, private WS token and channel authorization.
2. Build an explicit Nobitex read-only endpoint/channel allowlist and threat model.
3. Extend requirements and canonical models for balances, open orders, order history, fills and private user events.
4. Only after the above review gate, implement the Nobitex private read-only connector and deterministic mocked tests.
5. Keep Bitpin and Ramzinex adapters isolated; do not start their private implementation until their contracts pass the same evidence gate.

## 9. Evidence and limitations

This document records source inspection and documentation research only. No API credentials were requested or used. No private API calls were made. No exchange write operation was attempted. No code tests were run during this review. Historical public Nobitex CI/live results remain historical and do not validate the new private scope.

The working branch is not declared production-ready.
