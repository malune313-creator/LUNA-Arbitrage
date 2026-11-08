# LUNA Connectivity — Public Data Capability Matrix

Review date: 2026-11-08. Status is based on inspected public documentation/SDK source, not a live availability claim.

Legend: OFFICIAL = documented public no-auth market endpoint/channel found; SDK = official SDK source/spec exposes it; COMMUNITY = community implementation only; UNKNOWN = no sufficiently verified public contract yet. Every enabled adapter still requires fixture tests and a controlled read-only smoke test.

| Data capability | Nobitex | Wallex | Bitpin | Tabdeal Spot | Ramzinex |
|---|---|---|---|---|---|
| Market/pair metadata | OFFICIAL docs | UNKNOWN/current contract pending | SDK: public markets/currencies | SDK: exchangeInfo | COMMUNITY: pairs/currencies |
| Ticker / market stats | OFFICIAL market/stats | UNKNOWN/current contract pending | SDK: public tickers; WS market channel | SDK source requires further method-level audit | COMMUNITY: prices feed |
| Order-book snapshot | OFFICIAL GET v3/orderbook/{symbol} | OFFICIAL GET /v1/depth?symbol= | SDK: public GET mth/orderbook | SDK: public Spot GET depth | COMMUNITY: combined buys_sells |
| Order-book stream | OFFICIAL public:orderbook-{symbol} | OFFICIAL Socket.IO Broadcaster depth channels | SDK: Centrifugo orderbook:{symbol} | SDK: Spot stream {symbol}@depth@2000ms | UNKNOWN |
| Recent public trades | OFFICIAL GET /v2/trades/{symbol} | UNKNOWN/current contract pending | SDK: public matches endpoint | SDK: public Spot GET trades | UNKNOWN |
| OHLCV / candles | OFFICIAL GET /market/udf/history | UNKNOWN/current contract pending | SDK: public candles endpoint | SDK: Spot kline method needs exact path/schema audit | UNKNOWN |
| Market statistics | OFFICIAL GET /market/stats | UNKNOWN/current contract pending | Ticker endpoints provide documented public market statistics | SDK: ticker/24h endpoint audit pending | COMMUNITY prices feed only; semantics need validation |
| Server time / health | OFFICIAL docs need endpoint extraction | UNKNOWN | SDK: ws-info is credentials-auth flow; public ping/time needs further audit | SDK: public ping/time | UNKNOWN |

## Source-specific evidence and constraints

### Nobitex
- Official public order book: GET /v3/orderbook/{symbol}; documentation states 300 requests/minute, no token. The documentation advises waiting 1–10 seconds between depth polling requests because sub-second requests may return cached data.
- Official public recent trades: GET /v2/trades/{symbol}; 60 requests/minute, no token.
- Official market stats: GET /market/stats; 20 requests/minute.
- Official OHLC: GET /market/udf/history; includes timestamp and OHLCV arrays, with a documented maximum of 500 candles per request and pagination.
- Official WS order-book channel: public:orderbook-{symbol}. Stream resynchronization and offset/delta rules must be fixture-tested.

### Wallex
- Official API reference search result documents REST order book GET /v1/depth?symbol=... and bulk GET /v2/depth/all.
- The same reference documents Socket.IO subscription and Broadcaster events for depth channels. The exact buy/sell channel pair and payload version must be verified against current docs before implementation.
- Do not infer trade, ticker or candle routes from third-party SDKs until first-party public contracts are located.

### Bitpin
- Official bitpin-dev SDK spec documents public endpoints for markets, currencies, tickers, candles, order book and matches.
- It documents Centrifugo channels market:{symbol}, orderbook:{symbol}, and matches:{symbol}.
- The spec declares rate buckets: public market 200/min, tickers 300/min, candles 300/min, orderbook 60/min and matches 60/min. Confirm server-side current limits before production config.
- The spec states that three REST/WS domain pairs serve the same API and must be switched together. They are alternate hostnames, not proof of independent backends.

### Tabdeal Spot
- Official Tabdeal Python SDK source exposes public Spot REST methods for depth, trades and exchangeInfo; its client builds a read-only base under /r/api/v1/.
- Official SDK WebSocket source exposes a Spot depth subscription using {symbol}@depth@2000ms and base wss://api1.tabdeal.org/stream/.
- Ticker and kline methods, exact Spot endpoint paths, response schemas, sequence semantics and current support need source-level audit and fixtures before enabling.
- Do not confuse Futures SDK endpoints with Spot contracts.

### Ramzinex
- Current evidence is the explicitly unofficial dwin-gharibi/ramzinex-mcp connector. It lists public unauthenticated pairs, pair detail, combined order books, separate buy/sell order-book sides, all-orderbooks and prices.
- No official public WebSocket, trades or candle contract has been verified in this research pass.
- Community evidence is not sufficient to enable a production route. Verify the same paths with first-party documentation/Postman or a controlled authorized public response.

## Source register

- Nobitex official market data: https://github.com/nobitex/docs-api/blob/master/source/includes/_market_data.md
- Nobitex official WebSocket: https://github.com/nobitex/docs-api/blob/master/source/includes/_websocket.md
- Wallex API reference: https://api-docs.wallex.ir/
- Bitpin official SDK spec: https://github.com/bitpin-dev/bitpin-sdk/blob/main/spec/bitpin.yaml
- Tabdeal official SDK: https://github.com/Tabdeal-Exchange/tabdeal-python (spot.py and websocket_client.py)
- Ramzinex community connector: https://github.com/dwin-gharibi/ramzinex-mcp (unofficial)
