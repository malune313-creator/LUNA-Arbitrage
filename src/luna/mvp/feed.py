"""Public order-book feed for the MVP: one GET to /v3/orderbook/all per poll, under a local budget."""
from __future__ import annotations

import http.client
import json
from decimal import Decimal
from typing import Callable
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from luna.cycle_pricing import MarketSpec
from luna.market_constraints import MarketConstraints
from luna.market_registry import MarketRegistry
from luna.canonical import CanonicalMarket, MarketStatus, normalize_book_set, to_internal_orderbook
from luna.orderbook import OrderBook, books_from_all_payload
from luna.recorder import PATH
from luna.replay import _split
from luna.request_budget import RequestBudgetExceeded, SlidingWindowRequestBudget


class FeedError(RuntimeError):
    """Any failed poll: transport, HTTP status, JSON, or a non-ok payload. Counted as a failure."""


def fetch_all(
    *,
    base_url: str,
    budget: SlidingWindowRequestBudget,
    clock_ms: Callable[[], int],
    opener: Callable = urlopen,
    timeout: float = 5.0,
) -> tuple[dict, int]:
    url = base_url.rstrip("/") + PATH
    request = Request(url, headers={"Accept": "application/json", "User-Agent": "LUNA-MVP/1.0"}, method="GET")
    try:
        budget.acquire()
        with opener(request, timeout=timeout) as response:
            if response.status != 200:
                raise FeedError(f"HTTP {response.status}")
            payload = json.loads(response.read().decode("utf-8"))
    except RequestBudgetExceeded as exc:
        raise FeedError("local request budget exhausted") from exc
    except HTTPError as exc:
        raise FeedError(f"HTTP error {exc.code}") from exc
    except (URLError, TimeoutError, OSError, http.client.HTTPException) as exc:
        raise FeedError(f"transport failure: {type(exc).__name__}") from exc
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise FeedError("invalid JSON") from exc
    if not isinstance(payload, dict) or payload.get("status") != "ok":
        raise FeedError("payload status is not ok")
    return payload, clock_ms()


def books_from_poll(payload: dict, received_ms: int) -> dict[str, OrderBook]:
    return books_from_all_payload(payload, received_ms)


def markets_for_registry(
    books: dict[str, OrderBook],
    registry: MarketRegistry,
    *,
    source: str,
    verified_rules: dict[str, MarketConstraints],
) -> tuple[dict[str, MarketSpec], dict[str, MarketConstraints], dict[str, OrderBook]]:
    """Build executable specs only from explicit canonical metadata and normalize their books.

    No fee rates are inferred from quote currency or process defaults. Markets without
    active status, verified constraints, fee rate, fee asset or provenance are excluded.
    """
    specs: dict[str, MarketSpec] = {}
    constraints: dict[str, MarketConstraints] = {}
    canonical_markets: dict[str, CanonicalMarket] = {}
    for item in registry.eligible():
        if item.symbol not in books or item.symbol not in verified_rules:
            continue
        try:
            metadata_constraints = item.to_constraints()
            if metadata_constraints != verified_rules[item.symbol]:
                continue
            specs[item.symbol] = item.to_market_spec()
            constraints[item.symbol] = verified_rules[item.symbol]
            canonical_markets[item.symbol] = CanonicalMarket(
                exchange=item.exchange,
                symbol=item.symbol,
                base_asset=item.base_asset,
                quote_asset=item.quote_asset,
                quote_unit=item.quote_unit or ("RLS" if item.quote_asset == "IRT" else item.quote_asset),
                status=MarketStatus.ACTIVE,
                price_tick=item.price_tick,
                quantity_step=item.quantity_step,
                min_quantity=item.min_quantity,
                min_notional=item.min_notional,
                fee_rate=item.fee_rate,
                fee_asset=item.fee_asset,
                fee_source=item.fee_source,
                fee_observed_ms=item.fee_observed_ms,
                fee_profile_id=item.fee_profile_id,
                price_precision=item.price_precision,
                amount_precision=item.amount_precision,
                source=item.source,
            )
        except (ValueError, TypeError):
            specs.pop(item.symbol, None)
            constraints.pop(item.symbol, None)
            canonical_markets.pop(item.symbol, None)
    normalized = normalize_book_set(books, canonical_markets, source=source)
    specs = {s: m for s, m in specs.items() if s in normalized}
    constraints = {s: c for s, c in constraints.items() if s in normalized}
    internal_books = {s: to_internal_orderbook(b) for s, b in normalized.items()}
    return specs, constraints, internal_books


def markets_for(
    books: dict[str, OrderBook], fee_irt: Decimal, fee_usdt: Decimal,
    rules: dict[str, MarketConstraints],
    *,
    allow_legacy_fee_assumption: bool = False,
) -> tuple[dict[str, MarketSpec], dict[str, MarketConstraints]]:
    """Legacy fixture helper. Production MUST use markets_for_registry.

    Quote-based fee defaults are disabled unless a test explicitly opts in. The live service
    never calls this helper; it requires per-market fee asset and provenance metadata.
    """
    if not allow_legacy_fee_assumption:
        return {}, {}
    fee_by_quote = {"IRT": fee_irt, "USDT": fee_usdt}
    markets: dict[str, MarketSpec] = {}
    constraints: dict[str, MarketConstraints] = {}
    for symbol in books:
        if symbol not in rules:
            continue
        try:
            base, quote = _split(symbol)
        except ValueError:
            continue
        if quote not in fee_by_quote:
            continue
        markets[symbol] = MarketSpec(symbol, base, quote, fee_by_quote[quote])
        constraints[symbol] = rules[symbol]
    return markets, constraints
