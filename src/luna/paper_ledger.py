"""Paper ledger (E2): simulated balances and realized PnL. Paper only; never calls an exchange.

A paper trade is a round trip in its origin asset: the origin balance changes by the net
profit (fees already included in the priced route). IRT is held in rial (Nobitex unit, D-12).
"""
from __future__ import annotations

import json
from decimal import Decimal
from pathlib import Path

from luna.discovery import PricedRoute
from luna.paper_config import PAPER_START_IRT_RIAL, PAPER_START_USDT

START = {"IRT": PAPER_START_IRT_RIAL, "USDT": PAPER_START_USDT}


class PaperLedger:
    def __init__(self, balances: dict[str, Decimal], realized: dict[str, Decimal], trades: list[dict]) -> None:
        self._balances = dict(balances)
        self._realized = dict(realized)
        self.trades = list(trades)

    @classmethod
    def fresh(cls) -> "PaperLedger":
        return cls(dict(START), {k: Decimal("0") for k in START}, [])

    def balance(self, asset: str) -> Decimal:
        return self._balances.get(asset, Decimal("0"))

    def realized(self, asset: str) -> Decimal:
        return self._realized.get(asset, Decimal("0"))

    def apply(self, route: PricedRoute, *, ts: int) -> None:
        """Record one paper round trip. Rejected if the origin balance cannot cover the amount."""
        if route.best_amount > self.balance(route.origin):
            raise ValueError(f"insufficient {route.origin} balance for {route.route_id}")
        self._balances[route.origin] = self.balance(route.origin) + route.net_profit
        self._realized[route.origin] = self.realized(route.origin) + route.net_profit
        self.trades.append({
            "ts": ts,
            "route_id": route.route_id,
            "origin": route.origin,
            "amount": str(route.best_amount),
            "net_profit": str(route.net_profit),
            "balance_after": str(self._balances[route.origin]),
        })

    def apply_plan(self, routes, *, ts: int) -> None:
        """Apply one hunter plan atomically: all routes or none.

        The total committed amount per origin must fit the balance before any route is applied.
        Routes in a plan are market-disjoint, so their order does not change the outcome.
        """
        committed: dict[str, Decimal] = {}
        for route in routes:
            committed[route.origin] = committed.get(route.origin, Decimal("0")) + route.best_amount
        for origin, total in sorted(committed.items()):
            if total > self.balance(origin):
                raise ValueError(f"plan commits {total} {origin}, balance is {self.balance(origin)}")
        for route in routes:
            self.apply(route, ts=ts)

    def save(self, path: str | Path) -> None:
        doc = {
            "paper_only": True,
            "balances": {k: str(v) for k, v in sorted(self._balances.items())},
            "realized": {k: str(v) for k, v in sorted(self._realized.items())},
            "trades": self.trades,
        }
        Path(path).write_text(json.dumps(doc, ensure_ascii=False, indent=2), encoding="utf-8")

    @classmethod
    def load(cls, path: str | Path) -> "PaperLedger":
        doc = json.loads(Path(path).read_text(encoding="utf-8"))
        return cls({k: Decimal(v) for k, v in doc["balances"].items()},
                   {k: Decimal(v) for k, v in doc["realized"].items()},
                   doc["trades"])
