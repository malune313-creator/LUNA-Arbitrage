# LUNA V2 — Nobitex Research Register
**Document ID:** LUNA-RS-001  
**Version:** 0.1.0  
**Status:** PRELIMINARY — OFFICIAL DOCUMENTATION REVIEW  
**Research date:** 2026-11-08  
**Target branch:** rebuild-v2

## 1. Research objective
Establish evidence-backed constraints for the read-only Nobitex Spot market-data adapter. This is a documentation review, not a live connectivity test. No endpoint has been called from this research task.

## 2. Sources reviewed
1. Official Nobitex API documentation repository: https://github.com/nobitex/docs-api
2. Official market-data documentation source: https://github.com/nobitex/docs-api/blob/master/source/includes/_market_data.md
3. Official WebSocket documentation source: https://github.com/nobitex/docs-api/blob/master/source/includes/_websocket.md
4. Built documentation portal referenced by the official repository: https://apidocs.nobitex.ir/

## 3. Confirmed documentation findings

### 3.1 REST order book
- Public endpoint documented: GET https://apiv2.nobitex.ir/v3/orderbook/{SYMBOL}
- Public all-market endpoint documented: GET https://apiv2.nobitex.ir/v3/orderbook/all
- Documentation states that the endpoint does not require a token.
- Documented rate limit: 300 requests per minute.
- Response contains status, lastUpdate, asks, bids, and lastTradePrice in the documented example.
- Price and quantity levels are represented as string pairs.
- bids represent buy orders; asks represent sell orders.
- lastTradePrice is informational and must not be used as an executable conversion price.
- The all-market endpoint may be useful for bootstrap, but response size, freshness, completeness and operational suitability must be measured before adoption.

### 3.2 WebSocket public order books
- Documented WebSocket URL: wss://ws.nobitex.ir/connection/websocket
- Public order-book channel pattern: public:orderbook-{MARKET_SYMBOL}; examples include BTCIRT and ETHUSDT.
- Public channels do not require user authentication according to the documentation.
- The documentation describes a Centrifugo protocol and a subscription request for clients that do not use an official SDK.
- Documented limits: up to 450 channel subscriptions per connection and up to 100 simultaneous connections per IP.
- Server heartbeat behavior: the server sends an empty JSON ping; the client is expected to respond with an empty JSON pong within 25 seconds, or the server may disconnect it.
- Order-book publications occur when the book changes. Quiet markets may have long gaps.
- The documentation recommends obtaining an initial REST v3 order-book snapshot before subscribing to the WebSocket channel.
- The optional fossil delta mode compresses updates. The documentation warns that a client not using a compatible official SDK must implement fossil decoding or avoid this mode.

### 3.3 Documented order-book payload
The documented order-book data includes:
- asks: array of [price, quantity] pairs.
- bids: array of [price, quantity] pairs.
- lastTradePrice: string.
- lastUpdate: Unix timestamp in milliseconds.

## 4. Engineering implications
1. Use REST snapshot bootstrap before consuming stream updates.
2. Keep fossil/delta mode disabled in the first adapter implementation until a compatible decoder and recovery tests exist.
3. Treat WebSocket quietness as absence of a publication, not proof of a fresh book. Freshness must be measured against lastUpdate and local receive time.
4. On disconnect, parser error, update inconsistency, or uncertain stream continuity, invalidate the affected book and obtain a fresh REST snapshot before returning it to VALID state.
5. Use a single WebSocket connection with multiplexed subscriptions where practical; enforce the documented per-connection subscription ceiling with operational headroom.
6. Implement a request budget below the documented REST ceiling and centralized rate limiting; never design a polling loop that approaches the limit by default.
7. Parse monetary strings directly into Decimal; do not pass through binary float.
8. Verify actual symbol set, response size, rate-limit headers, server behavior, timestamp semantics and update protocol in isolated read-only contract tests before relying on them.

## 5. Not yet established — do not assume
- Exact current fee rates, maker/taker differences, fee currency, fee tiers, discounts or account-specific fee behavior.
- A complete authoritative public market metadata endpoint and its exact schema.
- Per-market quantity precision, price precision, minimum quantity and minimum notional semantics.
- Whether all-market order-book response is atomic or synchronized across symbols.
- Guaranteed ordering/sequence semantics for public order-book WebSocket updates and how to detect every possible gap.
- Whether REST lastUpdate is exchange-generated, cache-generated or otherwise delayed.
- Live availability, latency, rate-limit enforcement details, and long-duration WebSocket stability from the target deployment network.
- Whether any test environment is available and suitable.
- Whether fees and constraints can be safely refreshed automatically without authentication.

Unknown values must remain unknown. They must not be replaced with guessed defaults in an opportunity acceptance path.

## 6. Preliminary adapter policy
- Public-data-only adapter.
- REST v3 snapshot first; WebSocket subscription second.
- No fossil delta in initial implementation.
- Explicit connection, subscription, heartbeat, parser, timeout and reconnect states.
- A reconnect always triggers book invalidation and REST resynchronization.
- Per-market freshness and synchronization state are mandatory.
- Fee/precision/minimum metadata is not inferred from order-book data.
- No authenticated endpoints, private channels or exchange write methods in the initial release.

## 7. Research tasks still open
| ID | Task | Evidence required | Blocks |
|---|---|---|---|
| R-01 | Verify market list and metadata schema | Official docs + captured sanitized response | Market registry |
| R-02 | Verify fees and fee currency | Official current fee source, effective date, examples | Net profitability |
| R-03 | Verify precision and minimum rules | Official schema/docs and per-market samples | Executable sizing |
| R-04 | Verify WebSocket wire protocol and update continuity | Protocol docs, captured frames, reconnect/resync tests | Trusted live book state |
| R-05 | Verify timestamps and cross-market skew | Captured REST/WS samples over time | Multi-leg synchronization |
| R-06 | Verify REST rate-limit behavior and all-book suitability | Controlled read-only contract test | Collector scheduling |
| R-07 | Verify deployment-network reachability | Read-only connectivity test with no credentials | Runtime deployment |

## 8. Stage 2 status
**IMPLEMENTED BUT NOT VALIDATED.** Official documentation has been reviewed and preliminary constraints recorded. No live API contract test, fee verification, or production-network stability test has been performed.

Stage 2 cannot be marked COMPLETE AND TESTED until open research items that affect correctness are resolved or explicitly bounded by fail-closed requirements.


## 5. External engineering research
A separate source-level evaluation of relevant open-source projects is recorded in [EXTERNAL_PROJECT_RESEARCH.md](EXTERNAL_PROJECT_RESEARCH.md).

Repositories reviewed:
- Hrachia-B/triangular-arbitrage-research-system — Decimal depth simulation, book synchronization, conservative research gates and paper-only safety boundary.
- Pann13223029/crypto-triangular-arbitrage — modular decomposition, affected-cycle scanning, virtual exchange, risk controls and state/ledger concepts; reviewed financial code uses float and must not be copied into LUNA.
- timothim/arbitrage-engine — event-driven orchestration, telemetry and simulation boundaries; reviewed financial code uses float and includes live recovery behavior that is out of scope.
- hummingbot/hummingbot — connector architecture reference; not selected as a wholesale dependency.
- ccxt/ccxt — possible adapter reference only; Nobitex support and required method semantics remain to be verified.

The external review is source inspection only. Third-party projects were not executed or independently benchmarked in this review. No third-party source code was copied into LUNA.
