# Nobitex Public REST Adapter

The initial adapter is read-only and uses the documented public `GET /v3/orderbook/{SYMBOL}` endpoint on `https://apiv2.nobitex.ir`. It sends no API key, token, private request, or order mutation.

The transport is injectable for deterministic tests. The local receive timestamp is injected through clock_ms; exchange timestamp and decimal string levels are parsed by the existing order-book parser. HTTP, transport, JSON and schema failures are converted to sanitized adapter errors.

This adapter has not been tested against the live exchange from the deployment network. It intentionally does not implement retries, rate limiting, WebSocket streaming, market metadata, fees or authenticated operations. Callers must apply freshness and cycle admission gates. Configure a conservative request budget below the documented exchange limit before polling.
