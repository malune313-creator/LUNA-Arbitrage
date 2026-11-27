# Nobitex Spot Arbitrage — Official Data & API Research Register

Research date: 2026-11-27  
Scope: Nobitex Spot, single-exchange triangular / multi-asset arbitrage.  
Mode: public market-data ingestion, historical replay and local paper simulation only.  
Out of scope: cross-exchange arbitrage, live order placement/amendment/cancellation, withdrawals, and private-account trading.

## 1. Source hierarchy and evidence rules

1. Nobitex official API documentation repository: https://github.com/nobitex/docs-api
2. Official API documentation site: https://apidocs.nobitex.ir/
3. Runtime responses from public endpoints, captured with timestamp and response hash.
4. Written Nobitex support confirmation or current order-form evidence for undocumented market constraints.
5. Third-party pages are discovery leads only; they are not authoritative configuration inputs.

Every value stored by LUNA must include source, observed_at, effective_at if known, market/scope, raw value, normalized value, and validation status. Unknown values stay null/unknown and block paper opportunity acceptance whenever they affect profitability or order validity.

## 2. Public REST endpoints documented by Nobitex

Base host shown in official examples: `https://apiv2.nobitex.ir`

| Purpose | Method and path | Auth | Published limit / note |
|---|---|---:|---|
| System options and market constraints | `GET /v2/options` | No | No input parameters |
| One order book | `GET /v3/orderbook/{SYMBOL}` | No | 300 requests/minute |
| All order books | `GET /v3/orderbook/all` | No | Same order-book endpoint family; verify actual response size/latency |
| Depth chart | `GET /v2/depth/{SYMBOL}` | No | 300 requests/minute; documented as experimental and cached |
| Recent public trades | `GET /v2/trades/{SYMBOL}` | No | 60 requests/minute |
| Market statistics | `GET /market/stats` | No | 20 requests/minute; optional srcCurrency/dstCurrency filters |

### 2.1 System options — `GET /v2/options`

The official documentation describes these relevant response fields:

- `nobitex.allCurrencies`, `activeCurrencies`, `topCurrencies`, `testingCurrencies`
- `nobitex.minOrders`: minimum order notional values by quote-currency group
- `nobitex.amountPrecisions`: amount decimal precision by market
- `nobitex.pricePrecisions`: price decimal precision by market
- `coins[]`: currency identity, display precision and network metadata

Illustrative values in the documentation (NOT a verified live capture):
- `minOrders.rls = "3000000"` (3,000,000 Rial)
- `minOrders.usdt = "11"` (11 USDT)
- `amountPrecisions.BTCIRT = "0.000001"`
- `pricePrecisions.BTCIRT = "10"`
- `amountPrecisions.BTCUSDT = "0.000001"`
- `pricePrecisions.BTCUSDT = "0.01"`

Important semantic guard:
- Do not automatically equate `amountPrecisions` with an exchange-enforced quantity step.
- Do not automatically equate `pricePrecisions` with an exchange-enforced tick size.
- These fields are documented as precision values. The actual accepted increments must be verified per market using current runtime data plus written support confirmation or a non-submitted order-form check.
- Do not infer minimum base quantity from decimal precision.
- The options documentation describes minOrders as minimum Rial/USDT order value; it does not establish a separate minimum base quantity for every market.
- The options schema excerpt does not provide a clearly specified account-specific maker/taker fee-rate field.

## 3. Order-book and market-data semantics

### 3.1 REST order book

`GET /v3/orderbook/{SYMBOL}` returns:
- `status`
- `lastUpdate` (Unix milliseconds in the documented example)
- `lastTradePrice`
- `asks`: [price, quantity] pairs
- `bids`: [price, quantity] pairs

The documentation also shows `/v3/orderbook/all` for all markets. LUNA must preserve raw payloads and normalize price/quantity as decimal strings into Decimal values. Validate positive prices/quantities, ordering, duplicate levels, crossed books, timestamp freshness and market identity.

### 3.2 Depth chart

`GET /v2/depth/{SYMBOL}` returns bids, asks, lastTradePrice and lastUpdate. The documentation calls this experimental and warns that requests less than one second apart may return cached data; it recommends spacing repeated requests by 1–10 seconds. Do not use this endpoint as the primary low-latency feed without measuring cache behavior.

### 3.3 Recent public trades

`GET /v2/trades/{SYMBOL}` returns a trades array with:
- `time` (Unix milliseconds in example)
- `price`
- `volume`
- `type` (buy/sell)

Use for tape/context and reconciliation, not as a substitute for executable order-book depth.

### 3.4 Market statistics

`GET /market/stats` supports optional `srcCurrency` and `dstCurrency` filters and returns fields such as:
- `isClosed`, `bestSell`, `bestBuy`
- `volumeSrc`, `volumeDst`
- `latest`, `mark`, `dayLow`, `dayHigh`
- `dayOpen`, `dayClose`, `dayChange`

The documentation warns that a legacy `global` object for Binance statistics is deprecated. LUNA must not mistake that legacy field for Nobitex-local executable liquidity.

## 4. WebSocket public channels

Official documentation describes the WebSocket endpoint:
`wss://ws.nobitex.ir/connection/websocket`

Public channel patterns:
- `public:orderbook-{SYMBOL}`
- `public:trades-{SYMBOL}`
- `public:market-stats-{SYMBOL}`
- `public:market-stats-all`
- `public:candle-{SYMBOL}-{resolution}`

Order-book publication fields include asks, bids, lastTradePrice and lastUpdate. Trade publications include price, time, type and volume. Market-stat publications include isClosed, bestSell, bestBuy, 24h volumes and daily statistics.

### Fossil / delta warning

The official WebSocket docs show an order-book subscription with `delta: 'fossil'` and explain that clients not using the official SDK must implement Fossil decompression/reconstruction or avoid that flag. LUNA must not treat compressed Fossil deltas as complete snapshots. Until the decoder is implemented and fixture-tested, subscribe without the Fossil delta option and validate the actual payload contract.

### WebSocket validation still required

- Handshake/auth requirements for public channel connection in the selected client implementation.
- Ping/pong and heartbeat behavior.
- Subscribe acknowledgement and reconnect semantics.
- Whether publications are full snapshots or deltas when Fossil is disabled.
- Offset continuity and replay/recovery semantics.
- Snapshot-to-stream synchronization and gap detection.
- Maximum subscriptions / practical channel fan-out.
- Measured message rate, latency distribution and long-duration stability.

Do not assume the WebSocket publication offset alone is a globally durable sequence number unless the protocol contract confirms it.

## 5. Rate limits and failure handling

Published examples:
- `/v3/orderbook/{symbol}`: 300/minute
- `/v2/depth/{symbol}`: 300/minute
- `/v2/trades/{symbol}`: 60/minute
- `/market/stats`: 20/minute

General official notes:
- Limits are endpoint-specific and usually based on caller IP; in some cases token.
- HTTP 429 / `TooManyRequests` may include `backOff` and `limit`.
- Repeatedly ignoring limits may block the user token for two minutes across APIs.
- Limits can be reduced during market congestion.
- Some business-level failures may return HTTP 200 with JSON `status: "failed"`; HTTP status alone is not enough.

LUNA requirements:
- Honor `backOff`; use bounded exponential backoff with jitter only after the required server backoff.
- Never retry in a tight loop.
- Maintain per-endpoint rate budgets and a global safety margin.
- Record HTTP status, API status, error code, backOff, request latency and retry count.
- Fail closed on repeated 429, malformed payloads, stale data or inconsistent market metadata.

## 6. Monetary and order constraints

Official spot order documentation states:
- Rial-market prices are in Rial, not Toman.
- USDT-market prices are in USDT.
- `amount` is in the source/base currency.
- Monetary values should be sent/read as strings where possible; binary float is discouraged for exact financial values.
- Excess decimal digits may be truncated for amount and banker's-rounded for price.
- Minimum order notional error `SmallOrder`: 3,000,000 Rial for Rial markets and 11 USDT for Tether markets, with `amount * price` required to exceed the minimum according to the error description.
- `BadPrice`, `InvalidMarketPair`, `MarketClosed`, `OverValueOrder`, `DuplicateOrder` and other error codes are documented for order submission.

These order-writing endpoints are documented for semantic understanding only. They are OUT OF SCOPE for the current LUNA release and must not be called:
- `POST /market/orders/add`
- `POST /market/orders/update-status`
- Any withdrawal or transfer endpoint.

## 7. Fees — unresolved configuration item

- Fee rates depend on the user's applicable fee tier and market type; do not hard-code a third-party quoted percentage.
- The official order/trade schemas expose accrued `fee` values for user orders/trades, but those are realized amounts, not necessarily a public account-specific rate quote.
- The public options schema reviewed here documents minimums and precision maps but does not establish a reliable current account-specific maker/taker rate.
- Before strategy readiness, obtain the current official fee schedule and the account's actual tier from an official source or written Nobitex support response.
- Record maker and taker separately, Rial and USDT markets separately, fee currency / received-asset behavior, effective date, tier basis, and any volume-window recalculation rule.
- If the account tier is unknown, profitability must be calculated across explicitly labelled fee scenarios or marked NOT READY; never silently select a favorable tier.

## 8. Required runtime capture package

Capture and retain, with UTC timestamp, response headers where available, HTTP status, request duration, raw body and SHA-256:
1. `GET /v2/options`
2. `GET /v3/orderbook/all`
3. `GET /v3/orderbook/BTCIRT`
4. `GET /v3/orderbook/BTCUSDT`
5. `GET /v2/depth/BTCIRT`
6. `GET /v2/trades/BTCIRT`
7. `GET /market/stats`
8. WebSocket connection and subscription logs for BTCIRT and BTCUSDT: handshake, subscribe acknowledgement, raw publications, disconnect/reconnect and timestamps.

Runtime capture is not performed by this research document. It must be run from the user's approved environment or a permitted network environment. Do not put API keys, tokens, cookies or account identifiers in repository artifacts.

## 9. Per-market canonical registry fields

For each market, store:
- exchange = NOBITEX
- market_symbol (exact exchange symbol)
- base_currency, quote_currency
- market_status / isClosed
- source_endpoint and source_schema_version
- amount_precision (raw)
- price_precision (raw)
- quantity_step (separate field; null until confirmed)
- price_tick (separate field; null until confirmed)
- min_notional and quote currency
- min_base_quantity (null until confirmed)
- maker_fee_rate, taker_fee_rate, fee_currency_rule (null until authoritative confirmation)
- fee_tier and effective timestamp
- order-book source, lastUpdate, local receive time, age and freshness status
- best bid/ask, spread, depth ladders and available executable quantity
- source freshness, clock offset, sequence/gap state, snapshot/resync state
- validation status, evidence reference and last_verified_at

## 10. LUNA-specific acceptance gates

A market must be excluded from cycle generation unless:
- It exists in the refreshed official market catalogue and is explicitly allowlisted.
- Base/quote mapping is unambiguous.
- Market is open.
- Tick, quantity step and minimum rules are confirmed or conservative validation can be demonstrated without guessing.
- Applicable fee assumptions are explicit.
- The book is fresh, synchronized and non-crossed.
- Required depth supports the candidate size after fee and rounding.
- All conversion arithmetic uses Decimal and rounds conservatively at each leg.
- Residual inventory, partial fill and failed-leg scenarios are represented in paper simulation.

A candidate cycle must be rejected if any leg relies on stale, skewed, incomplete, crossed or unverified market data.

## 11. Outstanding evidence / action register

| ID | Item | Current status | Required evidence |
|---|---|---|---|
| NBT-01 | Current live `/v2/options` response | NOT CAPTURED | Timestamped raw JSON + SHA-256 |
| NBT-02 | Complete active Spot market catalogue | DOCS DESCRIBE FIELDS; LIVE CAPTURE PENDING | Runtime options + market stats/orderbook cross-check |
| NBT-03 | BTCIRT tick size | UNKNOWN | Written support answer or verified order-form increment |
| NBT-04 | BTCIRT quantity step | UNKNOWN | Written support answer or verified order-form increment |
| NBT-05 | BTCUSDT tick size | UNKNOWN | Written support answer or verified order-form increment |
| NBT-06 | BTCUSDT quantity step | UNKNOWN | Written support answer or verified order-form increment |
| NBT-07 | Minimum base quantity per market | UNKNOWN | Official source / support confirmation |
| NBT-08 | Current min-notional runtime values | DOC EXAMPLES ONLY | Live options response and non-submitted order-form check |
| NBT-09 | Current maker/taker fee schedule | NOT VERIFIED | Official fee page or written support response |
| NBT-10 | Account-specific fee tier | UNKNOWN | Account owner-provided official account display/support confirmation |
| NBT-11 | Fee currency and per-leg treatment | PARTIALLY DOCUMENTED; NEEDS CURRENT CONFIRMATION | Official trade/order fee records or written confirmation |
| NBT-12 | WebSocket Fossil / non-Fossil payload contract | DOCS REVIEWED; RUNTIME TEST PENDING | Captured raw stream and decoder tests |
| NBT-13 | Snapshot-to-stream gap/recovery contract | UNKNOWN | Controlled reconnect and resync test |
| NBT-14 | Actual REST/WS latency and stale thresholds | NOT MEASURED | Reproducible benchmark/soak logs |
| NBT-15 | Rate-limit behavior under expected workload | DOC LIMITS REVIEWED; RUNTIME TEST PENDING | Conservative staged test; no deliberate limit abuse |

## 12. Official source links

- API documentation repository: https://github.com/nobitex/docs-api
- API docs site: https://apidocs.nobitex.ir/
- System options: https://github.com/nobitex/docs-api/blob/master/source/includes/_other.md
- Public market data: https://github.com/nobitex/docs-api/blob/master/source/includes/_market_data.md
- WebSocket: https://github.com/nobitex/docs-api/blob/master/source/includes/_websocket.md
- Spot order semantics and error codes: https://github.com/nobitex/docs-api/blob/master/source/includes/_market_trade.md
- General API notes and rate-limit behavior: https://github.com/nobitex/docs-api/blob/master/source/includes/_general_notes.md

## 13. Research conclusion

Official documentation provides a useful public-data surface for market catalogue/options, order books, depth, recent trades, market statistics and WebSocket publications. It also documents important rate limits, minimum notional examples, precision maps, monetary handling and failure semantics.

This is not yet a complete exchange-verified trading specification. Live response capture, exact tick/step/minimum base quantity, authoritative current fee schedule/account tier, WebSocket recovery behavior and measured latency remain open. Until those evidence items are closed, LUNA must remain research/paper-only and must not claim live readiness or profitability.


## Corrections from latest official Nobitex documentation review (2026-11-27)

The current official `_other.md` page explicitly states that `GET /v2/options` includes information such as active currencies, minimum order values, fee tiers, and other system parameters. The prior statement that options documentation did not expose fee-tier information was too broad. However, the exact field path/schema and the user's current tier must be inspected in a live response and documented before configuration. Do not infer an account-specific tier from a generic schedule.

The current official WebSocket page clarifies that:
- Public order-book channel: `public:orderbook-{SYMBOL}`.
- It publishes when the order book changes.
- It is recommended to fetch an initial snapshot from REST `/v3/orderbook/{SYMBOL}` before subscribing.
- Fossil delta compression is optional; without the Fossil flag, the example payload is a full book-shaped object. If Fossil is enabled, a non-official client must implement Fossil reconstruction.
- The outer publication envelope includes an `offset`, but the documentation excerpt does not establish that this offset is a durable per-market sequence with guaranteed gap-free replay. Treat it as a diagnostic cursor unless Nobitex confirms stronger semantics.

The official general notes explicitly warn that HTTP 200 can contain JSON `status: "failed"`; check both HTTP status and application-level status. For HTTP 429, honor the server-provided `backOff` in seconds and `limit`; repeated aggressive retries can cause a two-minute token block. Limits may be lowered during congestion.

Sources reviewed:
- https://github.com/nobitex/docs-api/blob/master/source/includes/_other.md
- https://github.com/nobitex/docs-api/blob/master/source/includes/_websocket.md
- https://github.com/nobitex/docs-api/blob/master/source/includes/_general_notes.md
