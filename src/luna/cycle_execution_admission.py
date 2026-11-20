"""Constraint- and slippage-aware cycle admission."""
from __future__ import annotations
from decimal import Decimal
from typing import Mapping
from luna.constrained_admission import evaluate_cycle_with_constraints
from luna.cycle_pricing import CycleQuote, MarketSpec
from luna.cycles import ArbitrageCycle
from luna.liquidity import LiquidityPolicy
from luna.market_constraints import MarketConstraints
from luna.market_data_validation import BookFreshnessPolicy
from luna.orderbook import OrderBook
from luna.slippage import ExecutionSide, SlippagePolicy, estimate_slippage, validate_slippage

def evaluate_cycle_for_paper_execution(cycle: ArbitrageCycle, initial_amount: Decimal, markets: Mapping[str, MarketSpec], books: Mapping[str, OrderBook], constraints: Mapping[str, MarketConstraints], *, freshness_policy: BookFreshnessPolicy, liquidity_policy: LiquidityPolicy, slippage_policy: SlippagePolicy, now_ms: int, accounting_asset: str | None = None) -> CycleQuote:
    """Apply data, liquidity, order constraints and visible-book impact gates."""
    quote = evaluate_cycle_with_constraints(cycle, initial_amount, markets, books, constraints, freshness_policy=freshness_policy, liquidity_policy=liquidity_policy, now_ms=now_ms, accounting_asset=accounting_asset)
    for leg in quote.legs:
        market = markets[leg.market]
        buying_base = leg.input_asset == market.quote_asset and leg.output_asset == market.base_asset
        side = ExecutionSide.BUY_BASE if buying_base else ExecutionSide.SELL_BASE
        quantity = leg.gross_output if buying_base else leg.input_amount
        estimate = estimate_slippage(books[leg.market], side, quantity)
        try:
            validate_slippage(estimate, slippage_policy)
        except ValueError as exc:
            raise ValueError(f"{leg.market}: {exc}") from exc
    return quote
