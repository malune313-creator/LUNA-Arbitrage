"""Depth-aware Spot conversion primitives. Fees and market rounding are layered later."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from enum import Enum

from luna.orderbook import OrderBook


class Side(str, Enum):
    BUY_BASE = "BUY_BASE"
    SELL_BASE = "SELL_BASE"


@dataclass(frozen=True, slots=True)
class ConversionResult:
    side: Side
    input_amount: Decimal
    gross_output: Decimal
    consumed_input: Decimal
    unspent_input: Decimal
    fully_executable: bool
    levels_consumed: int


def buy_base_with_quote(book: OrderBook, quote_amount: Decimal) -> ConversionResult:
    """Spend quote against asks and return acquired base, consuming best asks first."""
    if not quote_amount.is_finite() or quote_amount <= 0:
        raise ValueError("quote_amount must be finite and positive")
    remaining = quote_amount
    base_out = Decimal("0")
    quote_spent = Decimal("0")
    used = 0
    for level in book.asks:
        if remaining <= 0:
            break
        affordable = remaining / level.price
        if affordable <= 0:
            continue
        if affordable <= level.quantity:
            # The rest of the amount is spent on this level: take it exactly, so that no
            # Decimal rounding residue is left behind (a -1E-22 residue is not "executable").
            base_out += affordable
            quote_spent += remaining
            remaining = Decimal("0")
            used += 1
            break
        base_out += level.quantity
        cost = level.quantity * level.price
        quote_spent += cost
        remaining -= cost
        used += 1
    return ConversionResult(
        side=Side.BUY_BASE,
        input_amount=quote_amount,
        gross_output=base_out,
        consumed_input=quote_spent,
        unspent_input=remaining,
        fully_executable=(remaining == 0),
        levels_consumed=used,
    )


def sell_base_for_quote(book: OrderBook, base_amount: Decimal) -> ConversionResult:
    """Sell base against bids and return quote, consuming best bids first."""
    if not base_amount.is_finite() or base_amount <= 0:
        raise ValueError("base_amount must be finite and positive")
    remaining = base_amount
    quote_out = Decimal("0")
    base_sold = Decimal("0")
    used = 0
    for level in book.bids:
        if remaining <= 0:
            break
        sold = min(level.quantity, remaining)
        if sold <= 0:
            continue
        quote_out += sold * level.price
        base_sold += sold
        remaining -= sold
        used += 1
    return ConversionResult(
        side=Side.SELL_BASE,
        input_amount=base_amount,
        gross_output=quote_out,
        consumed_input=base_sold,
        unspent_input=remaining,
        fully_executable=(remaining == 0),
        levels_consumed=used,
    )
