# LUNA — Nobitex Public Market Data Capture Runbook (Read-Only)

Status: implementation-ready procedure; not an executed live capture.  
Owner environment: user-controlled machine/network.  
Mode: unauthenticated public market data only. No private keys, account endpoints, order writes or withdrawals.

## Objective

Capture one coherent, auditable baseline of Nobitex public market metadata and market data, then repeat streaming capture to build a real archive for Increment 1.8/2.1. This runbook does not claim any live endpoint was called by the author.

## A. Preconditions

- Run only from a network/environment where Nobitex public endpoints are lawfully and normally accessible.
- Do not use proxies or routing to evade geo-restrictions, bans, sanctions, authentication or rate limits.
- Use a single collector process and a single shared order-book source.
- Synchronize host clock (NTP); record UTC wall-clock and monotonic timestamps.
- Set explicit connect/read timeouts and a bounded retry policy.
- Never include credentials, cookies, tokens, account IDs or personal data.
- Respect official endpoint rate limits and server-provided backOff values.

## B. One-time baseline capture

Capture raw responses, without editing, for:
1. `GET https://apiv2.nobitex.ir/v2/options`
2. `GET https://apiv2.nobitex.ir/v3/orderbook/all`
3. `GET https://apiv2.nobitex.ir/market/stats`
4. `GET https://apiv2.nobitex.ir/v3/orderbook/BTCIRT`
5. `GET https://apiv2.nobitex.ir/v3/orderbook/BTCUSDT`
6. `GET https://apiv2.nobitex.ir/v2/trades/BTCIRT`
7. `GET https://apiv2.nobitex.ir/v2/trades/BTCUSDT`

For each request, write:
- request URL and method (no auth headers)
- request_started_at_utc, response_received_at_utc
- monotonic_duration_ms
- HTTP status, response content type and selected non-sensitive headers
- API `status` and error payload if any
- exact raw response body
- SHA-256 of raw response body
- collector version and host clock offset estimate

Do not overwrite earlier captures. Use date/time-stamped folders and immutable JSON/JSONL records.

## C. Market catalogue construction

From `/v2/options`, preserve:
- full `nobitex` object
- `coins[]` metadata
- minOrders, amountPrecisions and pricePrecisions exactly as returned

Cross-check market symbols and status against `/market/stats` and `/v3/orderbook/all`. Do not assume a currency being active implies every pair is tradable. A market is eligible only when the symbol is explicitly present in current official market data and the book/stat state is valid.

Canonical market record:
```json
{
  "exchange": "NOBITEX",
  "symbol": "BTCIRT",
  "base": "BTC",
  "quote": "IRT",
  "market_status": "UNKNOWN_UNTIL_CAPTURED",
  "amount_precision_raw": null,
  "price_precision_raw": null,
  "quantity_step": null,
  "price_tick": null,
  "min_base_quantity": null,
  "min_notional": null,
  "min_notional_quote": null,
  "maker_fee_rate": null,
  "taker_fee_rate": null,
  "fee_currency_rule": null,
  "source_evidence": [],
  "validation_status": "BLOCKED_PENDING_EVIDENCE"
}
```

The null fields are intentional. Never populate tick/step/min-base from decimal precision unless Nobitex confirms the semantics.

## D. Repeated REST sampling

- Do not poll individual order books faster than the documented cache-safe interval. The official documentation says requests under one second may return cached data and recommends 1–10 seconds between requests when REST polling is used.
- For broad market coverage, prefer `/v3/orderbook/all` over many concurrent per-symbol requests, then benchmark response size, latency and freshness.
- Treat REST as a baseline/recovery/snapshot source, not a high-frequency stream.
- Never exceed endpoint limits; maintain conservative internal budgets below published maxima.

## E. WebSocket capture

Endpoint: `wss://ws.nobitex.ir/connection/websocket`

Capture raw frames and connection lifecycle for:
- `public:orderbook-BTCIRT`
- `public:orderbook-BTCUSDT`
- `public:trades-BTCIRT`
- `public:trades-BTCUSDT`
- `public:market-stats-all`

Record connection ID, subscribe request/ack, frame receive UTC, monotonic receive time, raw frame, parser status, reconnect cause, retry delay, and close code.

Do not request Fossil-compressed deltas unless the Fossil decoder is implemented and validated against official fixtures. If non-Fossil frames do not provide a provable full snapshot/update contract, do not construct an executable book from them. Confirm snapshot/delta semantics and recovery procedure against the actual protocol before relying on the stream.

## F. Data-quality validation

For each REST snapshot / reconstructed book:
- API status is successful.
- Symbol identity is exact and maps to one base/quote pair.
- Prices and quantities parse from strings into Decimal.
- All prices and quantities are positive.
- Asks are ascending; bids are descending.
- Duplicate price levels are deterministically consolidated only if exchange semantics support it.
- Best bid is strictly below best ask; otherwise mark crossed/invalid.
- lastUpdate is parsed with documented unit and compared with local receive time.
- Staleness threshold is configured per feed and justified by measured distribution, not guessed.
- Snapshot and stream state are synchronized; any unknown gap invalidates the book until a verified resync.
- No float arithmetic is used for price, quantity, fees or notional.

## G. Capture duration and acceptance

Initial smoke capture:
- REST baseline: one complete pass.
- WebSocket: 15 minutes minimum for protocol smoke test.
- Stability capture: at least 24 hours before making any long-duration reliability claim.
- Larger historical archive: choose duration based on cycle frequency and market regime coverage; do not infer profitability from a short or synthetic sample.

Acceptance evidence:
- 100% raw-frame preservation for captured session or explicit loss counters.
- No silent parse failures.
- Every book carries source timestamp, receive timestamp, freshness and synchronization state.
- Reconnect test demonstrates a safe invalidation/resnapshot path.
- Hash manifest validates every raw capture.
- Any missing/ambiguous tick, step, minimum or fee field remains blocked.

## H. Deliverables to return to the project

Provide the capture folder or sanitized ZIP containing:
- raw REST responses
- raw WebSocket frames / JSONL
- capture manifest with hashes
- environment summary (OS, Python version, collector commit, NTP/clock offset)
- test report with request counts, latency percentiles, freshness, reconnects, gaps and parser failures

Before sharing, inspect files for secrets and personal information. Public data captures should not contain API tokens.

## I. Official references

- Options: https://github.com/nobitex/docs-api/blob/master/source/includes/_other.md
- Market data: https://github.com/nobitex/docs-api/blob/master/source/includes/_market_data.md
- WebSocket: https://github.com/nobitex/docs-api/blob/master/source/includes/_websocket.md
- General notes / rate limits: https://github.com/nobitex/docs-api/blob/master/source/includes/_general_notes.md

## Stop conditions

Stop and mark the feed unhealthy on:
- HTTP 429 / server backOff not yet elapsed
- unexpected response schema or API failure
- stale or regressing timestamps
- invalid/crossed book
- stream parser failure or unprovable sequence continuity
- clock offset outside configured tolerance
- repeated disconnects without successful resynchronization

No candidate opportunity may pass to paper execution while any required feed is unhealthy.
