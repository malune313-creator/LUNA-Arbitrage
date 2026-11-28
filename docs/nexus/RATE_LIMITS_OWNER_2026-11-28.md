# Nobitex request limits by endpoint (owner table, 2026-11-28)

Status: OWNER_PROVIDED. Consistent with the repo copy of the official docs for order book (300/min) and recent trades (60/min).
Not verified from this sandbox (no access to the official page).

| Service | Limit | Used by LUNA |
|---|---|---|
| Order book per market | 300 per minute | Yes (`/v3/orderbook/all` counts as one request per poll) |
| Depth | 300 per minute | No |
| Recent trades | 60 per minute | No |
| Market stats | 20 per minute | No |
| Spot order placement | 300 per 10 minutes | No (orders disabled) |
| Order status | 300 per minute | No |
| Candles | 500 per request | No |
| WebSocket connections | 100 per IP | Yes, one connection |

## Service policy (owner)
- All public REST requests together stay at or below 60 per minute. Stricter than every per-endpoint limit.
- Current use is about 12 per minute.

## Superseded (replaced by this table)
- Public market data 60/min, private queries 30/min: the table is more specific. Owner confirmation pending.
- Order placement 300 per 10 min: unchanged.

## Code
`src/luna/rate_policy.py` (values), `tests/test_rate_policy.py`. Order placement is not referenced by any module (test enforces).
