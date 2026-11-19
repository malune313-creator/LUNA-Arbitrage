# NOB-01 — Nobitex Endpoint & Channel Contract Registry

- Review date: 2026-11-19
- Official source snapshot: `nobitex/docs-api@master` tree `d5330f026fda422f4f7c4ac3b8f1c8e9be3ee681`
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
| PUB-TRADES | GET | `/v2/trades/:symbol` | None | 60/min | PARTIAL | Official example returns `status` and `trades[]` with `time` (Unix ms), `price`, `volume`, `type`; exact sample shows 20 latest; `all` unsupported. |
| PUB-STATS | GET | `/market/stats` | None | 20/min | PARTIAL | Optional `srcCurrency`, `dstCurrency`; both omitted returns all markets. Global Binance stats are deprecated. |
| PUB-OHLC | GET | `/market/udf/history` | None | Not stated in the source section | PARTIAL | UDF arrays `s,t,o,h,l,c,v`; `from`/`to` are Unix seconds; `countback` takes precedence over `from`; max 500 candles/request; `page` supports paging; supported resolutions include 1/5/15/30m, 60/180/240/360/720m and D/2D/3D. |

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
| PRIV-WALLETS | GET | `/users/wallets/list` | 20 per 2 minutes | PARTIAL | Read-only GET; response `wallets[]` includes currency, balance, blockedBalance and activeBalance. Avoid using depositAddress/depositInfo fields; they are not required for this project. |
| PRIV-BALANCE | POST | `/users/wallets/balance` | 60/2min | PARTIAL | Read-only despite POST; one currency wallet balance. |
| PRIV-ORDER-STATUS | POST | `/market/orders/status` | 300/min | PARTIAL | Lookup by `id` or `clientOrderId`; id takes precedence; clientOrderId search limited to open statuses. |
| PRIV-ORDERS | GET | `/market/orders/list` | 30/min | PARTIAL | Default page size 100; max 1000; do not combine `page` and `fromId`. |
| PRIV-TRADES | GET | `/market/trades/list` | 30/min | PARTIAL | Current docs-api master describes last 3 days; response `trades[]` + `hasNext`; fields include id, orderId, market, timestamp (ISO-8601), type, price, amount, total, fee. src/dst filters must be paired. Retention/page-size claims from older research require re-verification. |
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
| WS-PUB-CANDLE | `public:candle-{MARKET_SYMBOL}-{RESOLUTION}` | Public | Periodic OHLC candle updates (approximately every 10 seconds); documented resolutions match UDF list. | VERIFIED-DOC |
| WS-PUB-TRADES | `public:trades-{MARKET_SYMBOL}` | Public | Trade event fields: `price` string, `time` Unix ms, `type` buy/sell, `volume` string. | VERIFIED-DOC |
| WS-PUB-STATS | `public:market-stats-{MARKET_SYMBOL}` / `public:market-stats-all` | Public | 24-hour market statistics; monetary fields are strings, `isClosed` boolean, `dayChange` documented numeric. | VERIFIED-DOC |
| WS-PRIV-ORDERS | `private:orders#{websocketAuthParam}` | JWT + websocketAuthParam | User order events. | PARTIAL |
| WS-PRIV-TRADES | `private:trades#{websocketAuthParam}` | JWT + websocketAuthParam | User trade events; message schema in current official docs uses ISO-8601 `timestamp`; do not rename it to `time` without a separately verified newer contract. | PARTIAL |

The WebSocket overview also lists public trades, OHLC and market-status channels; exact channel names and payload contracts must be extracted before implementation.

Current official connection page lists:
- Main URL in the legacy docs-api source: `wss://ws.nobitex.ir/connection/websocket`; however, the official Nobitex API News channel subsequently announced `wss://wss.nobitex.ir/connection/websocket` as the new address and explicitly stated the old address is disabled. **Operational target: `wss://wss.nobitex.ir/connection/websocket`**, subject to controlled smoke validation.
- Testnet URL in the docs-api source: `wss://testnetws.nobitex.ir/connection/websocket`; production hostname change does not establish a testnet hostname change.
- The current docs-api source says maximum 100 simultaneous connections per IP (not 100 per user per node).
- Channel cap: 450 per connected client; official API News reports increase from 300 to 450.
- Empty ping `{}`; docs-api source says a raw client must answer with empty pong within 25 seconds (not 20 seconds).
- Official Centrifugo SDK manages ping/pong.
- Fossil delta is documented with official SDKs; do not enable it with a non-SDK client unless Fossil decoding/recovery is implemented.

Hostname resolution: the official Nobitex API News channel explicitly announces `wss://wss.nobitex.ir/connection/websocket` as the new production address and says the previous address is disabled. This supersedes the stale `ws.nobitex.ir` value in the docs-api source. The repository adapter still requires a dedicated change and controlled unauthenticated smoke test; this documentation correction does not itself validate network reachability.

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

## 7A. Corrections from source-level extraction (2026-11-19)

The previous draft contained contract inaccuracies. The official source files now inspected directly are:
- `source/includes/_market_data.md` blob `e5245cf0c29b166b31283d09277b223fed2869fc`
- `source/includes/_market_trade.md` blob `d441aa3c5dd1fc57135de14f589b9f4d8d781931`
- `source/includes/_user_data.md` blob `060b3e84a7e743bd6066d2314992108e0a22bcd1`
- `source/includes/_websocket.md` blob `f0275ec0cee4d7f5c79027aa20c6b75951a7b8cc`

Corrections:
1. `/users/wallets/list` is documented as GET, not POST; limit is 20 requests per 2 minutes.
2. `/users/wallets/balance` is documented as POST and returns `balance` as a string; source recommends fixed-precision arithmetic.
3. The private trades REST section in current docs-api master describes the last 3 days, not the 180-day retention in the previous draft. Treat retention as unresolved until newer API docs establish it.
4. Private trade WebSocket example uses `timestamp` as an ISO-8601 string. Previous draft's `time` statement was incorrect for this channel.
5. Profile response contains extensive PII and bank details. It must not be stored or logged. Extract only `websocketAuthParam` in-memory if strictly required; profile method presentation is inconsistent (curl/contract says GET while an HTTPie example says POST), so contract-test or obtain clarification before enabling this call.
6. The docs-api master WebSocket page confirms `wss://ws.nobitex.ir/connection/websocket`; the separate API-news hostname discrepancy remains an operational verification item.
7. The old docs-api examples use legacy `Authorization: Token` examples. They are not authority for the new API-key authentication flow. New API-key signing must be implemented only against the dedicated current API-key guide; never mix legacy token auth and API-key signing.

## 7B. Additional field-level schemas extracted

### PUB-OB3
- Success envelope: `status="ok"`.
- `lastUpdate`: integer Unix milliseconds.
- `lastTradePrice`: string monetary value.
- `asks`, `bids`: arrays of `[price_string, amount_string]` tuples.
- `/all` returns a market-keyed map; validate each market independently.

### PUB-TRADES
- Success envelope: `status="ok"`; `trades` array.
- Each trade: `time` integer Unix milliseconds, `price` string, `volume` string, `type` (`buy`/`sell`).

### PUB-STATS
- Success envelope: `status="ok"`; `stats` keyed by market.
- Monetary/volume fields are strings; `isClosed` boolean; `dayChange` string.
- Do not consume deprecated `global` Binance data.

### PUB-OHLC
- Response is UDF shape: `s`, `t[]`, `o[]`, `h[]`, `l[]`, `c[]`, `v[]`.
- `t[]` is Unix seconds; OHLCV numeric arrays are documented as numbers. Convert to Decimal from their original JSON token/string representation where feasible; never perform financial arithmetic in binary float.
- `s` may be `ok`, `no_data`, or `error`; handle each explicitly.

### PRIV-WALLETS
- Success envelope: `status="ok"`; `wallets[]`.
- `balance`, `blockedBalance`, `activeBalance` are monetary strings in examples; optional integer fiat-conversion fields exist.
- Do not ingest/store address and deposit metadata for this project.

### PRIV-BALANCE
- Request body: `{ "currency": "<currency>" }`.
- Response: `status="ok"`, `balance` string.

### PRIV-ORDERS
- Success envelope: `status="ok"`; `orders[]`.
- Important fields include `id`, `type`, `execution`, `status`, `srcCurrency`, `dstCurrency`, `price`, `amount`, `matchedAmount`, `averagePrice`, `fee`, `created_at`, `clientOrderId`.
- Status filters include `all`, `open`, `done`, `close`; legacy `active`/`undone` are not supported.
- Default page size 100; max 1000; `page` and `fromId` cannot be combined; `fromId` mode supports `pageSize`.

### PRIV-ORDER-STATUS
- Read-only POST body requires at least one of `id` or `clientOrderId`; `id` takes precedence.
- Response envelope `status="ok"`, object `order`.
- `clientOrderId` is documented as experimental and only searches open/active/inactive orders.

### PRIV-TRADES
- Success envelope: `status="ok"`; `trades[]`; `hasNext` boolean.
- Trade fields include `id`, `orderId`, `market`, ISO-8601 `timestamp`, `type`, `price`, `amount`, `total`, `fee`.
- Both `srcCurrency` and `dstCurrency` filters must be provided together or both omitted.

### WS-PRIV-ORDERS
- Message includes `orderId`, `eventTime` (Unix ms), `lastFillTime` (Unix ms, nullable), `status`, `side`, `orderType`, `marketType`, `amount`, `filledAmount`, `avgFilledPrice`, `fee`, and nullable last-trade fields.
- Monetary fields are strings in examples. Validate nullable fields and enums strictly.

### WS-PRIV-TRADES
- Message includes `id`, `orderId`, `srcCurrency`, `dstCurrency`, ISO-8601 `timestamp`, `type`, `price`, `amount`, `total`, `fee`.
- Use `id` for deduplication only after verifying uniqueness/scope semantics; do not assume replay ordering.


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


## 7C. Transport and channel inventory correction (2026-11-19)

Fresh source-level review of the current official docs-api master and the official Nobitex API News channel found these corrections to the previous registry text:

1. The official API News channel explicitly announced the production WebSocket URL as `wss://wss.nobitex.ir/connection/websocket` and stated the previous hostname is disabled. The docs-api source still contains the legacy `wss://ws.nobitex.ir/connection/websocket`; operational configuration must follow the newer official announcement, but a controlled smoke test remains NOT RUN.
2. The docs-api connection section states a maximum of 100 simultaneous connections per IP (not 100 per user per node).
3. The docs-api connection section states that raw clients must answer the empty `{}` ping with an empty `{}` pong within 25 seconds (not 20 seconds).
4. Official API News states the per-connection channel cap increased from 300 to 450. The docs source also shows 450.
5. Additional documented public channels are now included in the inventory: `public:candle-{MARKET_SYMBOL}-{RESOLUTION}`, `public:trades-{MARKET_SYMBOL}`, `public:market-stats-{MARKET_SYMBOL}`, and `public:market-stats-all`.
6. Public candle events use `t` (Unix seconds) and `o/h/l/c/v` numeric JSON values in the example; preserve original JSON numeric lexemes before Decimal conversion where the parser permits it. Public trade events use `time` (Unix milliseconds), `price` and `volume` monetary strings, and `type` buy/sell. Public market-stats events include string monetary values, boolean `isClosed`, and numeric `dayChange` in the docs table.
7. The private trade channel uses ISO-8601 `timestamp` in the currently inspected source example and field table; do not apply the public trade channel's `time` field to private trades.

Sources: current official docs-api master files `source/includes/_websocket.md` and `source/includes/_market_data.md`; official Nobitex API News channel https://t.me/s/NobitexAPINews (production hostname change and 450-channel update). These corrections are documentation evidence only; no live endpoint test was run.
