"""Break-even fee for a priced cycle, by bisection on the real pricing model.

Answers: at what uniform fee rate (applied to each leg's output, as the pricing
model does) does the cycle's net profit reach zero? Uses the same depth-aware,
step-aligned pricing as the paper path, so rounding is included.

Deterministic: fixed bisection count, Decimal arithmetic, no randomness.
Paper analysis only. The real exchange fee is UNVERIFIED (D3); this module
does not establish it.
"""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import replace
from decimal import Decimal

from luna.cycle_pricing import MarketSpec
from luna.cycles import ArbitrageCycle
from luna.market_constraints import MarketConstraints
from luna.orderbook import OrderBook
from luna.stepped_pricing import price_cycle_stepped

ZERO = Decimal("0")
ONE = Decimal("1")


def net_profit_at_fee(
    cycle: ArbitrageCycle,
    amount: Decimal,
    markets: Mapping[str, MarketSpec],
    books: Mapping[str, OrderBook],
    constraints: Mapping[str, MarketConstraints],
    fee_rate: Decimal,
) -> Decimal:
    """Net profit of the cycle when every market in it uses `fee_rate`."""
    if not (ZERO <= fee_rate < ONE):
        raise ValueError("fee_rate must be in [0, 1)")
    priced_markets = {
        e.market: replace(markets[e.market], fee_rate=fee_rate) for e in cycle.edges
    }
    quote = price_cycle_stepped(cycle, amount, priced_markets, books, constraints, accounting_asset=cycle.origin)
    return quote.quote.net_profit


def break_even_fee(
    cycle: ArbitrageCycle,
    amount: Decimal,
    markets: Mapping[str, MarketSpec],
    books: Mapping[str, OrderBook],
    constraints: Mapping[str, MarketConstraints],
    *,
    upper: Decimal = Decimal("0.5"),
    iterations: int = 60,
) -> Decimal:
    """Largest uniform fee rate at which net profit is still >= 0, within [0, upper].

    Returns ZERO if the cycle is unprofitable even with zero fee, and `upper` if it
    stays profitable up to the cap. Net profit is monotone non-increasing in the fee.
    """
    if not (ZERO < upper < ONE):
        raise ValueError("upper must be in (0, 1)")
    if iterations < 1:
        raise ValueError("iterations must be positive")

    def profit(f: Decimal) -> Decimal:
        return net_profit_at_fee(cycle, amount, markets, books, constraints, f)

    if profit(ZERO) < ZERO:
        return ZERO
    if profit(upper) >= ZERO:
        return upper
    lo, hi = ZERO, upper
    for _ in range(iterations):
        mid = (lo + hi) / 2
        if profit(mid) >= ZERO:
            lo = mid
        else:
            hi = mid
    return lo
