# Nobitex Public Market Data — Research Record

- Research date: 2026-11-17
- Repository branch: `test/nobitex-live-connectivity`
- Active scope: Nobitex public REST + public WebSocket market data only.
- Source hierarchy: current official Nobitex API documentation; official Centrifuge Python SDK documentation; Centrifugo protocol documentation for generic offset/recovery semantics.
- No private endpoints, credentials, trading operations or exchange write actions are in scope.

## 1. Official Nobitex REST contract

Source: https://github.com/nobitex/docs-api/blob/master/source/includes/_market_data.md

Verified in official docs:
- Method/path: `GET /v3/orderbook/SYMBOL`.
- Example base URL: `https://apiv2.nobitex.ir`.
- Public endpoint; no token required.
- Documented rate limit: 300 requests per minute.
- Response fields include `status`, `lastUpdate`, `lastTradePrice`, `asks`, and `bids`.
- Price and quantity levels are represented as string pairs.
- `lastUpdate` is documented as a Unix timestamp in milliseconds.
- The API supports `/v3/orderbook/all`, but the current one-symbol work package should continue to use the explicit symbol endpoint.

Engineering implications:
- Keep exact price/quantity strings at the transport boundary and validate with Decimal.
- Treat `lastUpdate` as exchange order-book update time, not a transport heartbeat or local receive timestamp.
- Respect rate limits with margin; no tight REST polling loop.
- REST is the baseline/snapshot source, not proof that the WebSocket transport is alive.

## 2. Official Nobitex WebSocket contract

Source: https://github.com/nobitex/docs-api/blob/master/source/includes/_websocket.md

Verified in official docs:
- WebSocket URL: `wss://ws.nobitex.ir/connection/websocket`.
- The public channel pattern is `public:orderbook-SYMBOL`, with uppercase market symbol.
- Public channels do not require a token.
- Public order-book publications contain full `asks` and `bids` arrays, `lastTradePrice`, and `lastUpdate`.
- The outer Centrifugo publication envelope can contain `pub.offset`.
- The order-book channel publishes only when the order book changes. Low-activity markets may therefore have long gaps between publications.
- Nobitex explicitly recommends obtaining an initial REST v3 order-book snapshot before subscribing to the WebSocket channel.
- Fossil delta mode is optional. It must not be enabled unless the selected SDK's decoding behavior is verified; current adapter leaves it disabled.
- The docs state a maximum of 100 simultaneous WebSocket connections per IP and up to 450 channel subscriptions per connection.
- The server sends periodic ping messages. Official Centrifugo SDKs automatically answer pong; without pong within 25 seconds, the server disconnects the client.

Engineering implications:
- Retain one WebSocket connection and the explicit public channel for the current single-symbol scope.
- Keep Fossil/delta disabled.
- Use the official Centrifuge Python SDK's connection/subscription lifecycle and heartbeat handling.
- A lack of order-book publications is **not** proof of a dead connection. Transport liveness must be determined from connection state/heartbeat, separately from market update activity.
- The Centrifugo `offset` must remain transport metadata unless Nobitex documents and the implementation verifies its epoch, history, continuity and recovery contract. It is not an exchange order-book sequence.

## 3. Official Centrifuge Python SDK facts

Source: https://github.com/centrifugal/centrifuge-python

The latest successful live-probe workflow log shows that the unpinned install resolved to `centrifuge-python 0.7.0` (with `websockets 17.4` and `protobuf 7.36.2`). This is the observed test environment, not a repository lock: workflow files still install the latest compatible package and can drift over time.

Verified in SDK README:
- The SDK is an asyncio-based Centrifugo WebSocket client and is the Python SDK linked from Nobitex's official WebSocket documentation.
- The SDK decodes JSON payloads to Python objects when JSON protocol is used.
- Proxy configuration can be provided explicitly or through environment variables such as `WSS_PROXY`; TLS remains end-to-end through an HTTPS CONNECT proxy.
- SDK event callbacks are awaited by the WebSocket read loop and should not block.
- Exceptions raised from callbacks can cause protocol disconnect behavior; callbacks should catch and surface errors deliberately.

Engineering implications:
- Keep callback work bounded and non-blocking; publication parsing/queueing must not perform disk I/O.
- Do not duplicate SDK ping/pong behavior.
- Proxy selection must be explicit and deterministic for deployment; do not rotate proxy routes randomly.
- Pin and lock a tested SDK version in the eventual reproducible package.

## 4. Centrifugo offset and recovery semantics

Generic source: https://centrifugal.dev/docs/server/history_and_recovery

The generic Centrifugo documentation explains that an offset is a position in a channel history stream when history is enabled, and that reliable recovery uses both stream epoch and offset plus a server-reported `recovered` result. History is off by default and is a bounded cache, not a durable event log.

Engineering implications:
- The presence of an `offset` in a publication does not prove that Nobitex has history enabled, that missed messages can be recovered, or that offsets are contiguous across reconnects.
- Do not use `stream_offset` as canonical `OrderBook.sequence`.
- Before relying on SDK recovery, Nobitex-specific server history configuration and subscription recovery metadata must be observed/documented. Until then, force fresh snapshot reconciliation after every transport discontinuity.

## 5. Critical mismatch discovered in current runtime

Current source:
- `tools/nobitex_feed_runtime.py` waits for a WebSocket publication using `publication_timeout_seconds` (default 30 seconds) during bootstrap and between later updates.
- `core_market_data/integrity.py` compares `received_timestamp_ms - exchange_timestamp_ms` to `max_age_ms` (default 5000 ms).

Conflict with official contract:
- Nobitex explicitly says order-book publications occur only when the book changes and can be separated by long periods on low-activity markets.
- The SDK handles periodic transport ping/pong independently of order-book publications.

Therefore the current publication timeout can misclassify a healthy but quiet market as a failed connection and trigger unnecessary reconnects. The current age calculation can also misclassify a valid unchanged book as stale because `lastUpdate` is the last book-change time, not a heartbeat. It may also accept future-dated events when the local clock is behind because negative age is not rejected.

**Research conclusion:** transport health, market-update activity, and state freshness are three distinct signals and must not share one timeout. A design change is required before this runtime is accepted for low-activity symbols.

## 6. Required research follow-ups

1. Inspect the pinned Centrifuge Python SDK version used in the successful live probes and verify exact callback/heartbeat/disconnect semantics.
2. Capture real subscription acknowledgement and publication behavior on a low-activity symbol without relying on a publication arriving within 30 seconds.
3. Determine whether a post-subscription REST snapshot or a pre-subscription snapshot plus a second reconciliation snapshot is needed to close the snapshot/subscribe race while preserving Nobitex's documented recommendation.
4. Verify the meaning and monotonicity scope of `lastUpdate` using official documentation and repeated observations; do not assume it is a per-publication sequence.
5. Determine whether Nobitex enables Centrifugo history/recovery and whether the SDK exposes a trustworthy `recovered` result for this endpoint. Until proven, recovery remains fresh REST snapshot + new subscription.
6. Define separate metrics: transport connected/heartbeat age, last publication receive time, exchange book timestamp, last successful snapshot time, and trusted-state age.
7. Establish a safe clock-skew policy using UTC wall clock plus monotonic elapsed time; future exchange timestamps must be detected, not treated as fresh by default.

## 7. Research exit assessment

The authoritative contract is established for the current public order-book feed: endpoint and payload shape, lastUpdate units, change-triggered publication behavior, heartbeat handling, Fossil option, rate/connection limits and the official Python SDK role. The SDK feature documentation confirms heartbeat ping/pong, automatic reconnect/resubscribe and subscription state callbacks. The current successful probe installed SDK 0.7.0, although the repository does not yet pin it.

Nobitex-specific server history/recovery configuration is not documented in the reviewed contract. This capability is therefore explicitly **not relied upon**; every transport discontinuity continues to require a fresh REST baseline and reconciliation. The remaining uncertainty is an implementation/design question, not a reason to assume recovery support.

**Research status: COMPLETE for the approved public BTCIRT/order-book connectivity contract, with Centrifugo history recovery marked unsupported/unverified.**

**Next active work package:** Exploration — compare safe bootstrap and liveness designs that satisfy the official contract without treating a quiet market as a disconnected transport.
