"""Strict normalized Spot market registry.

Accepts normalized metadata only; never guesses exchange precision or fees.
"""
from __future__ import annotations
from dataclasses import dataclass
from decimal import Decimal
from typing import Iterable
from luna.cycle_pricing import FeeAsset, MarketSpec
from luna.market_constraints import MarketConstraints

@dataclass(frozen=True, slots=True)
class MarketMetadata:
    symbol: str
    base_asset: str
    quote_asset: str
    is_spot: bool
    is_active: bool
    fee_rate: Decimal | None
    price_tick: Decimal | None
    quantity_step: Decimal | None
    min_quantity: Decimal | None
    min_notional: Decimal | None
    source: str
    # Decimal places published by the exchange. These are NOT tick or step sizes.
    price_precision: Decimal | None = None
    amount_precision: Decimal | None = None
    exchange: str = "nobitex"
    fee_asset: str | None = None
    fee_source: str | None = None
    fee_observed_ms: int | None = None
    fee_profile_id: str | None = None
    quote_unit: str | None = None

    def __post_init__(self) -> None:
        if not self.symbol or not self.base_asset or not self.quote_asset:
            raise ValueError("symbol, base_asset and quote_asset are required")
        if self.base_asset == self.quote_asset:
            raise ValueError("base and quote assets must differ")
        if not self.source.strip():
            raise ValueError("metadata source must be recorded")
        if not self.exchange.strip():
            raise ValueError("exchange is required")
        if self.fee_observed_ms is not None and self.fee_observed_ms <= 0:
            raise ValueError("fee_observed_ms must be positive")
        if self.fee_rate is not None and (
            not self.fee_rate.is_finite()
            or not Decimal("0") <= self.fee_rate < Decimal("1")
        ):
            raise ValueError("fee_rate must be finite and in [0, 1)")

    @property
    def missing_fields(self) -> tuple[str, ...]:
        names = ("fee_rate", "fee_asset", "fee_source", "fee_observed_ms", "price_tick", "quantity_step", "min_quantity", "min_notional")
        return tuple(name for name in names if getattr(self, name) is None)

    @property
    def eligible(self) -> bool:
        return self.is_spot and self.is_active and not self.missing_fields and self.fee_asset == "OUTPUT"

    def to_market_spec(self) -> MarketSpec:
        if not self.is_spot or not self.is_active:
            raise ValueError(f"market is not active Spot: {self.symbol}")
        if self.fee_rate is None:
            raise ValueError(f"unknown fee_rate: {self.symbol}")
        if self.fee_asset != "OUTPUT":
            raise ValueError(f"unsupported or unknown fee asset: {self.symbol}")
        if not self.fee_source:
            raise ValueError(f"unknown fee source: {self.symbol}")
        return MarketSpec(self.symbol, self.base_asset, self.quote_asset,
                          self.fee_rate, FeeAsset.OUTPUT, self.fee_source, self.fee_observed_ms, self.fee_profile_id)

    def to_constraints(self) -> MarketConstraints:
        names = ("price_tick", "quantity_step", "min_quantity", "min_notional")
        missing = tuple(name for name in names if getattr(self, name) is None)
        if missing:
            raise ValueError(f"unknown market constraints for {self.symbol}: {', '.join(missing)}")
        return MarketConstraints(self.price_tick, self.quantity_step,
                                 self.min_quantity, self.min_notional)  # type: ignore[arg-type]

class MarketRegistry:
    """Deterministic registry keyed by normalized market symbol."""
    def __init__(self, markets: Iterable[MarketMetadata]) -> None:
        indexed: dict[str, MarketMetadata] = {}
        for market in markets:
            if market.symbol in indexed:
                raise ValueError(f"duplicate market symbol: {market.symbol}")
            indexed[market.symbol] = market
        self._markets = dict(sorted(indexed.items()))

    def get(self, symbol: str) -> MarketMetadata:
        try:
            return self._markets[symbol]
        except KeyError as exc:
            raise ValueError(f"unknown market: {symbol}") from exc

    def all(self) -> tuple[MarketMetadata, ...]:
        return tuple(self._markets.values())

    def eligible(self) -> tuple[MarketMetadata, ...]:
        return tuple(item for item in self.all() if item.eligible)

    def pricing_specs(self) -> dict[str, MarketSpec]:
        return {item.symbol: item.to_market_spec() for item in self.eligible()}

    def constraints(self) -> dict[str, MarketConstraints]:
        return {item.symbol: item.to_constraints() for item in self.eligible()}
