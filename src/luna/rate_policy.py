"""Per-endpoint request limits for Nobitex, as provided by the owner on 2026-11-28 (table of service limits).

Source status: OWNER_PROVIDED. The table is consistent with the repository copy of the official docs
(`docs/research/NOBITEX_PROTOCOL.md`): order book 300/min and recent trades 60/min. This sandbox cannot reach
the official page, so the table is not independently verified here.

Earlier owner figures (public data 60/min, private queries 30/min) are superseded by this table, which is more
specific. Owner confirmation of that replacement is pending.

Service policy: all public REST requests together stay within PUBLIC_TOTAL_PER_MINUTE (60), which is stricter than
the per-endpoint limits. Nothing in this module sends a request.
"""
from __future__ import annotations

from dataclasses import dataclass

from luna.request_budget import RequestBudgetPolicy


@dataclass(frozen=True, slots=True)
class EndpointLimit:
    name: str
    max_requests: int
    window_seconds: float
    used_by_luna: bool
    status: str = "OWNER_PROVIDED"

    def policy(self) -> RequestBudgetPolicy:
        return RequestBudgetPolicy(self.max_requests, self.window_seconds)


ORDER_BOOK = EndpointLimit("ORDER_BOOK", 300, 60.0, used_by_luna=True)
DEPTH = EndpointLimit("DEPTH", 300, 60.0, used_by_luna=False)
RECENT_TRADES = EndpointLimit("RECENT_TRADES", 60, 60.0, used_by_luna=False)
MARKET_STATS = EndpointLimit("MARKET_STATS", 20, 60.0, used_by_luna=False)
# Owner statement 2026-11-28: "300 requests and at most 30 trades in one minute". Table: 300 per 10 minutes.
# 30 per minute is the average over the window. A 10-minute window allows up to 300 in a single minute,
# so 30 is not a one-minute maximum. Both are recorded; the 10-minute window is the enforced limit.
SPOT_ORDER_PLACEMENT = EndpointLimit("SPOT_ORDER_PLACEMENT", 300, 600.0, used_by_luna=False)
SPOT_ORDER_PER_MINUTE_AVERAGE = 30
ORDER_STATUS = EndpointLimit("ORDER_STATUS", 300, 60.0, used_by_luna=False)

CANDLES_MAX_PER_REQUEST = 500
WS_MAX_CONNECTIONS_PER_IP = 100
PUBLIC_TOTAL_PER_MINUTE = 60  # service policy (owner, 2026-11-28)

LIMITS = {e.name: e for e in (ORDER_BOOK, DEPTH, RECENT_TRADES, MARKET_STATS, SPOT_ORDER_PLACEMENT, ORDER_STATUS)}
