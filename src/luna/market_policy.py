"""Two-hub market policy: only markets that touch a hub asset are permitted.

Pure predicate and filter. Not yet wired into graph_builder: wiring changes
discovery behaviour and needs explicit approval (gap R1).
"""
from __future__ import annotations

from collections.abc import Iterable, Collection
from dataclasses import dataclass

from luna.cycle_pricing import MarketSpec

# Price unit contract (decision 2026-11-21, I8 option 1): prices and quantities are kept exactly as
# Nobitex's public API delivers them. For IRT-quoted markets the API price is in RIAL, although the
# symbol says IRT. No IRT/IRR conversion is performed. Absolute thresholds on IRT-quoted notionals
# must be expressed in rial.
DEFAULT_HUBS: frozenset[str] = frozenset({"IRT", "USDT"})


@dataclass(frozen=True, slots=True)
class PolicyResult:
    permitted: tuple[MarketSpec, ...]
    rejected: tuple[MarketSpec, ...]


MULTIPLIER_PREFIXES = ("1K_", "1M_")


def is_multiplier_denominated(symbol: str) -> bool:
    """Symbols quoted per 1,000 or 1,000,000 units (e.g. 1K_SHIB). Excluded until the scale of
    price, quantity and fee is verified (S7): a scale mismatch would misprice every leg."""
    return symbol.startswith(MULTIPLIER_PREFIXES)


def is_permitted_market(market: MarketSpec, hubs: Collection[str] = DEFAULT_HUBS) -> bool:
    """A market is permitted when at least one side is a hub asset.

    Hub/hub (IRT/USDT) is permitted. Intermediate/intermediate (e.g. BTC/BNB) is not.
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
