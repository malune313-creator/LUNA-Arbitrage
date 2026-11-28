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
- Service ceiling: 300 per minute (order book maximum), set by the owner's request to use the maximum allowed.
- Poll interval 1 second, so use is about 60 per minute. The ceiling is not a target.
- Configurable with LUNA_REQUEST_BUDGET_PER_MINUTE (1 to 300) and LUNA_POLL_SECONDS (at least 1).

## Superseded (replaced by this table)
- Public market data 60/min, private queries 30/min: superseded by the owner table. Owner confirmation pending.
- Service total 60/min (2026-11-28, earlier): superseded by the ceiling request.
- Order placement 300 per 10 min: unchanged.

## Code
`src/luna/rate_policy.py` (values), `tests/test_rate_policy.py`. Order placement is not referenced by any module (test enforces).

## Owner statement (2026-11-28, label OWNER_STATEMENT)
- Reads: 300 requests in one minute (order book, depth, order status). Matches the table.
- Orders: at most 30 trades per minute on average.
  - The enforced limit is 300 placements per 10 minutes. 30 per minute is the average over that window.
  - Up to 300 placements can occur within one minute if the 10-minute window allows it. So 30 is not a one-minute maximum.
  - Order placement is shared with market orders.
- Current use: no orders (live orders disabled). Reads use about 60 per minute, under the 300 ceiling.
- Source status: OWNER_STATEMENT, not verified from this sandbox.

## Order guard (prepared, not wired)
- `OrderPlacementGuard` in `src/luna/rate_policy.py` enforces both caps atomically: 30 per 60 s and 300 per 600 s.
- Finding: the 30-per-60-s sliding cap already implies the 300-per-600-s cap (ten disjoint minutes, each at most 30). The ten-minute cap never binds first. It is kept as an explicit second check.
- Tests: `tests/test_order_guard.py` (4 tests, including the proof above). No module calls the guard.
