"""Strict market-constraint gate for a priced cycle."""
from __future__ import annotations
from decimal import Decimal
from typing import Mapping
from luna.cycle_pricing import CycleQuote, MarketSpec
from luna.cycles import ArbitrageCycle
from luna.liquidity import LiquidityPolicy
from luna.market_constraints import MarketConstraints
from luna.market_data_validation import BookFreshnessPolicy
from luna.orderbook import OrderBook
from luna.liquidity import validate_liquidity
from luna.market_data_validation import validate_book_freshness
from luna.stepped_pricing import price_cycle_stepped

def evaluate_cycle_with_constraints(cycle: ArbitrageCycle, initial_amount: Decimal, markets: Mapping[str, MarketSpec], books: Mapping[str, OrderBook], constraints: Mapping[str, MarketConstraints], *, freshness_policy: BookFreshnessPolicy, liquidity_policy: LiquidityPolicy, now_ms: int, accounting_asset: str | None = None) -> CycleQuote:
    """Admit fresh, liquid books, then price each leg on its quantity step (D5).

    Legs are floored DOWN to the market's quantity step inside the depth-aware
    pricer (value that cannot be executed on a step is a residual, never profit).
    Minimum quantity and minimum notional are still hard rejections.
    price_tick is intentionally not applied: market-order consumption is not a
    limit-order price (limit-order tick rounding needs a separate side-aware policy).
    """
    required = {edge.market for edge in cycle.edges}
    missing = sorted(required - constraints.keys())
    if missing:
        raise ValueError("missing market constraints: " + ", ".join(missing))
    missing_books = sorted(required - books.keys())
    if missing_books:
        raise ValueError("missing cycle order books: " + ", ".join(missing_books))
    cycle_books = {market: books[market] for market in sorted(required)}
    freshness = validate_book_freshness(cycle_books, freshness_policy, now_ms=now_ms)
    if not freshness.accepted:
        raise ValueError("freshness gate rejected cycle: " + ", ".join(freshness.reasons))
    liquidity = validate_liquidity(cycle_books, liquidity_policy)
    if not liquidity.accepted:
        raise ValueError("liquidity gate rejected cycle: " + ", ".join(liquidity.reasons))
    stepped = price_cycle_stepped(cycle, initial_amount, markets, cycle_books, constraints, accounting_asset=accounting_asset)
    for leg in stepped.quote.legs:
        rule = constraints[leg.market]
        market = markets[leg.market]
        buying_base = leg.input_asset == market.quote_asset and leg.output_asset == market.base_asset
        base_quantity = leg.gross_output if buying_base else leg.input_amount
        if (base_quantity / rule.quantity_step).to_integral_value(rounding="ROUND_DOWN") * rule.quantity_step != base_quantity:
            raise ValueError(f"{leg.market}: base quantity not aligned to quantity step after pricing")
    return stepped.quote
