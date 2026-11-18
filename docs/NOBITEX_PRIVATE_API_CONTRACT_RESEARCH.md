# NOB-PRIV-01 — Nobitex Private API Contract Verification

- Work package: NOB-PRIV-01
- Review date: 2026-11-18
- Scope: Nobitex private account data, read-only REST and private WebSocket
- Repository branch: `test/nobitex-live-connectivity`
- Research status: `IMPLEMENTED BUT NOT VALIDATED` (documentation checkpoint only)
- Code changes: none
- Live private API calls: none
- Credentials accessed: none

## 1. Purpose and hard boundaries

Establish a source-backed contract for a future Nobitex read-only private data adapter. This document does not authorize credential creation, private API calls, account changes, order placement, cancellation, transfer, deposit, withdrawal, or key management.

Allowed project capabilities:
- Read wallet inventory and balances.
- Read open/order history and individual order status.
- Read spot trade/fill history.
- Read wallet/account transaction history only where explicitly approved.
- Receive private order and trade events over WebSocket.

Explicitly forbidden:
- `TRADE`, `WITHDRAW`, `DEPOSIT`, `ADDRESS_BOOK`, `OTP`, `VIP_CREDIT` permissions.
- Any write-capable business operation.
- Any request method/path not explicitly listed in the adapter allowlist.
- API key creation/update/deletion by LUNA.
- Logging, storing, or publishing credentials, signatures, personal profile data, or WebSocket authorization parameters.

Important: HTTP method alone is not a safety boundary. Some documented read-only endpoints use POST. Enforce exact (method, path) allowlisting.

## 2. Official primary sources

The following are official Nobitex sources and were checked on the review date:

1. API-key guide: https://apidocs.nobitex.ir/api_key/api-key-guide
2. API-key creation contract: https://apidocs.nobitex.ir/api_key/create-api-key
3. User data index: https://apidocs.nobitex.ir/user_data/اطلاعات-کاربر
4. Wallet list: https://apidocs.nobitex.ir/user_data/لیست-کیف-پول-های-کاربر
5. Wallet balance: https://apidocs.nobitex.ir/user_data/دریافت-موجودی-یک-کیف-پول
6. Wallet transaction list: https://apidocs.nobitex.ir/user_data/لیست-تراکنش-های-یک-کیف-پول
7. Account transaction history: https://apidocs.nobitex.ir/user_data/تاریخچه-تراکنش-ها
8. Spot order status: https://apidocs.nobitex.ir/spot_trade/مشاهده-وضعیت-سفارش
9. Spot order list: https://apidocs.nobitex.ir/spot_trade/فهرست-سفارش-های-کاربر
10. Spot trade list: https://apidocs.nobitex.ir/spot_trade/فهرست-معاملات-کاربر
11. WebSocket overview: https://apidocs.nobitex.ir/websocket/وب-سوکت
12. Private WebSocket token: https://apidocs.nobitex.ir/websocket/get-websocket-token
13. Private order channel: https://apidocs.nobitex.ir/websocket/websocket-private-orders-channel
14. Private trade channel: https://apidocs.nobitex.ir/websocket/websocket-private-trades-channel
15. WebSocket connection: https://apidocs.nobitex.ir/websocket/websocket-connection
16. API FAQ / IP restrictions: https://apidocs.nobitex.ir/faq

The official GitHub documentation source is https://github.com/nobitex/docs-api. The current online API-key guide is newer/more specific for API-key authentication than legacy Token examples in older source files. For API-key behavior, use the online official API-key guide and endpoint-specific current pages as the contract.

## 3. Authentication contract

### 3.1 Preferred authentication mode

Use API Key authentication, not username/password bot login and not a copied account-session token.

Required headers on API-key-supported endpoints:
- `Nobitex-Key`: public key identifier.
- `Nobitex-Signature`: URL-safe Base64 Ed25519 signature.
- `Nobitex-Timestamp`: Unix time in seconds, UTC.

### 3.2 Canonical signing message

The official guide defines the signed byte sequence as:

```text
timestamp + METHOD + full_path + raw_body
```

Where:
- `timestamp` is the exact string sent in the header.
- `METHOD` is uppercase HTTP method.
- `full_path` includes the full path and query string.
- `raw_body` is the exact body bytes sent; empty string for no body.

The exact serialized body must be signed. Whitespace, JSON key order, and newline bytes affect the signature. Build the body once, sign those bytes, and send those same bytes; do not independently serialize twice.

Algorithm: Ed25519. The official Python example URL-safe-Base64-decodes the private key and constructs an Ed25519 private key from the decoded bytes, then signs the UTF-8 payload and URL-safe-Base64-encodes the signature.

Production timestamp tolerance: maximum 30 seconds difference from server time. A synchronized system clock is therefore a hard operational dependency. Clock skew must fail closed; do not keep retrying a stale timestamp.

### 3.3 Key permission and lifecycle

For LUNA, create/use a key with exactly:
- `permissions = READ`

Do not add `TRADE`, `WITHDRAW`, `DEPOSIT`, `ADDRESS_BOOK`, `OTP`, or `VIP_CREDIT`.

Official guide states:
- `READ` is for reading user information, orders, wallets, withdrawals, portfolio and similar data.
- `TRADE` includes spot/margin order creation, cancellation/change and balance conversion.
- `WITHDRAW` controls withdrawal operations.
- `DEPOSIT` controls deposit identifiers/addresses.
- Key permissions cannot be changed after creation.
- Key creation requires an `X-TOTP` header.
- Private key is displayed only once at creation.
- Up to 20 active keys per user.
- IP whitelist accepts up to 15 IPv4/IPv6 addresses.
- Key expiry can be set; exact acceptable expiry constraints should be captured from the create-key request schema before any user-side key creation.

LUNA must not call `POST /apikeys/create`, `POST /apikeys/update/{key}`, or `POST /apikeys/delete/{key}`. The user creates and manages the key manually in Nobitex. Do not request secrets in chat. Store credentials only in a secret manager or local environment outside version control.

### 3.4 Network requirement

The official FAQ says API requests must originate from an Iranian IP address. This is an exchange-side access requirement, not a reason to bypass exchange controls. Before live integration, validate that the deployment egress is permitted and stable. Do not assume a proxy/VPN workaround is acceptable.

### 3.5 Legacy token flow

Older documentation describes `Authorization: Token ...` and automated `POST /auth/login/`. This is a separate authentication scheme and must not be mixed with API-key signing. LUNA private connector design should use API Key unless the official current endpoint contract explicitly says API-key authentication is unsupported. No password-based login automation is in scope.

## 4. Private REST endpoint inventory

Base URL (production): `https://apiv2.nobitex.ir`

All entries below require the `READ` permission according to the current official API-key guide or endpoint page. Exact request/response schemas must still be captured into fixtures from the current endpoint documentation before implementation.

| Priority | Method | Path | Purpose | Documented rate limit | Decision |
|---|---|---|---|---|---|
| P0 | POST | `/users/wallets/list` | List user's wallets | 20/min | ALLOW |
| P0 | POST | `/users/wallets/balance` | Read one currency wallet balance | 60/2 min | ALLOW |
| P0 | GET | `/market/orders/list` | Read order list/history | 30/min | ALLOW |
| P0 | POST | `/market/orders/status` | Read a specific order by id/clientOrderId | 300/min | ALLOW |
| P0 | GET | `/market/trades/list` | Read spot fills/trades | 30/min | ALLOW |
| P0 | GET | `/auth/ws/token/` | Mint private WebSocket connection JWT | Not shown on endpoint page | ALLOW |
| P1 | GET | `/users/profile` | Read profile and obtain websocketAuthParam | Not shown on endpoint page | RESTRICTED BOOTSTRAP |
| P1 | GET | `/users/wallets/transactions/list` | Read ledger transactions for a wallet | 60/2 min | CONDITIONAL |
| P1 | GET | `/users/transactions-history` | Read filtered account transaction history | 60/hour | CONDITIONAL |

### Endpoint-specific notes

- `POST /users/wallets/list`: official page recommends POST; READ required; 20 requests/minute.
- `POST /users/wallets/balance`: READ required; 60 requests per 2 minutes. Currency parameter is required; invalid/missing currency yields 400.
- `GET /market/orders/list`: READ required; pagination supported, default page size 100; `fromId` returns one page and `pageSize` maximum is 1000; do not combine `page` and `fromId`.
- `POST /market/orders/status`: READ required; at least one of `id` or `clientOrderId`; id takes precedence if both are sent. Lookup by clientOrderId only covers open states `New`, `Active`, and `Inactive`. States include `Active`, `Done`, `Inactive`, and `Canceled`; a canceled order can have nonzero matched amount.
- `GET /market/trades/list`: READ required; covers the latest 180 days; both `srcCurrency` and `dstCurrency` must be supplied together or both omitted; `fromId` returns trade IDs greater than or equal to the given value; default page size 30, maximum 500, maximum page number 100.
- `GET /auth/ws/token/`: READ required; returns a JWT valid for 1200 seconds. This is a connection token, not the long-lived websocketAuthParam.
- `GET /users/profile`: READ required. The profile response contains personal information and `websocketAuthParam`. If this endpoint is used, parse only the required websocketAuthParam in memory; do not persist/log/publish the rest of the profile response. Confirm whether a dedicated lower-data endpoint is offered before implementation.
- `GET /users/wallets/transactions/list` and `GET /users/transactions-history`: read-only but not essential to the first LUNA account snapshot. Keep disabled until downstream requirements explicitly approve ledger-history ingestion.

### Explicitly excluded READ endpoints

The broad READ permission also allows access to additional read routes, including withdrawal history/details, profile/verification data, notifications, portfolio, and other account information. These are not needed for LUNA's initial market/account data contract and must remain denied by the adapter allowlist unless separately approved.

Do not call any of the following in this work package:
- `/users/wallets/withdraws/list`
- `/withdraws/{withdraw_id}`
- deposit address, deposit identifier, or address-book routes
- bank card/account routes
- referral, security, anti-phishing, or login-history routes
- any endpoint not in the allowlist table

## 5. Private WebSocket contract

### 5.1 Connection

- Production WebSocket: `wss://wss.nobitex.ir/connection/websocket` (latest official API-news announcement; the older `ws.nobitex.ir` address is reported disabled)
- Test WebSocket: `wss://testnetws.nobitex.ir/connection/websocket`
- Protocol: Centrifugo-based.
- Obtain JWT from `GET /auth/ws/token/` using API Key READ authentication.
- JWT validity: 1200 seconds.
- `websocketAuthParam` is obtained from user profile, is a stable per-user channel parameter, and is not itself the JWT.
- Connection authentication uses the JWT; private channel name uses `private:{channelName}#{websocketAuthParam}`.

### 5.2 Documented private channels

| Channel | Pattern | Event purpose | Decision |
|---|---|---|---|
| Orders | `private:orders#{websocketAuthParam}` | Order state/fill lifecycle events | ALLOW |
| Trades | `private:trades#{websocketAuthParam}` | Individual user trade/fill events | ALLOW |

No private balance/wallet-update channel was found in the reviewed official WebSocket documentation. Balance state must therefore be obtained by REST polling/reconciliation unless Nobitex confirms another supported channel.

### 5.3 Event schema observations

Private order event example fields include:
- `orderId`, `clientOrderId`, `marketType`, `orderType`, `side`
- `srcCurrency`, `dstCurrency`
- `amount`, `filledAmount`, `tradeAmount`
- `price`, `avgFilledPrice`, `tradePrice`
- `fee`, `status`
- `eventTime`, `lastFillTime`, `tradeId`

Private trade event example fields include:
- `id`, `orderId`
- `srcCurrency`, `dstCurrency`
- `price`, `amount`, `total`, `fee`
- `type`, `isMaker`
- `time` (Unix milliseconds)

The private trade event documentation marks `timestamp` as deprecated; use `time`.

Treat these examples as observed documented fields, not a guarantee that every event always includes every field. Schema validation must distinguish required from optional fields based on the current full response schema.

### 5.4 Transport behavior and recovery constraints

Official connection documentation states:
- Up to 100 authenticated connections per user per node.
- Up to 450 channels per client connection.
- Direct clients must reply to server ping with empty pong within 20 seconds; official Centrifugo SDKs manage ping/pong.
- `delta: fossil` is supported when using official SDKs; do not enable it in a custom client unless Fossil decoding/recovery is implemented.

Important endpoint correction: the official Nobitex API News channel announced that `wss://wss.nobitex.ir/connection/websocket` is the new WebSocket address and that the previous address is disabled. The legacy documentation/source code still references `wss://ws.nobitex.ir/connection/websocket`; treat the current adapter constant as stale and update it only in a dedicated code package after a controlled endpoint smoke test.

The reviewed docs do not establish a private event replay guarantee, a durable cursor contract, or an exchange-level monotonic sequence for private account events. Therefore:
- Do not treat transport offsets as exchange sequence IDs.
- Do not assume WebSocket events are a complete ledger.
- On connect/reconnect, auth renewal, queue overflow, parser failure, or detected event gap, mark the affected private stream UNTRUSTED.
- Reconcile orders/trades through the REST read endpoints before restoring TRUSTED state.
- Balance must be refreshed through REST because no private balance channel is documented.
- Do not use an unverified delta/replay mechanism.

## 6. Request and response handling rules

- Check both HTTP status and Nobitex JSON `status` / `code`; some older APIs can report application failure in an HTTP 200 response.
- Use machine-readable `code` for branching, not localized `message`.
- On documented 429 responses, honor the response `backOff` in seconds; do not retry earlier.
- Rate limits are endpoint-specific and may be reduced during high market load.
- Repeatedly ignoring rate limits can result in temporary blocking.
- Monetary fields are decimal strings in many responses; parse into Decimal without float conversion.
- Timestamp unit is endpoint/event-specific: WebSocket order event examples use milliseconds; trade event uses `time` in milliseconds; never infer units from field names alone.
- Pagination must be bounded and checkpointed. Never run unbounded history pulls.
- Read-only POST endpoints remain allowed only when the exact method/path pair is allowlisted.

## 7. Proposed adapter allowlist

Initial allowlist (method + exact path; query strings are permitted only through typed, validated parameters):
- `POST /users/wallets/list`
- `POST /users/wallets/balance`
- `GET /market/orders/list`
- `POST /market/orders/status`
- `GET /market/trades/list`
- `GET /auth/ws/token/`
- `GET /users/profile` (bootstrap-only; parse websocketAuthParam, discard remaining PII)
- `GET /users/wallets/transactions/list` (disabled by default pending product approval)
- `GET /users/transactions-history` (disabled by default pending product approval)

Initial WebSocket subscription allowlist:
- `private:orders#{websocketAuthParam}`
- `private:trades#{websocketAuthParam}`

All other methods/paths/channels denied by default. Do not use a generic authenticated request escape hatch.

## 8. Security design requirements

- Enforce `READ` only; validate the permission set before connecting.
- Enforce endpoint allowlist in code, independent of key permissions.
- Keep API public key and private signing key in a secret manager or environment variables outside Git.
- Never print headers, signatures, key material, token, websocketAuthParam, or raw profile responses.
- Redact secrets from exceptions, HTTP debug traces, crash reports, telemetry, and test failure output.
- Use TLS verification; no insecure certificate bypass.
- Keep key IP whitelist restricted to the fixed deployment egress IPs where practical.
- Synchronize host clock; fail closed on timestamp skew.
- Use a separate secret for test and production.
- Never send API secrets through ChatGPT or commit them to the repository.

## 9. Unresolved items / blocked contract details

1. Full JSON request/response schemas and exact parameter types for each P0 endpoint must be captured from the current official OpenAPI definitions and saved as versioned fixtures.
2. The API-key guide lists READ-supported routes, but exact per-endpoint API-key acceptance should be confirmed on every endpoint page before implementation.
3. Exact key expiry constraints and key-creation request schema need a focused read of the current create-key schema. No key should be created by LUNA.
4. Exact API-key error codes for invalid signature, timestamp skew, key expiry, IP whitelist rejection, and permission denial need confirmation from official endpoint/auth docs or Nobitex support.
5. Rate limit for `GET /auth/ws/token/` and `GET /users/profile` is not shown in the reviewed endpoint page; treat as unknown and use conservative pacing.
6. Whether `websocketAuthParam` can be retrieved without reading the full profile (or through a dedicated endpoint) is not established.
7. Whether private channels provide initial state, event replay, ordering guarantees, or stable event IDs/cursors is not established.
8. The docs show private order/trade channels but no private balance channel. Confirm no additional official private account channel exists before declaring the channel inventory final.
9. The exact retention and pagination behavior for account transaction history beyond the stated endpoint-level limits requires schema-level review.
10. Production IP policy must be confirmed for the intended deployment egress before any private connection test.

Items above remain BLOCKED/unknown; do not infer them from unofficial SDKs, community clients, or old Postman examples.

## 10. Negative test plan (no credentials required)

Before any live test, implement contract/unit tests for:
- Missing one of the three API-key headers.
- Wrong signature; modified raw body after signing.
- Query-string order/encoding mismatch.
- Lowercase HTTP method in signing payload.
- Timestamp beyond ±30 seconds.
- Expired/unknown key.
- IP not in whitelist.
- Permission denied.
- Unknown method/path.
- POST to a non-allowlisted write endpoint.
- Attempt to call order add/cancel, transfer, withdrawal, address-book, key management, or OTP route.
- Unexpected redirect or host change.
- HTTP 200 with `status=failed`.
- HTTP 429 with `backOff`.
- Malformed JSON, missing required fields, wrong numeric types.
- Decimal precision preservation.
- Duplicate/out-of-order private events.
- Private WS JWT expiry and refresh failure.
- Queue overflow, reconnect, missing subscription acknowledgement, and REST reconciliation failure.
- PII and secret redaction in logs/traces/exceptions.

## 11. Exit criteria for NOB-PRIV-01

This package is complete only when:
- Current official request/response schemas are captured for all selected P0 endpoints.
- Each endpoint's auth mode, required permission, method/path, parameters, pagination, response fields, timestamp units, rate limit, and error codes are documented.
- API-key signing behavior is covered by deterministic known-vector tests.
- Private WebSocket connection, token renewal, channel names, event schemas, and recovery semantics are documented or explicitly marked unsupported/blocked.
- The exact adapter allowlist and denylist are reviewed.
- A second engineer can implement the read-only client without guessing.
- No credential was used and no account mutation was performed during research.

## 12. Current work package status

- System Mapping: `IMPLEMENTED BUT NOT VALIDATED`
- Official API-key authentication research: `IMPLEMENTED BUT NOT VALIDATED`
- P0 private REST endpoint inventory: `IMPLEMENTED BUT NOT VALIDATED`
- Private WebSocket channel inventory: `IMPLEMENTED BUT NOT VALIDATED`
- Full OpenAPI schema extraction: `NOT IMPLEMENTED`
- API-key negative tests: `NOT IMPLEMENTED`
- Private live integration: `NOT RUN`
- Credential / permission verification: `BLOCKED` (no user-created READ-only key supplied; do not request it in chat)
- Code implementation: `NOT IMPLEMENTED`

No tests were run in this documentation-only checkpoint.
