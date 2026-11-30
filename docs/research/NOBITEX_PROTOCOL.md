# Nobitex Public Protocol — Verified Facts (Stage 2: Research)

Date: 2026-11-20
Primary source: official repository `https://github.com/nobitex/docs-api`, commit `d5330f0` (read anonymously and cloned for review). Files cited below are paths inside that repository.
Status: research record. Facts marked VERIFIED come from the official docs text. Anything not listed is NOT verified.

## 1. Public REST order book (VERIFIED)
- Endpoint: `GET https://apiv2.nobitex.ir/v3/orderbook/{SYMBOL}`; no token; GET only.
- Documented limit: 300 requests per minute (`source/includes/_market_data.md`).
- Response fields: `status`, `lastUpdate` (ms), `lastTradePrice` (string), `asks` and `bids` as `[price, quantity]` string pairs. Example asks ascend and bids descend.
- Symbol list is dynamic and includes both IRT and USDT quotes (for example `BTCIRT`, `BTCUSDT`, `USDTIRT`). Source: `source/includes/_symbols.md`.
- Market-wide endpoint `/v3/orderbook/all` exists.

## 2. Public WebSocket (VERIFIED)
- URL: `wss://ws.nobitex.ir/connection/websocket` (Centrifugo protocol). Limit: 100 concurrent connections per IP.
- Public channel: `public:orderbook-{SYMBOL}`. Channels push only on change, so the docs advise one REST snapshot before subscribing.
- Limit: up to 450 channel subscriptions per connection.
- Keepalive: server sends `ping`; the client must answer `pong` within 25 seconds, or the server disconnects. Official SDKs do this automatically.
- Delta mode `fossil` is used in documented examples. Our code keeps it disabled until tested.
- Source: `source/includes/_websocket.md`.

## 3. System options (VERIFIED)
- `GET https://apiv2.nobitex.ir/v2/options`, no token.
- Provides `minOrders` (keys include `rls` and `usdt`), `amountPrecisions` and `pricePrecisions` per market, `activeCurrencies`, `topCurrencies`.
- Does NOT provide a trading-fee schedule. The text mentions fee ladders but the documented fields do not include them. Source: `source/includes/_other.md`.

## 4. Trading fees (NOT VERIFIED — blocking)
- No public trading-fee table or maker/taker schedule was found in the official docs (search of all `source/` markdown for fee, maker, taker, درصد).
- Trade records contain a per-trade `fee` amount (for example `source/includes/_market_trade.md`), which is an output, not a schedule.
- Consequence: D3 stays open. MVP fee must remain an explicit operator assumption labelled UNVERIFIED. Do not infer a tier.

## 5. Rate limiting and errors (VERIFIED)
- Rate-limit response body: `{"status":"failed","code":"TooManyRequests","message":...,"backOff":12,"limit":60}`. The `backOff` value is in seconds. Source: `source/includes/_general_notes.md`.
- Ignoring limits can block a user token for 2 minutes.
- Our REST adapter currently treats any non-200 or unexpected JSON as an error. It must parse `TooManyRequests` and honour `backOff` before retrying.

## 6. Terms of API use (VERIFIED, source `source/terms/index.html.md`)
- Only endpoints documented in the official docs are public API. Undocumented endpoints or fields may change without notice. Our code must use only documented endpoints.
- No SLA is provided. Users must handle outages themselves.
- Users must respond to 429 and similar errors and must not repeat requests at high frequency. Abuse can lead to temporary or permanent IP blocking.
- Use of the API for intrusion, DDoS or other malicious activity is prohibited.
- Traffic goes through Cloudflare, which may reject suspicious traffic. Fair-use rules apply.
- There is no restriction on access from non-Iranian IP addresses.
- No explicit prohibition on automated read-only research use was found in the terms. This is an interpretation, not legal advice.

## 7. Naming mismatch (VERIFIED, design impact)
- Market symbols use `IRT` (toman). Options use `rls` (rial) for `minOrders`. Our code uses `IRR`.
- 1 toman = 10 rial is the usual convention, but the ratio must be confirmed from docs before use.
- [OPERATOR-CONFIRMED 2026-11-21] 1000 IRT = 10000 IRR (1 toman = 10 rial). Accepted by the operator as the working ratio; not yet confirmed from an official Nobitex source.
- Current use: none in decisions. Rial-denominated `minOrders` are parsed by `nobitex_options.py` but no paper-path code consumes them. The code performs no IRT/IRR conversion.
- If a rial minimum is ever used, add conversion with this explicit ratio, a test, and a source note at that time. Until confirmed, use `IRT` as the market symbol and never convert between IRT and IRR.

## 8. What this changes in the project
- D3 (fee): still open. The public docs cannot close it. Requires account-level confirmation from the exchange or accepted UNVERIFIED assumption.
- I6 (new): currency naming IRT vs IRR must be unified in config and accounting.
- I8 (confirmed unit, decision open): live public `GET /v3/orderbook/BTCIRT` (operator, 2026-11-21) gives best bid 161,910,001,200 and best ask 162,500,000,000. Mid 162,205,000,600 is 9.999 times the toman price shown on nobitex.ir. So API prices for IRT markets are RIAL. The symbol name IRT does not describe the price unit. Absolute IRT thresholds must be defined in rial, or converted explicitly at ingestion. Decision: option 1 (2026-11-21) — keep API units, no conversion, absolute IRT thresholds in rial.
- I7 (new): REST adapter must handle `TooManyRequests` and `backOff`.
- I3 (WS): protocol details are now verified (limits, keepalive). Port can proceed when reviewed.
- Q1 (docs and ToS): READ. Remaining question is the trading fee schedule only.
