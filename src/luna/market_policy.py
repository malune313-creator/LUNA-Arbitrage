"""Two-hub market policy: only markets that touch a hub asset are permitted.

Pure predicate and filter. Not yet wired into graph_builder: wiring changes
discovery behaviour and needs explicit approval (gap R1).
"""
from __future__ import annotations

from collections.abc import Iterable, Collection
from dataclasses import dataclass

from luna.cycle_pricing import MarketSpec

DEFAULT_HUBS: frozenset[str] = frozenset({"IRR", "USDT"})


@dataclass(frozen=True, slots=True)
class PolicyResult:
    permitted: tuple[MarketSpec, ...]
    rejected: tuple[MarketSpec, ...]


def is_permitted_market(market: MarketSpec, hubs: Collection[str] = DEFAULT_HUBS) -> bool:
    """A market is permitted when at least one side is a hub asset.

    Hub/hub (IRR/USDT) is permitted. Intermediate/intermediate (e.g. BTC/BNB) is not.
    """
    if not hubs:
        raise ValueError("hub set must not be empty")
    return market.base_asset in hubs or market.quote_asset in hubs


def apply_market_policy(markets: Iterable[MarketSpec], hubs: Collection[str] = DEFAULT_HUBS) -> PolicyResult:
    permitted: list[MarketSpec] = []
    rejected: list[MarketSpec] = []
    for market in markets:
        (permitted if is_permitted_market(market, hubs) else rejected).append(market)
    return PolicyResult(tuple(permitted), tuple(rejected))
