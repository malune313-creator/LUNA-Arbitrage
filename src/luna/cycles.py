"""Deterministic discovery of closed directed conversion cycles."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable


@dataclass(frozen=True, slots=True, order=True)
class ConversionEdge:
    """A directed, executable conversion between two assets."""

    source_asset: str
    target_asset: str
    market: str

    def __post_init__(self) -> None:
        if not self.source_asset or not self.target_asset or not self.market:
            raise ValueError("source_asset, target_asset and market are required")
        if self.source_asset == self.target_asset:
            raise ValueError("self-converting edges are not valid")


@dataclass(frozen=True, slots=True)
class ArbitrageCycle:
    """A closed ordered route; the final edge returns to the start asset."""

    edges: tuple[ConversionEdge, ...]

    def __post_init__(self) -> None:
        if len(self.edges) < 3:
            raise ValueError("a cycle must contain at least 3 conversions")
        if len(self.edges) > 5:
            raise ValueError("a cycle cannot contain more than 5 conversions")
        for current, following in zip(self.edges, self.edges[1:]):
            if current.target_asset != following.source_asset:
                raise ValueError("cycle edges must form a continuous route")
        if self.edges[-1].target_asset != self.edges[0].source_asset:
            raise ValueError("cycle must return to its starting asset")
        visited = [edge.source_asset for edge in self.edges]
        if len(visited) != len(set(visited)):
            raise ValueError("repeated intermediate assets are not allowed")

    @property
    def assets(self) -> tuple[str, ...]:
        return tuple(edge.source_asset for edge in self.edges) + (
            self.edges[-1].target_asset,
        )

    @property
    def origin(self) -> str:
        """Anchor asset this cycle starts and must close in (e.g. IRT or USDT)."""
        return self.edges[0].source_asset

    @property
    def route_id(self) -> str:
        """Stable identity for a route anchored at its origin.

        Rotations are NOT collapsed: the same loop starting at IRT and at USDT
        are distinct candidates with different accounting currencies.
        """
        return "|".join(
            f"{edge.source_asset}>{edge.target_asset}@{edge.market}"
            for edge in self.edges
        )


def find_cycles(
    edges: Iterable[ConversionEdge],
    *,
    min_legs: int = 3,
    max_legs: int = 5,
    starts: Iterable[str] | None = None,
) -> tuple[ArbitrageCycle, ...]:
    """Find deterministic simple directed cycles with a hard five-leg ceiling.

    Both directions are discoverable when represented by directed input edges.
    Each origin asset yields its own candidate: a loop found from IRT and from
    USDT is returned twice, once per origin.
    `starts` restricts enumeration to the given origin assets (default: all);
    the output for those origins is identical to filtering the full result.
    Route discovery does not decide profitability; every candidate must later
    be priced against fresh order-book depth, fees, rounding and risk limits.
    """
    if min_legs < 3:
        raise ValueError("min_legs must be at least 3")
    if max_legs > 5:
        raise ValueError("max_legs cannot exceed 5")
    if min_legs > max_legs:
        raise ValueError("min_legs cannot exceed max_legs")

    ordered_edges = tuple(sorted(set(edges)))
    adjacency: dict[str, list[ConversionEdge]] = {}
    for edge in ordered_edges:
        adjacency.setdefault(edge.source_asset, []).append(edge)

    found: dict[str, ArbitrageCycle] = {}

    start_assets = sorted(adjacency) if starts is None else sorted(set(starts) & adjacency.keys())
    for start in start_assets:
        def walk(
            current: str,
            path: tuple[ConversionEdge, ...],
            visited: frozenset[str],
        ) -> None:
            for edge in adjacency.get(current, []):
                next_asset = edge.target_asset
                leg_count = len(path) + 1

                if next_asset == start:
                    if min_legs <= leg_count <= max_legs:
                        cycle = ArbitrageCycle(path + (edge,))
                        found[cycle.route_id] = cycle
                    continue

                if leg_count >= max_legs or next_asset in visited:
                    continue

                walk(next_asset, path + (edge,), visited | {next_asset})

        walk(start, (), frozenset({start}))

    return tuple(found[key] for key in sorted(found))
