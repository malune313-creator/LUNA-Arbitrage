"""Strict market-constraint gate for a priced cycle."""
from __future__ import annotations
from decimal import Decimal
from typing import Mapping
from luna.cycle_admission import evaluate_cycle
from luna.cycle_pricing import CycleQuote, MarketSpec
from luna.cycles import ArbitrageCycle
from luna.liquidity import LiquidityPolicy
from luna.market_constraints import MarketConstraints
from luna.market_data_validation import BookFreshnessPolicy
from luna.orderbook import OrderBook

def evaluate_cycle_with_constraints(cycle: ArbitrageCycle, initial_amount: Decimal, markets: Mapping[str, MarketSpec], books: Mapping[str, OrderBook], constraints: Mapping[str, MarketConstraints], *, freshness_policy: BookFreshnessPolicy, liquidity_policy: LiquidityPolicy, now_ms: int, accounting_asset: str | None = None) -> CycleQuote:
    """Require explicit constraints for every market and validate actual leg size.

    This is a market-order feasibility gate: price_tick is intentionally not
    applied because executable book consumption is not a limit-order price.
    Limit-order tick rounding must use a separate side-aware policy.
    """
    required = {edge.market for edge in cycle.edges}
    missing = sorted(required - constraints.keys())
    if missing:
        raise ValueError("missing market constraints: " + ", ".join(missing))
    quote = evaluate_cycle(cycle, initial_amount, markets, books, freshness_policy=freshness_policy, liquidity_policy=liquidity_policy, now_ms=now_ms, accounting_asset=accounting_asset)
    for leg in quote.legs:
        market = markets[leg.market]
        rule = constraints[leg.market]
        buying_base = leg.input_asset == market.quote_asset and leg.output_asset == market.base_asset
        base_quantity = leg.gross_output if buying_base else leg.input_amount
        quote_notional = leg.input_amount if buying_base else leg.gross_output
        stepped_quantity = (base_quantity / rule.quantity_step).to_integral_value(rounding="ROUND_DOWN") * rule.quantity_step
        if stepped_quantity != base_quantity:
            raise ValueError(f"{leg.market}: base quantity violates quantity step")
        if base_quantity < rule.min_quantity:
            raise ValueError(f"{leg.market}: base quantity below market minimum")
        if quote_notional < rule.min_notional:
            raise ValueError(f"{leg.market}: quote notional below market minimum")
    return quote
