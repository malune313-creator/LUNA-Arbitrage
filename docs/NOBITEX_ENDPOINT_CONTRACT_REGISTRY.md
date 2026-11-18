# NOB-01 — Nobitex Endpoint & Channel Contract Registry

- Review date: 2026-11-18
- Scope: Nobitex only; public market data and private account data (READ-only)
- Working branch: `test/nobitex-live-connectivity`
- Status: `IMPLEMENTED BUT NOT VALIDATED` (official-doc inventory drafted; not contract-tested)
- Code changes: none; live API calls: none; credentials accessed: none

## 1. Non-negotiable boundaries

Allowed: documented public market-data endpoints/channels and documented private read endpoints/channels with API-key permission exactly `READ`.

Forbidden: order create/amend/cancel, deposits, withdrawals, address generation, account mutation, key creation/update/deletion, and any unlisted method/path/channel. Do not infer permission from HTTP method: documented read-only endpoints can use POST. Enforce exact method + path + typed-parameter allowlisting.

Never request or store credentials in chat, source, Git, fixtures, logs, or telemetry. User creates and stores the API key outside LUNA. Do not log profile PII, signatures, JWTs, or websocketAuthParam. Preserve financial values as strings or Decimal; never binary float.

## 2. Evidence labels

- VERIFIED-DOC: explicitly visible in current official documentation.
- PARTIAL: endpoint/channel is documented, but full schema or edge semantics still require extraction.
- BLOCKED: official evidence conflicts or is insufficient; do not implement based on assumptions.
- NOT-IN-SCOPE: documented operation explicitly forbidden by project policy.

This is an implementation index, not a claim that every endpoint is production-ready.

## 3. Public REST contracts

Base URL shown in official examples: `https://apiv2.nobitex.ir`.

| ID | Method | Path | Auth | Published limit | Status | Notes |
|---|---|---|---|---:|---|---|
| PUB-OB3 | GET | `/v3/orderbook/:symbol` | None | 300/min | PARTIAL | Specific market or `all`; response schema/timestamp semantics need field-level extraction. |
| PUB-DEPTH | GET | `/v2/depth/:symbol` | None | 300/min | PARTIAL | Depth-chart data; distinct from v3 orderbook. |
| PUB-TRADES | GET | `/v2/trades/:symbol` | None | 60/min | PARTIAL | Up to 20 latest trades; `all` unsupported. |
| PUB-STATS | GET | `/market/stats` | None | 20/min | PARTIAL | Optional `srcCurrency`, `dstCurrency`; both omitted returns all markets. Global Binance stats are deprecated. |
| PUB-OHLC | GET | `/market/udf/history` | None | 60/min | PARTIAL | UDF format; max 500 candles/request; 1/5/15/30-minute candles documented for last 7 days; paging via `page`. |

Official references:
- https://apidocs.nobitex.ir/market_data/اطلاعات-بازار
- https://apidocs.nobitex.ir/market_data/دریافت-دفتر-سفارشات-نسخه-۳
- https://apidocs.nobitex.ir/market_data/دریافت-عمق-بازار
- https://apidocs.nobitex.ir/market_data/دریافت-معاملات-اخیر
- https://apidocs.nobitex.ir/market_data/آمار-بازار
- https://apidocs.nobitex.ir/market_data/دریافت-داده-های-ohlc

## 4. Private REST contracts — READ only

Base URL: `https://apiv2.nobitex.ir`. API Key permission must be exactly `READ`.

| ID | Method | Path | Published limit | Status | Notes |
|---|---|---|---:|---|---|
| PRIV-PROFILE | GET | `/users/profile` | Not stated | PARTIAL | Use only if required for `websocketAuthParam`; minimize response and discard unrelated PII. |
| PRIV-WALLETS | POST | `/users/wallets/list` | 20/min | PARTIAL | Read-only despite POST; exact allowlist required. |
| PRIV-BALANCE | POST | `/users/wallets/balance` | 60/2min | PARTIAL | Read-only despite POST; one currency wallet balance. |
| PRIV-ORDER-STATUS | POST | `/market/orders/status` | 300/min | PARTIAL | Lookup by `id` or `clientOrderId`; id takes precedence; clientOrderId search limited to open statuses. |
| PRIV-ORDERS | GET | `/market/orders/list` | 30/min | PARTIAL | Default page size 100; max 1000; do not combine `page` and `fromId`. |
| PRIV-TRADES | GET | `/market/trades/list` | 30/min | PARTIAL | Spot trade history for last 180 days; default page size 30; max 500; max page 100; src/dst filters must be paired. |
| PRIV-WS-TOKEN | GET | `/auth/ws/token/` | Numeric limit not stated | PARTIAL | Requires READ; JWT valid 1200 seconds; token distinct from websocketAuthParam. |
| PRIV-TX-HISTORY | GET | `/users/transactions-history` | 60/hour | BLOCKED-OPTIONAL | Not initial P0; requires separate scope approval and field-level review. |

Not included: deposit address/listing, withdrawals, address book, bank-card/account management, API-key management, or order mutation endpoints.

Official references:
- https://apidocs.nobitex.ir/user_data/اطلاعات-کاربر
- https://apidocs.nobitex.ir/user_data/دریافت-پروفایل-کاربر
- https://apidocs.nobitex.ir/user_data/لیست-کیف-پول-های-کاربر
- https://apidocs.nobitex.ir/user_data/دریافت-موجودی-یک-کیف-پول
- https://apidocs.nobitex.ir/user_data/تاریخچه-تراکنش-ها
- https://apidocs.nobitex.ir/spot_trade/مشاهده-وضعیت-سفارش
- https://apidocs.nobitex.ir/spot_trade/فهرست-سفارش-های-کاربر
- https://apidocs.nobitex.ir/spot_trade/فهرست-معاملات-کاربر
- https://apidocs.nobitex.ir/websocket/get-websocket-token

## 5. WebSocket contracts

| ID | Channel pattern | Auth | Documented behavior | Status |
|---|---|---|---|---|
| WS-PUB-OB | `public:orderbook-{MARKET_SYMBOL}` | Public | Publishes only on book changes; seed from REST v3 before subscribing; uppercase symbols. | VERIFIED-DOC |
| WS-PRIV-ORDERS | `private:orders#{websocketAuthParam}` | JWT + websocketAuthParam | User order events. | PARTIAL |
| WS-PRIV-TRADES | `private:trades#{websocketAuthParam}` | JWT + websocketAuthParam | User trade events; use `time`, not deprecated `timestamp`. | PARTIAL |

The WebSocket overview also lists public trades, OHLC and market-status channels; exact channel names and payload contracts must be extracted before implementation.

Current official connection page lists:
- Main: `wss://ws.nobitex.ir/connection/websocket`
- Testnet: `wss://testnetws.nobitex.ir/connection/websocket`
- Authenticated connection cap: 100 per user per node.
- Channel cap: 450 per connected client.
- Empty ping `{}`; raw clients must answer empty pong within 20 seconds.
- Official Centrifugo SDK manages ping/pong.
- Fossil delta is documented with official SDKs; do not enable it with a non-SDK client unless Fossil decoding/recovery is implemented.

Hostname discrepancy: an earlier API-news notice recorded in project research was interpreted as announcing `wss://wss.nobitex.ir/connection/websocket`, while the currently accessible official connection page lists `wss://ws.nobitex.ir/connection/websocket`. Do not change the production constant based on stale code or this discrepancy alone. Re-check the latest official announcement and perform a controlled unauthenticated connection smoke test before accepting the hostname.

Official references:
- https://apidocs.nobitex.ir/websocket/وب-سوکت
- https://apidocs.nobitex.ir/websocket/websocket-connection
- https://apidocs.nobitex.ir/websocket/websocket-orderbook-channel
- https://apidocs.nobitex.ir/websocket/websocket-private-orders-channel
- https://apidocs.nobitex.ir/websocket/websocket-private-trades-channel
- https://apidocs.nobitex.ir/websocket/get-websocket-token

## 6. Data contract invariants

1. Preserve financial values as source strings or Decimal; never float.
2. Preserve source timestamp, local receive timestamp, source identifier and stream epoch separately.
3. Do not treat Centrifugo publication offset as a proven exchange sequence or replay cursor.
4. Do not assume replay guarantees unless Nobitex documents them.
5. Public and private trust states are isolated.
6. Disconnect, queue overflow, parser/schema error, auth expiry, stale snapshot or failed reconciliation revokes trust for the affected stream/resource.
7. New epoch must bootstrap from authoritative REST snapshot and pass reconciliation before trusted republishing.
8. WebSocket book silence alone is not proof of disconnection.
9. Never publish partial, stale, unauthenticated or unreconciled data downstream.
10. Enforce method + exact path + typed parameters allowlist; method-only filtering is insufficient.

## 7. Current implementation observations

Source inspection on the working branch found:
- `tools/nobitex_adapter.py`: public order-book REST and WebSocket ingestion.
- `tools/nobitex_feed_runtime.py`: bounded reconnect/bootstrap runtime.
- `tools/nobitex_feed_bridge.py` and `tools/nobitex_anti_entropy.py`: publication gating and public-book anti-entropy.
- Adapter constant currently uses `wss://ws.nobitex.ir/connection/websocket`; hostname discrepancy remains unresolved.
- Private signer/client/REST/WS implementation was not established by this package's inspection.
- Full public endpoint inventory and private/public response schemas are not yet contract-tested.

These are source-inspection findings only. No tests were run and no code was changed while drafting this registry.

## 8. NOB-01 acceptance criteria

NOB-01 is not complete until:
- Every in-scope endpoint has method, exact path, auth, permission, parameters, response schema, rate limit, error behavior and numeric/time semantics recorded.
- Every in-scope WS channel has exact name, auth, payload schema, heartbeat/reconnect behavior and recovery constraints recorded.
- Conflicting documentation is resolved or explicitly blocked from implementation.
- A machine-readable registry (JSON/YAML) is generated; unknown fields remain explicitly unknown.
- Contract tests validate parser behavior against official examples and sanitized fixtures.
- Negative tests prove forbidden paths/methods are rejected.
- Every contract field is traceable to an official source or a clearly labeled test observation.

## 9. Remaining work

- Extract full request/response schemas for all P0 public/private endpoints.
- Extract public trades, OHLC, market-status and private channel payloads.
- Resolve WebSocket hostname announcement discrepancy.
- Verify API-key signing and error/rate-limit semantics against current official sources.
- Define machine-readable registry schema and generate its first file.
- Add contract tests and forbidden-operation negative tests.
- Only after review, proceed to implementation changes.

## 10. Work package status

- Official docs navigation and endpoint discovery: `IMPLEMENTED BUT NOT VALIDATED`
- Structured endpoint inventory: `IMPLEMENTED BUT NOT VALIDATED`
- Complete field-level schemas: `NOT IMPLEMENTED`
- Machine-readable contract registry: `NOT IMPLEMENTED`
- Contract tests: `NOT RUN`
- Hostname resolution smoke test: `NOT RUN`
- Private API live validation: `NOT RUN`
- Code changes in this package: none
