# Rate limits by endpoint class (owner, 2026-11-28, NEXUS G2)

Status: OWNER_PROVIDED. Not verified by this sandbox, which cannot reach the exchange. Record an official
source with its date when available.

| Class | Limit | Window | Use in LUNA | Code |
|---|---|---|---|---|
| Public market data | 60 | 1 minute | Yes: order book polling; service budget default 60 in total | `rate_policy.PUBLIC_MARKET_DATA`, `LUNA_REQUEST_BUDGET_PER_MINUTE` |
| Private query (orders and trades of the user) | 30 | 1 minute | No: no private integration exists | `rate_policy.PRIVATE_QUERY` |
| Spot order placement (shared with market orders) | 300 | 10 minutes (30/min average) | No: live orders are disabled by scope | `rate_policy.SPOT_ORDER_PLACEMENT` |

## Consequences
- The 60-per-minute service budget covers public data. Current use is about 12 per minute, so headroom remains.
- Sliding windows are used. A 300-per-10-minute rule is a 600-second window, not a per-minute rate.
- A test fails if the order class is referenced by any module before the owner enables live orders.
- The paper-only guard (`tests/test_paper_only_guard.py`) still forbids order paths and non-GET methods.

## Open
- Official source for each class (documentation page and date). Until then, the numbers stay OWNER_PROVIDED.
- The previous documented figure for the order book (300 per minute, from the docs repository) differs from
  the owner's public-data figure of 60. The service uses 60, which is the stricter value.
