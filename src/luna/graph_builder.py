"""Build both directed conversion edges for every admitted spot market.

Anchor assets constrain cycle origins in discovery; they do not filter the
market graph. A market A/B contributes quote→base and base→quote edges.
"""
from __future__ import annotations

from collections.abc import Iterable

from luna.cycles import ConversionEdge
from luna.cycle_pricing import MarketSpec


def build_conversion_edges(markets: Iterable[MarketSpec]) -> tuple[ConversionEdge, ...]:
    """Create deterministic bidirectional conversion edges for all supplied markets.

    Duplicate symbols raise. Admission, venue status, fee metadata and market
    constraints must already have been validated by the caller.
    """
    edges: set[ConversionEdge] = set()
    seen_symbols: set[str] = set()
    for market in markets:
        if market.symbol in seen_symbols:
            raise ValueError(f"duplicate market symbol: {market.symbol}")
        seen_symbols.add(market.symbol)
        edges.add(ConversionEdge(market.quote_asset, market.base_asset, market.symbol))
        edges.add(ConversionEdge(market.base_asset, market.quote_asset, market.symbol))
    return tuple(sorted(edges))
