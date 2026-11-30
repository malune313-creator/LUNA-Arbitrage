"""Quantity-step-aligned, depth-aware cycle pricing with explicit residuals.

Each leg's executable base quantity is rounded DOWN to the market's
quantity_step. Value that cannot be executed on a step boundary is recorded
as residual inventory per asset. Residuals are never counted as profit.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal, ROUND_DOWN
from typing import Callable, Mapping

from luna.conversion import buy_base_with_quote, sell_base_for_quote
from luna.cycle_pricing import CycleQuote, LegQuote, MarketSpec
from luna.cycles import ArbitrageCycle
from luna.market_constraints import MarketConstraints
from luna.orderbook import BookStatus, OrderBook


@dataclass(frozen=True, slots=True)
class SteppedQuote:
    quote: CycleQuote
    residuals: Mapping[str, Decimal] = field(default_factory=dict)


def _floor_step(value: Decimal, step: Decimal) -> Decimal:
    return (value / step).to_integral_value(rounding=ROUND_DOWN) * step


def _cost_for_base(book: OrderBook, base_quantity: Decimal) -> Decimal:
    """Quote cost of buying exactly base_quantity by consuming asks best-first."""
    remaining = base_quantity
    cost = Decimal("0")
    for level in book.asks:
        if remaining <= 0:
            break
        take = min(level.quantity, remaining)
        cost += take * level.price
        remaining -= take
    if remaining > 0:
        raise ValueError(f"insufficient ask depth for {book.symbol}")
    return cost


def price_cycle_stepped(
    cycle: ArbitrageCycle,
    initial_amount: Decimal,
    markets: Mapping[str, MarketSpec],
    books: Mapping[str, OrderBook],
    constraints: Mapping[str, MarketConstraints],
    *,
    accounting_asset: str | None = None,
    book_for_leg: Callable[[int, str], OrderBook] | None = None,
) -> SteppedQuote:
    """Price a cycle leg by leg.

    book_for_leg(leg_index, market) optionally supplies the book seen when a
    leg is sent (used by execution evaluation). When omitted, `books` is used.
    """
    if not initial_amount.is_finite() or initial_amount <= 0:
        raise ValueError("initial_amount must be finite and positive")
    if accounting_asset is None:
        accounting_asset = cycle.origin
    if cycle.origin != accounting_asset:
        raise ValueError("cycle origin must equal the configured accounting asset")

    amount = initial_amount
    residuals: dict[str, Decimal] = {}
    legs: list[LegQuote] = []

    for leg_index, edge in enumerate(cycle.edges):
        try:
            market = markets[edge.market]
            book = book_for_leg(leg_index, edge.market) if book_for_leg is not None else books[edge.market]
            rule = constraints[edge.market]
        except KeyError as exc:
            raise ValueError(f"missing market metadata, book or constraints: {edge.market}") from exc
        if book.status is not BookStatus.VALID:
            raise ValueError(f"order book is not valid: {edge.market}")
        if book.symbol != market.symbol:
            raise ValueError(f"order book symbol mismatch: {edge.market}")

        if edge.source_asset == market.quote_asset and edge.target_asset == market.base_asset:
            conv = buy_base_with_quote(book, amount)
            if not conv.fully_executable:
                raise ValueError(f"insufficient order-book depth: {edge.market}")
            base = _floor_step(conv.gross_output, rule.quantity_step)
            if base < rule.min_quantity or base <= 0:
                raise ValueError(f"{edge.market}: base quantity below market minimum")
            cost = _cost_for_base(book, base)
            if cost < rule.min_notional:
                raise ValueError(f"{edge.market}: quote notional below market minimum")
            unspent_quote = amount - cost
            if unspent_quote > 0:
                residuals[market.quote_asset] = residuals.get(market.quote_asset, Decimal("0")) + unspent_quote
            gross = base
            fee = gross * market.fee_rate
            net = gross - fee
            legs.append(LegQuote(edge.market, edge.source_asset, edge.target_asset,
                                 amount, gross, fee, net, conv.levels_consumed))
        elif edge.source_asset == market.base_asset and edge.target_asset == market.quote_asset:
            sold = _floor_step(amount, rule.quantity_step)
            dust = amount - sold
            if dust > 0:
                residuals[market.base_asset] = residuals.get(market.base_asset, Decimal("0")) + dust
            if sold < rule.min_quantity or sold <= 0:
                raise ValueError(f"{edge.market}: base quantity below market minimum")
            conv = sell_base_for_quote(book, sold)
            if not conv.fully_executable:
                raise ValueError(f"insufficient order-book depth: {edge.market}")
            if conv.gross_output < rule.min_notional:
                raise ValueError(f"{edge.market}: quote notional below market minimum")
            gross = conv.gross_output
            fee = gross * market.fee_rate
            net = gross - fee
            legs.append(LegQuote(edge.market, edge.source_asset, edge.target_asset,
                                 sold, gross, fee, net, conv.levels_consumed))
        else:
            raise ValueError(f"edge direction does not match market: {edge.market}")

        if net <= 0:
            raise ValueError(f"non-positive output after fees: {edge.market}")
        amount = net

    profit = amount - initial_amount
    quote = CycleQuote(
        route_id=cycle.route_id,
        start_asset=accounting_asset,
        initial_amount=initial_amount,
        final_amount=amount,
        net_profit=profit,
        roi=profit / initial_amount,
        legs=tuple(legs),
    )
    return SteppedQuote(quote=quote, residuals=dict(sorted(residuals.items())))
