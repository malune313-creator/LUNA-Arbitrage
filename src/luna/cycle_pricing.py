"""Deterministic, depth-aware pricing of a closed cycle in its start asset."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from enum import Enum
from typing import Mapping

from luna.conversion import buy_base_with_quote, sell_base_for_quote
from luna.cycles import ArbitrageCycle
from luna.orderbook import BookStatus, OrderBook


class FeeAsset(str, Enum):
    OUTPUT = "OUTPUT"


@dataclass(frozen=True, slots=True)
class MarketSpec:
    symbol: str
    base_asset: str
    quote_asset: str
    fee_rate: Decimal
    fee_asset: FeeAsset = FeeAsset.OUTPUT
    fee_source: str | None = None
    fee_observed_ms: int | None = None
    fee_profile_id: str | None = None

    def __post_init__(self) -> None:
        if not self.symbol or not self.base_asset or not self.quote_asset:
            raise ValueError("market symbol and asset identifiers are required")
        if self.base_asset == self.quote_asset:
            raise ValueError("base and quote assets must differ")
        if not self.fee_rate.is_finite() or not (Decimal("0") <= self.fee_rate < Decimal("1")):
            raise ValueError("fee_rate must be finite and in [0, 1)")
        if self.fee_asset is not FeeAsset.OUTPUT:
            raise ValueError("this pricing version supports output-asset fees only")
        if self.fee_observed_ms is not None and self.fee_observed_ms <= 0:
            raise ValueError("fee_observed_ms must be positive")


@dataclass(frozen=True, slots=True)
class LegQuote:
    market: str
    input_asset: str
    output_asset: str
    input_amount: Decimal
    gross_output: Decimal
    fee_amount: Decimal
    net_output: Decimal
    levels_consumed: int


@dataclass(frozen=True, slots=True)
class CycleQuote:
    route_id: str
    start_asset: str
    initial_amount: Decimal
    final_amount: Decimal
    net_profit: Decimal
    roi: Decimal
    legs: tuple[LegQuote, ...]


def price_cycle(
    cycle: ArbitrageCycle,
    initial_amount: Decimal,
    markets: Mapping[str, MarketSpec],
    books: Mapping[str, OrderBook],
    *,
    accounting_asset: str | None = None,
) -> CycleQuote:
    """Price every leg sequentially; reject unknown semantics or incomplete depth.

    This first pricing contract deliberately supports only proportional fees
    deducted from each leg's received output asset. Other exchange fee modes
    must be modeled explicitly before they can be enabled.
    """
    if not initial_amount.is_finite() or initial_amount <= 0:
        raise ValueError("initial_amount must be finite and positive")
    if accounting_asset is None:
        accounting_asset = cycle.origin
    if cycle.origin != accounting_asset:
        raise ValueError("cycle origin must equal the configured accounting asset")

    amount = initial_amount
    quotes: list[LegQuote] = []

    for edge in cycle.edges:
        try:
            market = markets[edge.market]
            book = books[edge.market]
        except KeyError as exc:
            raise ValueError(f"missing market metadata or order book: {edge.market}") from exc

        if book.status is not BookStatus.VALID:
            raise ValueError(f"order book is not valid: {edge.market}")
        if book.symbol != market.symbol:
            raise ValueError(f"order book symbol mismatch: {edge.market}")

        if edge.source_asset == market.quote_asset and edge.target_asset == market.base_asset:
            conversion = buy_base_with_quote(book, amount)
        elif edge.source_asset == market.base_asset and edge.target_asset == market.quote_asset:
            conversion = sell_base_for_quote(book, amount)
        else:
            raise ValueError(f"edge direction does not match market: {edge.market}")

        if not conversion.fully_executable:
            raise ValueError(f"insufficient order-book depth: {edge.market}")

        gross = conversion.gross_output
        fee = gross * market.fee_rate
        net = gross - fee
        if net <= 0:
            raise ValueError(f"non-positive output after fees: {edge.market}")

        quotes.append(
            LegQuote(
                market=edge.market,
                input_asset=edge.source_asset,
                output_asset=edge.target_asset,
                input_amount=amount,
                gross_output=gross,
                fee_amount=fee,
                net_output=net,
                levels_consumed=conversion.levels_consumed,
            )
        )
        amount = net

    profit = amount - initial_amount
    return CycleQuote(
        route_id=cycle.route_id,
        start_asset=accounting_asset,
        initial_amount=initial_amount,
        final_amount=amount,
        net_profit=profit,
        roi=profit / initial_amount,
        legs=tuple(quotes),
    )
