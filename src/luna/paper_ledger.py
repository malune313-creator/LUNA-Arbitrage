"""Paper ledger (E2): simulated balances and realized PnL. Paper only; never calls an exchange.

A paper trade is a round trip in its origin asset: the origin balance changes by the net
profit (fees already included in the priced route). IRT is held in rial (Nobitex unit, D-12).
"""
from __future__ import annotations

import json
import os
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

    def _validate(self, route: PricedRoute, already_committed: Decimal) -> None:
        """All checks for one round trip, without mutating state.

        Invariants (R-4): known origin; amount finite and positive; a loss cannot exceed the amount
        staked (a priced cycle's final amount is never negative), so net_profit >= -best_amount;
        the amount fits the origin balance after earlier routes of the same plan.
        """
        if route.origin not in START:
            raise ValueError(f"unknown origin {route.origin}")
        if not route.best_amount.is_finite() or route.best_amount <= 0:
            raise ValueError(f"amount must be finite and positive for {route.route_id}")
        if not route.net_profit.is_finite() or route.net_profit < -route.best_amount:
            raise ValueError(f"net profit below the stake for {route.route_id}")
        if already_committed + route.best_amount > self.balance(route.origin):
            raise ValueError(f"insufficient {route.origin} balance for {route.route_id}")

    def _commit(self, route: PricedRoute, *, ts: int) -> None:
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

    def apply(self, route: PricedRoute, *, ts: int) -> None:
        """Record one paper round trip. Rejected (no state change) if any check fails."""
        self._validate(route, Decimal("0"))
        self._commit(route, ts=ts)

    def apply_plan(self, routes, *, ts: int) -> None:
        """Apply one hunter plan atomically: every route is validated first, then all are committed.

        A failing route anywhere in the plan leaves balances, realized PnL and trades unchanged (R-4).
        Routes in a plan are market-disjoint, so their order does not change the outcome.
        """
        routes = list(routes)
        committed: dict[str, Decimal] = {}
        for route in routes:
            self._validate(route, committed.get(route.origin, Decimal("0")))
            committed[route.origin] = committed.get(route.origin, Decimal("0")) + route.best_amount
        for route in routes:
            self._commit(route, ts=ts)

    def save(self, path: str | Path, *, dedupe: dict | None = None) -> None:
        doc = {
            "paper_only": True,
            "balances": {k: str(v) for k, v in sorted(self._balances.items())},
            "realized": {k: str(v) for k, v in sorted(self._realized.items())},
            "trades": self.trades,
        }
        if dedupe is not None:
            doc["dedupe"] = dedupe
        # Atomic replace: a crash mid-write leaves the previous file intact (R-4).
        target = Path(path)
        tmp = target.with_name(target.name + ".tmp")
        with tmp.open("w", encoding="utf-8") as fh:
            fh.write(json.dumps(doc, ensure_ascii=False, indent=2))
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, target)

    @classmethod
    def load(cls, path: str | Path) -> "PaperLedger":
        """Load and validate: paper_only flag, known origins, finite non-negative balances."""
        return cls.from_document(json.loads(Path(path).read_text(encoding="utf-8")))

    @classmethod
    def from_document(cls, doc: dict) -> "PaperLedger":
        if not isinstance(doc, dict) or doc.get("paper_only") is not True:
            raise ValueError("ledger file is not marked paper_only")
        balances = {k: Decimal(v) for k, v in doc["balances"].items()}
        realized = {k: Decimal(v) for k, v in doc["realized"].items()}
        for asset, value in balances.items():
            if asset not in START:
                raise ValueError(f"unknown asset in ledger: {asset}")
            if not value.is_finite() or value < 0:
                raise ValueError(f"invalid balance for {asset}")
        for asset, value in realized.items():
            if asset not in START or not value.is_finite():
                raise ValueError(f"invalid realized PnL for {asset}")
        # Accounting identity: every balance is its start plus its realized PnL (apply adds net profit to both).
        for asset in START:
            if balances.get(asset, START[asset]) != START[asset] + realized.get(asset, Decimal("0")):
                raise ValueError(f"balance does not reconcile with realized PnL for {asset}")
        # Trades are the audit trail: their net profit per origin must add up to realized PnL.
        for asset in START:
            total = sum((Decimal(t["net_profit"]) for t in doc["trades"] if t["origin"] == asset), Decimal("0"))
            if total != realized.get(asset, Decimal("0")):
                raise ValueError(f"trades do not reconcile with realized PnL for {asset}")
        return cls(balances, realized, doc["trades"])
