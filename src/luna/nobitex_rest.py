"""Read-only Nobitex public REST order-book adapter (no credentials)."""
from __future__ import annotations
import http.client
import json
import math
import time
from dataclasses import dataclass
from typing import Callable, Protocol
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from luna.orderbook import OrderBook, parse_orderbook
from luna.request_budget import RequestBudgetPolicy, SlidingWindowRequestBudget

# Documented public limit (300 requests per minute). On by default so a caller cannot
# bypass it by omission (R-4). Pass an explicit budget to override.
DEFAULT_BUDGET_POLICY = RequestBudgetPolicy(max_requests=300, window_seconds=60.0)
# Wait used when a 429 carries no backOff: never retry immediately (R-4).
MIN_RATE_LIMIT_WAIT_S = 1.0

BASE_URL = "https://apiv2.nobitex.ir"

class ResponseLike(Protocol):
    status: int
    def read(self) -> bytes: ...
    def __enter__(self): ...
    def __exit__(self, exc_type, exc, tb): ...

@dataclass(frozen=True, slots=True)
class NobitexRestConfig:
    timeout_seconds: float = 5.0
    user_agent: str = "LUNA-Arbitrage-Paper/2.0"
    max_backoff_seconds: float = 30.0
    def __post_init__(self) -> None:
        if self.timeout_seconds <= 0:
            raise ValueError("timeout_seconds must be positive")
        if self.max_backoff_seconds < 0:
            raise ValueError("max_backoff_seconds must be non-negative")

class NobitexRestError(RuntimeError):
    """Safe, credential-free public REST failure."""


class NobitexRateLimited(NobitexRestError):
    """Exchange rate limit. `backoff_seconds` is the wait the exchange asked for."""

    def __init__(self, backoff_seconds: float) -> None:
        super().__init__(f"Nobitex rate limited; back off {backoff_seconds}s")
        self.backoff_seconds = backoff_seconds


def _rate_limit_backoff(body: object) -> float | None:
    """Return the requested backOff when the body is a TooManyRequests error, else None."""
    if not isinstance(body, dict) or body.get("code") != "TooManyRequests":
        return None
    raw = body.get("backOff", 0)
    try:
        value = float(raw)
    except (TypeError, ValueError) as exc:
        raise NobitexRestError("Nobitex rate-limit body has invalid backOff") from exc
    if not math.isfinite(value) or value < 0:
        raise NobitexRestError("Nobitex rate-limit body has invalid backOff")
    return value

class NobitexRestClient:
    def __init__(self, config: NobitexRestConfig = NobitexRestConfig(), *, opener: Callable = urlopen, clock_ms: Callable[[], int], request_budget: SlidingWindowRequestBudget | None = None):
        self._config = config
        self._opener = opener
        self._clock_ms = clock_ms
        self._request_budget = request_budget if request_budget is not None else SlidingWindowRequestBudget(
            DEFAULT_BUDGET_POLICY, monotonic=time.monotonic)

    def fetch_orderbook(self, symbol: str) -> OrderBook:
        """Fetch one order book. Retries once after a rate limit if backOff is within policy."""
        try:
            return self._fetch_once(symbol)
        except NobitexRateLimited as exc:
            if exc.backoff_seconds > self._config.max_backoff_seconds:
                raise
            time.sleep(exc.backoff_seconds)
            return self._fetch_once(symbol)

    def _fetch_once(self, symbol: str) -> OrderBook:
        normalized = symbol.strip().upper()
        if not normalized or not (normalized.isascii() and normalized.isalnum()):
            raise ValueError("symbol must contain only letters and digits")
        request = Request(
            f"{BASE_URL}/v3/orderbook/{normalized}",
            headers={"Accept": "application/json", "User-Agent": self._config.user_agent},
            method="GET",
        )
        try:
            if self._request_budget is not None:
                self._request_budget.acquire()
            with self._opener(request, timeout=self._config.timeout_seconds) as response:
                if response.status != 200:
                    raise NobitexRestError(f"Nobitex returned HTTP {response.status}")
                payload = json.loads(response.read().decode("utf-8"))
            backoff = _rate_limit_backoff(payload)
            if backoff is not None:
                raise NobitexRateLimited(_wait_seconds(backoff))
        except HTTPError as exc:
            backoff = _rate_limit_backoff(_safe_json(exc))
            if exc.code == 429 or backoff is not None:
                raise NobitexRateLimited(_wait_seconds(backoff)) from exc
            raise NobitexRestError(f"Nobitex HTTP error: {exc.code}") from exc
        except (URLError, TimeoutError, OSError, http.client.HTTPException) as exc:
            raise NobitexRestError(f"Nobitex transport failure: {type(exc).__name__}") from exc
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise NobitexRestError("Nobitex returned invalid JSON") from exc
        try:
            received_ms = self._clock_ms()
            return parse_orderbook(payload, normalized, received_ms)
        except (KeyError, TypeError, ValueError, AttributeError, ArithmeticError) as exc:
            raise NobitexRestError("Nobitex order-book payload failed schema validation") from exc


def _wait_seconds(backoff: float | None) -> float:
    """A positive server backOff is honoured; a missing or zero one waits the minimum."""
    return backoff if backoff is not None and backoff > 0 else MIN_RATE_LIMIT_WAIT_S


def _safe_json(exc: HTTPError) -> object:
    try:
        return json.loads(exc.read().decode("utf-8"))
    except Exception:  # body is optional on error responses
        return None
