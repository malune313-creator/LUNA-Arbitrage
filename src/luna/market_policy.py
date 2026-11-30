"""Market graph admission policy.

IRT and USDT are route-accounting anchors, not a whitelist for graph edges.
Every validated spot market may contribute conversion edges; only cycle origins
are restricted to the configured anchors. Venue-specific denomination exclusions
remain explicit and fail closed.
"""
from __future__ import annotations

from collections.abc import Iterable, Collection
from dataclasses import dataclass

from luna.cycle_pricing import MarketSpec

# For IRT-quoted Nobitex markets, public API prices are in RIAL even though the
# market symbol uses IRT. No IRT/IRR conversion is performed.
DEFAULT_HUBS: frozenset[str] = frozenset({"IRT", "USDT"})


@dataclass(frozen=True, slots=True)
class PolicyResult:
    permitted: tuple[MarketSpec, ...]
    rejected: tuple[MarketSpec, ...]


MULTIPLIER_PREFIXES = ("1K_", "1M_")


def is_multiplier_denominated(symbol: str) -> bool:
    """Exclude 1K_/1M_ symbols until price, quantity and fee scales are verified."""
    return symbol.startswith(MULTIPLIER_PREFIXES)


def is_permitted_market(market: MarketSpec, hubs: Collection[str] = DEFAULT_HUBS) -> bool:
    """Return whether a validated market may enter the graph.

    `hubs` is retained for call compatibility and validated, but it does not
    filter graph membership. Intermediate/intermediate pairs are required to
    discover routes such as IRT -> BTC -> ETH -> USDT -> IRT.
    """
    if not hubs:
        raise ValueError("anchor asset set must not be empty")
    return bool(market.base_asset and market.quote_asset and market.base_asset != market.quote_asset)


def apply_market_policy(markets: Iterable[MarketSpec], hubs: Collection[str] = DEFAULT_HUBS) -> PolicyResult:
    """Admit all well-formed markets; anchor restrictions are applied to cycle origins."""
    permitted: list[MarketSpec] = []
    rejected: list[MarketSpec] = []
    for market in markets:
        (permitted if is_permitted_market(market, hubs) else rejected).append(market)
    return PolicyResult(tuple(permitted), tuple(rejected))
