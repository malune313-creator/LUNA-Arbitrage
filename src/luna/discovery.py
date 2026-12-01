"""Opportunity discovery: policy → edges → bounded cycles → depth-aware pricing → ranking → selection.

Deterministic and paper-only. Pure function over supplied market data; it does not
fetch, does not reserve capital and does not execute. Fail-closed: any cycle whose
legs cannot be priced on trusted data is rejected with a machine-readable code.

Inputs are the validated market metadata, order books and constraints. Freshness is
enforced here when `now_ms` and `max_book_age_ms` are supplied; otherwise the caller
must have validated freshness upstream (market_data_validation).
"""
from __future__ import annotations

from collections import Counter

from collections.abc import Mapping, Iterable
from dataclasses import dataclass, field
from decimal import Decimal

from luna.cycle_pricing import MarketSpec
from luna.cycles import ArbitrageCycle, find_cycles
from luna.graph_builder import build_conversion_edges
from luna.market_constraints import MarketConstraints
from luna.market_policy import DEFAULT_HUBS, apply_market_policy, is_multiplier_denominated
from luna.orderbook import OrderBook, BookStatus
from luna.selection import Candidate, merge_by_return, rank, select_non_overlapping
from luna.stepped_pricing import price_cycle_stepped
from luna.route_sizing import cross_rate_check, size_route, top_of_book_product

ZERO = Decimal("0")


def _validate_grid(grid: tuple[Decimal, ...]) -> None:
    if not grid:
        raise ValueError("capital_grid must not be empty")
    for amount in grid:
        if not amount.is_finite() or amount <= ZERO:
            raise ValueError("capital_grid amounts must be finite and positive")
    if len(set(grid)) != len(grid):
        raise ValueError("capital_grid must not contain duplicates")


@dataclass(frozen=True, slots=True)
class DiscoveryConfig:
    min_legs: int = 3
    max_legs: int = 4
    # Amounts are in the origin asset's unit. For an IRT origin the unit is RIAL (I8): the default
    # grid is far too small for real analysis and must be set by the operator in rial (I9).
    capital_grid: tuple[Decimal, ...] = (Decimal("100"), Decimal("1000"), Decimal("10000"))
    hubs: frozenset[str] = DEFAULT_HUBS
    origins: frozenset[str] = DEFAULT_HUBS
    # I9: optional per-origin grids (each origin's amounts in its own unit). An origin
    # without an entry uses capital_grid.
    capital_grids: Mapping[str, tuple[Decimal, ...]] = field(default_factory=dict)
    # Depth-sized entry (opt-in): per origin, (lo, hi) bounds. When set for an origin, each route
    # is sized to what the book can pass within these bounds instead of the fixed grid.
    size_bounds: Mapping[str, tuple[Decimal, Decimal]] = field(default_factory=dict)
    sizing_points: int = 32
    # Route-level cross-rate guard (opt-in): reject a route whose asset's IRT/USDT implied rate
    # disagrees with USDTIRT by more than this fraction. None = off (existing behaviour).
    max_cross_deviation: Decimal | None = None
    # Spread gate (opt-in, part of the same cross-rate guard): every book used for a cross-rate
    # mid must have relative spread <= max_spread. None = off.
    max_spread: Decimal | None = None

    allow_cross_pairs: bool = False

    def __post_init__(self) -> None:
        leg_limit = 5 if self.allow_cross_pairs else 4
        if not (3 <= self.min_legs <= self.max_legs <= leg_limit):
            raise ValueError(f"require 3 <= min_legs <= max_legs <= {leg_limit}")
        _validate_grid(self.capital_grid)
        if not self.hubs:
            raise ValueError("hubs must not be empty")
        if not self.origins or not self.origins <= self.hubs:
            raise ValueError("origins must be a non-empty subset of hubs")
        object.__setattr__(self, "capital_grid", tuple(sorted(self.capital_grid)))
        grids = {}
        for origin, grid in self.capital_grids.items():
            if origin not in self.origins:
                raise ValueError(f"capital_grids origin {origin} is not a configured origin")
            _validate_grid(grid)
            grids[origin] = tuple(sorted(grid))
        object.__setattr__(self, "capital_grids", grids)
        bounds = {}
        for origin, (lo, hi) in self.size_bounds.items():
            if origin not in self.origins:
                raise ValueError(f"size_bounds origin {origin} is not a configured origin")
            if not (lo.is_finite() and hi.is_finite() and ZERO < lo <= hi):
                raise ValueError("size_bounds must be finite with 0 < lo <= hi")
            bounds[origin] = (lo, hi)
        object.__setattr__(self, "size_bounds", bounds)
        if self.sizing_points < 2:
            raise ValueError("sizing_points must be at least 2")
        if self.max_cross_deviation is not None and not (ZERO < self.max_cross_deviation < Decimal("1")):
            raise ValueError("max_cross_deviation must be in (0, 1) or None")
        if self.max_spread is not None and not (ZERO < self.max_spread < Decimal("1")):
            raise ValueError("max_spread must be in (0, 1) or None")

    def grid_for(self, origin: str) -> tuple[Decimal, ...]:
        return self.capital_grids.get(origin, self.capital_grid)


@dataclass(frozen=True, slots=True)
class PricedRoute:
    route_id: str
    origin: str
    assets: tuple[str, ...]
    hop_count: int
    markets: frozenset[str]
    best_amount: Decimal
    final_amount: Decimal
    net_profit: Decimal
    capacity: Decimal
    # (market, side, base quantity) per leg: side "ask" buys base from asks, "bid" sells base into bids.
    leg_fills: tuple[tuple[str, str, Decimal], ...] = ()


@dataclass(frozen=True, slots=True)
class Rejection:
    route_id: str
    origin: str
    code: str
    detail: str


@dataclass(frozen=True, slots=True)
class DiscoveryResult:
    policy_rejected_markets: tuple[str, ...]
    cycles_considered: int
    priced: tuple[PricedRoute, ...]
    rejections: tuple[Rejection, ...]
    ranked: tuple[Candidate, ...]
    selected: tuple[Candidate, ...]
    selected_cycles: tuple[ArbitrageCycle, ...]
    diagnostics: Mapping[str, int] = field(default_factory=dict)


def _classify(message: str) -> str:
    text = message.lower()
    if "not valid" in text:
        return "MARKET_UNTRUSTED"
    if "insufficient" in text:
        return "INSUFFICIENT_DEPTH"
    if "minimum" in text:
        return "BELOW_MARKET_MINIMUM"
    if "missing" in text or "mismatch" in text or "direction" in text:
        return "INVALID_ROUTE"
    return "INVALID_ROUTE"


def _reference_problem(books: Mapping[str, OrderBook], now_ms: int | None, max_age_ms: int | None) -> tuple[str, str] | None:
    """The cross-rate guard reads the USDTIRT mid as its reference for every route, including
    routes that do not contain it. Its presence, status and age therefore gate every route."""
    ref = books.get("USDTIRT")
    if ref is None or ref.status is not BookStatus.VALID:
        return ("MARKET_UNTRUSTED", "USDTIRT")
    if now_ms is not None and max_age_ms is not None and now_ms - ref.received_timestamp_ms > max_age_ms:
        return ("STALE_ORDERBOOK", "USDTIRT")
    return None


def _stale_markets(cycle: ArbitrageCycle, books: Mapping[str, OrderBook], now_ms: int, max_age_ms: int) -> list[str]:
    stale = []
    for edge in cycle.edges:
        book = books.get(edge.market)
        if book is not None and now_ms - book.received_timestamp_ms > max_age_ms:
            stale.append(edge.market)
    return stale


def _price_route(
    cycle: ArbitrageCycle,
    grid: tuple[Decimal, ...],
    markets: Mapping[str, MarketSpec],
    books: Mapping[str, OrderBook],
    constraints: Mapping[str, MarketConstraints],
) -> tuple[PricedRoute | None, str | None, str]:
    feasible: list[tuple[Decimal, Decimal, Decimal]] = []  # (net_profit, amount, final)
    first_error: str | None = None
    for amount in grid:
        try:
            quote = price_cycle_stepped(cycle, amount, markets, books, constraints, accounting_asset=cycle.origin)
        except ValueError as exc:
            if first_error is None:
                first_error = str(exc)
            continue
        feasible.append((quote.quote.net_profit, amount, quote.quote.final_amount))
    if not feasible:
        return None, _classify(first_error or "no feasible amount"), first_error or "no feasible amount"
    best_profit, best_amount, best_final = max(feasible, key=lambda t: (t[0], -t[1]))
    if best_profit <= ZERO:
        return None, "NEGATIVE_NET_PROFIT", f"best tested net profit {best_profit}"
    route = PricedRoute(
        route_id=cycle.route_id,
        origin=cycle.origin,
        assets=cycle.assets,
        hop_count=len(cycle.edges),
        markets=frozenset(e.market for e in cycle.edges),
        best_amount=best_amount,
        final_amount=best_final,
        net_profit=best_profit,
        capacity=max(amount for _, amount, _ in feasible),
    )
    return route, None, ""


def _price_sized(cycle, config, permitted, books, constraints):
    product = top_of_book_product(cycle, permitted, books)
    if product is None:
        return None, "INVALID_ROUTE", "missing market metadata, order book, or an empty side"
    if product <= ZERO or product <= Decimal("1"):
        return None, "NEGATIVE_NET_PROFIT", "best-price product after fees is not above 1"
    lo, hi = config.size_bounds[cycle.origin]
    sized = size_route(cycle, lo, hi, permitted, books, constraints, points=config.sizing_points)
    if sized is None:
        return None, "NEGATIVE_NET_PROFIT", "no depth-feasible size within bounds is profitable"
    quote = sized.quote
    fills = []
    for leg in quote.legs:
        spec = permitted[leg.market]
        if leg.output_asset == spec.base_asset:
            fills.append((leg.market, "ask", leg.gross_output))
        else:
            fills.append((leg.market, "bid", leg.input_amount))
    route = PricedRoute(
        route_id=cycle.route_id,
        origin=cycle.origin,
        assets=cycle.assets,
        hop_count=len(cycle.edges),
        markets=frozenset(e.market for e in cycle.edges),
        best_amount=sized.best_amount,
        final_amount=quote.final_amount,
        net_profit=sized.net_profit,
        capacity=sized.capacity,
        leg_fills=tuple(fills),
    )
    return route, None, ""


def plan_concurrent(
    result: "DiscoveryResult",
    capital: Mapping[str, Decimal],
    max_concurrent: int,
    per_origin_slots: Mapping[str, int] | None = None,
) -> tuple[PricedRoute, ...]:
    """Pick up to max_concurrent routes in ranked order: no shared market, each origin's
    summed best amounts stay within that origin's capital (units are per origin), and,
    when per_origin_slots is given, each origin runs at most its slot count at once."""
    if max_concurrent < 1:
        raise ValueError("max_concurrent must be at least 1")
    slots = dict(per_origin_slots or {})
    if any(v < 0 for v in slots.values()):
        raise ValueError("per_origin_slots must be non-negative")
    by_id = {r.route_id: r for r in result.priced}
    chosen: list[PricedRoute] = []
    used: set[str] = set()
    spent: dict[str, Decimal] = {}
    count: dict[str, int] = {}
    for candidate in result.ranked:
        if len(chosen) >= max_concurrent:
            break
        route = by_id[candidate.route_id]
        if not used.isdisjoint(route.markets):
            continue
        if per_origin_slots is not None and count.get(route.origin, 0) >= slots.get(route.origin, 0):
            continue
        total = spent.get(route.origin, ZERO) + route.best_amount
        if total > capital.get(route.origin, ZERO):
            continue
        chosen.append(route)
        used |= route.markets
        spent[route.origin] = total
        count[route.origin] = count.get(route.origin, 0) + 1
    return tuple(chosen)


def discover(
    markets: Mapping[str, MarketSpec],
    books: Mapping[str, OrderBook],
    constraints: Mapping[str, MarketConstraints],
    config: DiscoveryConfig = DiscoveryConfig(),
    *,
    now_ms: int | None = None,
    max_book_age_ms: int | None = None,
) -> DiscoveryResult:
    if (now_ms is None) != (max_book_age_ms is None):
        raise ValueError("now_ms and max_book_age_ms must be supplied together")

    policy = apply_market_policy(markets.values(), config.hubs, allow_cross_pairs=config.allow_cross_pairs)
    # Denomination exclusion (R-3): 1K_/1M_ markets are not priced until their scale is verified (S7).
    kept_markets = tuple(m for m in policy.permitted if not is_multiplier_denominated(m.symbol))
    denominated = tuple(m.symbol for m in policy.permitted if is_multiplier_denominated(m.symbol))
    permitted = {m.symbol: m for m in kept_markets}
    edges = build_conversion_edges(
        kept_markets, hubs=config.hubs, allow_cross_pairs=config.allow_cross_pairs
    )
    cycles = tuple(
        find_cycles(edges, min_legs=config.min_legs, max_legs=config.max_legs, starts=config.origins)
    )

    priced: list[PricedRoute] = []
    rejections: list[Rejection] = []
    guard_on = config.max_cross_deviation is not None or config.max_spread is not None
    reference_problem = _reference_problem(books, now_ms, max_book_age_ms) if guard_on else None
    for cycle in cycles:
        missing_books = [edge.market for edge in cycle.edges if edge.market not in books]
        if missing_books:
            rejections.append(Rejection(cycle.route_id, cycle.origin, "MISSING_ORDERBOOK", ",".join(missing_books)))
            continue
        if now_ms is not None:
            stale = _stale_markets(cycle, books, now_ms, max_book_age_ms)
            if stale:
                rejections.append(Rejection(cycle.route_id, cycle.origin, "STALE_ORDERBOOK", ",".join(stale)))
                continue
        non_valid = [e.market for e in cycle.edges if e.market in books and books[e.market].status is not BookStatus.VALID]
        if non_valid:
            rejections.append(Rejection(cycle.route_id, cycle.origin, "MARKET_UNTRUSTED", ",".join(non_valid)))
            continue
        missing_rules = [edge.market for edge in cycle.edges if edge.market not in constraints]
        if missing_rules:
            rejections.append(Rejection(cycle.route_id, cycle.origin, "MISSING_MARKET_RULES", ",".join(missing_rules)))
            continue
        if guard_on and reference_problem is not None:
            rejections.append(Rejection(cycle.route_id, cycle.origin, reference_problem[0], reference_problem[1]))
            continue
        if guard_on and cycle.origin in config.size_bounds:
            # Cheap lossless pre-filter first (same test _price_sized applies): a cycle that cannot be
            # profitable is rejected before the costlier cross-rate guard runs. Routes are unchanged;
            # only the reason code of a cycle that fails both checks can differ.
            product = top_of_book_product(cycle, permitted, books)
            if product is None:
                rejections.append(Rejection(cycle.route_id, cycle.origin, "INVALID_ROUTE",
                                            "missing market metadata, order book, or an empty side"))
                continue
            if product <= ZERO or product <= Decimal("1"):
                rejections.append(Rejection(cycle.route_id, cycle.origin, "NEGATIVE_NET_PROFIT",
                                            "best-price product after fees is not above 1"))
                continue
        if guard_on:
            reason = cross_rate_check(cycle, permitted, books, config.max_cross_deviation,
                                      max_spread=config.max_spread)
            if reason is not None:
                code, _, detail = reason.partition(":")
                rejections.append(Rejection(cycle.route_id, cycle.origin, code, detail))
                continue
        if cycle.origin in config.size_bounds:
            route, code, detail = _price_sized(cycle, config, permitted, books, constraints)
        else:
            route, code, detail = _price_route(cycle, config.grid_for(cycle.origin), permitted, books, constraints)
        if route is None:
            rejections.append(Rejection(cycle.route_id, cycle.origin, code or "INVALID_ROUTE", detail))
        else:
            priced.append(route)

    # Net profit is compared only inside one origin (one accounting unit).
    # Origins are interleaved by return, a unit-free ratio (net profit / best amount).
    by_origin: dict[str, list[Candidate]] = {}
    returns: dict[str, Decimal] = {}
    for r in priced:
        by_origin.setdefault(r.origin, []).append(
            Candidate(r.route_id, r.net_profit, r.capacity, r.hop_count, r.markets)
        )
        returns[r.route_id] = r.net_profit / r.best_amount
    ranked_by_origin = {origin: rank(items) for origin, items in by_origin.items()}
    ranked = merge_by_return(ranked_by_origin, returns)
    selected = select_non_overlapping(ranked)
    cycles_by_id = {c.route_id: c for c in cycles}
    selected_cycles = tuple(cycles_by_id[c.route_id] for c in selected)
    diagnostics = {
        "policy_rejected_markets": len(policy.rejected) + len(denominated),
        "cycles": len(cycles),
        "priced": len(priced),
        "rejected": len(rejections),
        "selected": len(selected),
    }
    # Reason-code counts (reporting only): shows which guard rejects the cycles.
    for code, count in sorted(Counter(r.code for r in rejections).items()):
        diagnostics[f"rejected_{code}"] = count
    return DiscoveryResult(
        policy_rejected_markets=tuple(sorted([m.symbol for m in policy.rejected] + list(denominated))),
        cycles_considered=len(cycles),
        priced=tuple(sorted(priced, key=lambda r: r.route_id)),
        rejections=tuple(sorted(rejections, key=lambda r: (r.route_id, r.code))),
        ranked=ranked,
        selected=selected,
        selected_cycles=selected_cycles,
        diagnostics=diagnostics,
    )


def plan_best(
    result: "DiscoveryResult",
    capital: Mapping[str, Decimal],
    per_origin_slots: Mapping[str, int],
    pool: int = 12,
) -> tuple[PricedRoute, ...]:
    """Exact best plan over the top `pool` ranked routes per origin.

    Chooses, for each origin, up to its slot count of routes; all chosen routes must be
    market-disjoint and each origin's summed best amounts must stay within its capital.
    Objective (units never mixed), in order: how many origins are represented (every origin
    gets at least one trade when possible), then the number of routes, then the sum of
    unit-free returns (net profit / best amount).
    """
    from itertools import combinations

    if pool < 1:
        raise ValueError("pool must be at least 1")
    by_id = {r.route_id: r for r in result.priced}
    ranked_by_origin: dict[str, list[PricedRoute]] = {}
    for candidate in result.ranked:
        route = by_id[candidate.route_id]
        ranked_by_origin.setdefault(route.origin, []).append(route)
    options: dict[str, list[tuple[PricedRoute, ...]]] = {}
    for origin, slots in per_origin_slots.items():
        if slots < 0:
            raise ValueError("per_origin_slots must be non-negative")
        pool_routes = ranked_by_origin.get(origin, [])[:pool]
        combos: list[tuple[PricedRoute, ...]] = [()]
        for size in range(1, slots + 1):
            for combo in combinations(pool_routes, size):
                if sum(r.best_amount for r in combo) <= capital.get(origin, ZERO):
                    markets = [m for r in combo for m in r.markets]
                    if len(markets) == len(set(markets)):
                        combos.append(combo)
        options[origin] = combos
    best: tuple[PricedRoute, ...] = ()
    best_key: tuple[Decimal, Decimal, Decimal] = (ZERO, ZERO, ZERO)
    origins = sorted(options)

    def search(index: int, chosen: tuple[PricedRoute, ...], used: frozenset[str]) -> None:
        nonlocal best, best_key
        if index == len(origins):
            covered = len({r.origin for r in chosen})
            key = (Decimal(covered), Decimal(len(chosen)), sum((r.net_profit / r.best_amount for r in chosen), ZERO))
            if key > best_key:
                best, best_key = chosen, key
            return
        for combo in options[origins[index]]:
            markets = frozenset(m for r in combo for m in r.markets)
            if used.isdisjoint(markets):
                search(index + 1, chosen + combo, used | markets)

    search(0, (), frozenset())
    return best
