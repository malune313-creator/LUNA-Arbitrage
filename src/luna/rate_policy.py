"""Per-endpoint-class request budgets, as supplied by the owner on 2026-11-28.

Source status: OWNER_PROVIDED. The numbers were given by the owner from the exchange documentation. They
could not be re-checked from this sandbox, which cannot reach the exchange. Treat them as the working policy
until an official source is recorded.

Classes:
* PUBLIC_MARKET_DATA: 60 requests per minute. Used by the paper feed; the service budget defaults to 60 in total.
* PRIVATE_QUERY: 30 requests per minute. Read-only account queries. Not used: no private integration exists.
* SPOT_ORDER_PLACEMENT: 300 requests per 10 minutes (30 per minute on average), shared with market orders.
  Not used: live order submission is disabled by project scope and the paper-only guard.

Nothing in this module sends a request. It only describes budgets for future callers.
"""
from __future__ import annotations

from dataclasses import dataclass

from luna.request_budget import RequestBudgetPolicy


@dataclass(frozen=True, slots=True)
class EndpointClass:
    name: str
    max_requests: int
    window_seconds: float
    source: str
    status: str = "OWNER_PROVIDED"

    def policy(self) -> RequestBudgetPolicy:
        return RequestBudgetPolicy(self.max_requests, self.window_seconds)


PUBLIC_MARKET_DATA = EndpointClass("PUBLIC_MARKET_DATA", 60, 60.0, "owner 2026-11-28: public market data 60/min")
PRIVATE_QUERY = EndpointClass("PRIVATE_QUERY", 30, 60.0, "owner 2026-11-28: private order/trade queries 30/min")
SPOT_ORDER_PLACEMENT = EndpointClass("SPOT_ORDER_PLACEMENT", 300, 600.0,
                                     "owner 2026-11-28: spot order placement 300 per 10 min, shared with market orders")

CLASSES = {c.name: c for c in (PUBLIC_MARKET_DATA, PRIVATE_QUERY, SPOT_ORDER_PLACEMENT)}
