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


def markets_for(
    books: dict[str, OrderBook], fee_irt: Decimal, fee_usdt: Decimal,
    rules: dict[str, MarketConstraints],
) -> tuple[dict[str, MarketSpec], dict[str, MarketConstraints]]:
    """Executable markets: IRT or USDT quote AND verified constraints present. Others are dropped.

    Without verified rules nothing is executable (fail closed). No placeholder is ever used here.
    """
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
