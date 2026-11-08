# LUNA — Preliminary Exchange Path Discovery (Evidence Register)

Research snapshot: 2026-11-08. This is a preliminary evidence register, not a live connectivity certification. Only public market-data surfaces are in scope.

## Status legend
- VERIFIED-DOC: supported by an official exchange/API source inspected in this research.
- COMMUNITY-LEAD: found in a community implementation; must be verified against official documentation and permitted use.
- UNVERIFIED: no sufficient evidence yet.
- NOT-INDEPENDENT: endpoint/protocol alternatives are known, but independent infrastructure/failure domains are not established.

## Exchange findings

### 1. Nobitex
- Official REST documentation repository: https://github.com/nobitex/docs-api
- Official WebSocket documentation inspected: https://github.com/nobitex/docs-api/blob/master/source/includes/_websocket.md
- Documented WebSocket host: `wss://ws.nobitex.ir/connection/websocket`.
- Public order-book channel pattern: `public:orderbook-{marketSymbol}`; public trade channel: `public:trades-{marketSymbol}`.
- WebSocket docs specify Centrifugo ping/pong handling and a 25-second pong timeout; order-book publications can include offsets and fossil delta compression. Client implementations must implement documented heartbeat and delta decoding, or avoid the delta mode.
- Preliminary candidate chain by capability:
  - P1: official public WebSocket for continuous book/trade stream.
  - P2: official REST market/order-book snapshot for snapshot recovery or degraded polling.
  - P3: UNVERIFIED. No third independent official public market-data origin/path is certified by this evidence.
- Infrastructure independence between WS and REST is NOT-INDEPENDENT / unknown pending DNS/CDN/upstream analysis.
- Evidence: https://github.com/nobitex/docs-api and https://github.com/nobitex/docs-api/blob/master/source/includes/_websocket.md

### 2. Wallex
- Official API reference inspected: https://api-docs.wallex.ir/
- The reference states documented endpoints are available through `https://api.wallex.ir`.
- Documented REST public market data includes `GET /v1/markets`, `GET /v1/depth?symbol=...`, and public trades/candles.
- Documented Socket.IO/WebSocket examples connect to `https://api.wallex.ir` and subscribe to channels such as `SYMBOL@buyDepth`, `SYMBOL@sellDepth`, and `SYMBOL@trade`.
- Preliminary candidate chain by capability:
  - P1: official Socket.IO/WebSocket stream for live market updates.
  - P2: official REST depth/markets/trades for snapshot or polling.
  - P3: UNVERIFIED. No separately documented third official public API host was found in this research.
- REST and Socket.IO share the same documented host, so protocol diversity does not prove network-origin independence.
- Evidence: https://api-docs.wallex.ir/

### 3. Bitpin
- Official SDK repository: https://github.com/bitpin-dev/bitpin-sdk
- Official API specification inspected: https://github.com/bitpin-dev/bitpin-sdk/blob/main/spec/bitpin.yaml
- The spec documents WebSocket `wss://centrifugo.bitpin.org/connection/websocket` and REST `https://api.bitpin.org`.
- The spec also lists `api.bitpin.ir` / `centrifugo.bitpin.ir` and `api.bitpin.market` / `centrifugo.bitpin.market` as alternate domains and explicitly says REST and WebSocket switch together.
- Public data endpoints include markets, tickers, candles, order book and matches. Published rate-limit buckets include public market, tickers, candles, orderbook and matches.
- Preliminary candidate chain by capability:
  - P1: official WebSocket market/order-book stream where supported.
  - P2: official REST snapshot endpoints.
  - P3: alternate documented domain pair (org/ir/market), subject to official terms and empirical verification.
- The three domains are documented as alternate domains for the same API. Their independent CDN/origin/upstream status is NOT-INDEPENDENT / unknown; do not claim three independent infrastructures without DNS/TLS and failure-domain evidence.
- Evidence: https://github.com/bitpin-dev/bitpin-sdk/blob/main/spec/bitpin.yaml and https://github.com/bitpin-dev/bitpin-sdk

### 4. Tabdeal
- Official Python SDK repository: https://github.com/Tabdeal-Exchange/tabdeal-python
- Official docs linked by the repository: https://docs.tabdeal.org
- SDK code search results show a configurable base URL defaulting to `https://api1.tabdeal.org`, a read base path under `/r/api/v1/`, and public methods such as `exchange_info` and `depth`. The SDK also contains WebSocket helper code; inspect Spot-vs-Futures stream coverage before using it for this project's spot data.
- Community read-only implementation reports additional web-facing data endpoints, but these are COMMUNITY-LEAD only and must not be adopted until officially documented or explicitly authorized.
- Preliminary candidate chain:
  - P1: UNVERIFIED for spot stream until official SDK/docs are checked for exact spot market-data channels.
  - P2: official public REST depth/market metadata, subject to current docs confirmation.
  - P3: UNVERIFIED. No third independent official public market-data path certified.
- Evidence: https://github.com/Tabdeal-Exchange/tabdeal-python and https://docs.tabdeal.org

### 5. Ramzinex
- Community repository lead: https://github.com/dwin-gharibi/ramzinex-mcp
- Official/community SDK lead: https://github.com/ramzinex/php-sdk
- Community read-only implementations report public API base `https://publicapi.ramzinex.com`, including pairs and order-book routes such as `/exchange/api/v1.0/exchange/pairs` and `/exchange/api/v1.0/exchange/orderbooks/{pair_id}/buys_sells`.
- A community adapter also reports `api.ramzinex.ir` and `publicapi.ramzinex.ir`; these are COMMUNITY-LEAD only. Confirm exact hostnames and endpoint support with Ramzinex's official documentation/Postman collection before use.
- Separate buy and sell order-book endpoints on the same host are data decomposition, not independent network paths.
- Preliminary candidate chain:
  - P1: public order-book REST route (pending official-source confirmation).
  - P2: separate buy/sell public endpoints (same host; capability fallback only, not independent network failure domain).
  - P3: UNVERIFIED. A second official public host/protocol is not yet certified.
- Evidence: https://github.com/dwin-gharibi/ramzinex-mcp and https://github.com/ramzinex/php-sdk

## Cross-cutting findings
- A GitHub community project, iran-crypto-mcp, provides read-only adapters for the five target exchanges and more: https://github.com/sepehr071/iran-crypto-mcp. Its exchange adapters are useful as endpoint-discovery leads, not as proof of official support or path independence.
- Its inspected HTTP transport includes retry/backoff, concurrency limiting, response caps, test transport injection, and a configurable proxy list that rotates after some connection/403 events. LUNA may study the generic resilience/testing patterns but MUST NOT copy proxy rotation, browser fingerprint impersonation, or any behavior intended to evade a 403, geo restriction, rate limit, or access control.
- CCXT is a useful unified-interface reference, but its published supported-exchange list inspected in this research does not establish support for these five Iranian exchanges. Do not assume a native CCXT adapter exists; verify the exact current exchange list and code before adopting.
- The 90% P1 goal must be measured empirically. It is not a guaranteed availability figure.

## Immediate research gaps
1. Obtain/inspect current official docs and changelogs for Wallex, Bitpin, Tabdeal and Ramzinex, including explicit permission for public data endpoints.
2. Inspect exact Bitpin and Tabdeal SDK source, test fixtures and release history; inspect Ramzinex official Postman/API materials.
3. Resolve exact per-data-type capabilities: ticker, full order-book snapshot, incremental book stream, trades and candles.
4. Run DNS/TLS/host dependency analysis from the intended deployment location(s). Do not infer independent infrastructure from different hostnames.
5. Measure permitted live read-only connectivity, latency, data freshness, rate limits and failure behavior. No stress testing.
6. Only after these gates, finalize P1/P2/P3 for each exchange and data type.

## Research references
- Nobitex official docs repo: https://github.com/nobitex/docs-api
- Nobitex WebSocket docs: https://github.com/nobitex/docs-api/blob/master/source/includes/_websocket.md
- Wallex API reference: https://api-docs.wallex.ir/
- Bitpin official SDK: https://github.com/bitpin-dev/bitpin-sdk
- Bitpin official API spec: https://github.com/bitpin-dev/bitpin-sdk/blob/main/spec/bitpin.yaml
- Tabdeal official SDK: https://github.com/Tabdeal-Exchange/tabdeal-python
- Tabdeal docs: https://docs.tabdeal.org
- Ramzinex community MCP lead: https://github.com/dwin-gharibi/ramzinex-mcp
- Ramzinex PHP SDK lead: https://github.com/ramzinex/php-sdk
- Five-exchange read-only community adapter: https://github.com/sepehr071/iran-crypto-mcp
- CCXT reference: https://github.com/ccxt/ccxt
- Circuit breaker reference: https://github.com/arlyon/aiobreaker
