"""Read-only Nobitex public REST order-book adapter (no credentials)."""
from __future__ import annotations
import json
from dataclasses import dataclass
from typing import Callable, Protocol
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from luna.orderbook import OrderBook, parse_orderbook
from luna.request_budget import SlidingWindowRequestBudget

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
    def __post_init__(self) -> None:
        if self.timeout_seconds <= 0:
            raise ValueError("timeout_seconds must be positive")

class NobitexRestError(RuntimeError):
    """Safe, credential-free public REST failure."""

class NobitexRestClient:
    def __init__(self, config: NobitexRestConfig = NobitexRestConfig(), *, opener: Callable = urlopen, clock_ms: Callable[[], int], request_budget: SlidingWindowRequestBudget | None = None):
        self._config = config
        self._opener = opener
        self._clock_ms = clock_ms
        self._request_budget = request_budget

    def fetch_orderbook(self, symbol: str) -> OrderBook:
        normalized = symbol.strip().upper()
        if not normalized or not normalized.isalnum():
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
        except HTTPError as exc:
            raise NobitexRestError(f"Nobitex HTTP error: {exc.code}") from exc
        except (URLError, TimeoutError, OSError) as exc:
            raise NobitexRestError(f"Nobitex transport failure: {type(exc).__name__}") from exc
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise NobitexRestError("Nobitex returned invalid JSON") from exc
        try:
            received_ms = self._clock_ms()
            return parse_orderbook(payload, normalized, received_ms)
        except (KeyError, TypeError, ValueError) as exc:
            raise NobitexRestError("Nobitex order-book payload failed schema validation") from exc
