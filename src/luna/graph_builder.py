"""Build directed conversion edges from validated Spot market metadata.

By default, edges connect to at least one configured hub.
"""

from __future__ import annotations

from collections.abc import Collection, Iterable

from luna.cycles import ConversionEdge
from luna.cycle_pricing import MarketSpec
from luna.market_policy import DEFAULT_HUBS, is_permitted_market


def build_conversion_edges(
    markets: Iterable[MarketSpec],
    hubs: Collection[str] = DEFAULT_HUBS,
    *,
    allow_cross_pairs: bool = False,
) -> tuple[ConversionEdge, ...]:
    """Create quote→base and base→quote edges for every permitted market.

    Duplicate symbols raise. Non-permitted markets are skipped silently; they
    are reported by market_policy.apply_market_policy when the caller needs them.
    """
    edges: set[ConversionEdge] = set()
    seen_symbols: set[str] = set()
    for market in markets:
        if market.symbol in seen_symbols:
            raise ValueError(f"duplicate market symbol: {market.symbol}")
        seen_symbols.add(market.symbol)
        if not is_permitted_market(market, hubs, allow_cross_pairs=allow_cross_pairs):
            continue
        edges.add(ConversionEdge(market.quote_asset, market.base_asset, market.symbol))
        edges.add(ConversionEdge(market.base_asset, market.quote_asset, market.symbol))
    return tuple(sorted(edges))
