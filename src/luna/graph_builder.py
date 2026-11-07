"""Build directed conversion edges from validated Spot market metadata."""

from __future__ import annotations

from collections.abc import Iterable

from luna.cycles import ConversionEdge
from luna.cycle_pricing import MarketSpec


def build_conversion_edges(markets: Iterable[MarketSpec]) -> tuple[ConversionEdge, ...]:
    """Create quote→base and base→quote edges for every supplied market."""
    edges: set[ConversionEdge] = set()
    seen_symbols: set[str] = set()
    for market in markets:
        if market.symbol in seen_symbols:
            raise ValueError(f"duplicate market symbol: {market.symbol}")
        seen_symbols.add(market.symbol)
        edges.add(ConversionEdge(market.quote_asset, market.base_asset, market.symbol))
        edges.add(ConversionEdge(market.base_asset, market.quote_asset, market.symbol))
    return tuple(sorted(edges))
