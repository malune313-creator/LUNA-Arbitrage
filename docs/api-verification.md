# API verification (public, read-only)

Source: `https://github.com/nobitex/docs-api` at commit `d5330f0`, accessed 2026-11-20.

| Endpoint | Method | Auth | Parameters | Documented limit | Source file |
|---|---|---|---|---|---|
| `https://apiv2.nobitex.ir/v3/orderbook/{SYMBOL}` | GET | none | SYMBOL (path) | 300/min | source/includes/_market_data.md |
| `https://apiv2.nobitex.ir/v3/orderbook/all` | GET | none | none | not stated in the section | source/includes/_market_data.md |
| `https://apiv2.nobitex.ir/v2/trades/{SYMBOL}` | GET | none | SYMBOL (path) | 60/min | source/includes/_market_data.md |
| `https://apiv2.nobitex.ir/v2/options` | GET | none | none | not stated in the section | source/includes/_other.md |
| `wss://ws.nobitex.ir/connection/websocket` (channel `public:orderbook-{SYMBOL}`) | WebSocket | none | channel name | 100 connections per IP; 450 subscriptions per connection | source/includes/_websocket.md |
| `public:trades-{SYMBOL}` | WebSocket | none | channel name | as above | source/includes/_websocket.md |

Response rules (from the terms, `source/terms/index.html.md`):
- Use only documented endpoints.
- Missing required fields are errors. Unknown extra fields are ignored.
- On `status: failed` with `code: TooManyRequests`, honour `backOff` seconds before any retry.

Not verified: trading-fee schedule, rial-to-toman ratio, limits for `/v2/options` and the `/v3/orderbook/all` endpoint.
