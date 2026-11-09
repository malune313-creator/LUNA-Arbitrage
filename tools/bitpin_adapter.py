"""Read-only Bitpin public market-data adapter.

Only unauthenticated GET market-data endpoints are implemented. Payloads remain
raw until fixtures/live evidence establish exact field semantics. Per-instance
request pacing stays below documented public endpoint limits.
"""
import json
import threading
import time
import urllib.parse
import urllib.request


REST_BASE = "https://api.bitpin.org"
# Conservative minimum spacing, derived from the official per-minute buckets.
_BUCKET_INTERVAL_SECONDS = {
    "markets": 60.0 / 200.0,
    "tickers": 60.0 / 300.0,
    "orderbook": 1.0,
    "matches": 1.0,
}


class BitpinAPIError(RuntimeError):
    pass


class _RequestPacer:
    """Thread-safe per-bucket pacing; this is not a distributed rate limiter."""

    def __init__(self, clock=None, sleep=None):
        self._clock = clock or time.monotonic
        self._sleep = sleep or time.sleep
        self._lock = threading.Lock()
        self._last_request = {}

    def wait(self, bucket):
        interval = _BUCKET_INTERVAL_SECONDS[bucket]
        with self._lock:
            now = self._clock()
            previous = self._last_request.get(bucket)
            if previous is not None:
                delay = interval - (now - previous)
                if delay > 0:
                    self._sleep(delay)
                    now = self._clock()
            self._last_request[bucket] = now


class BitpinAdapter:
    """Public read-only spot market-data adapter."""

    def __init__(self, timeout_seconds=15, opener=None, pacer=None):
        if isinstance(timeout_seconds, bool) or timeout_seconds <= 0:
            raise ValueError("timeout_seconds must be positive")
        self.timeout_seconds = timeout_seconds
        self._opener = opener or urllib.request.urlopen
        self._pacer = pacer or _RequestPacer()

    def _get_json(self, path, bucket):
        self._pacer.wait(bucket)
        request = urllib.request.Request(
            REST_BASE + path,
            headers={
                "Accept": "application/json",
                "User-Agent": "ReadOnly-Bitpin-Adapter/1.0",
            },
            method="GET",
        )
        try:
            with self._opener(request, timeout=self.timeout_seconds) as response:
                status = getattr(response, "status", 200)
                if status != 200:
                    raise BitpinAPIError(f"Bitpin returned HTTP {status}")
                raw = response.read()
        except BitpinAPIError:
            raise
        except Exception as exc:
            code = getattr(exc, "code", None)
            if code is not None:
                raise BitpinAPIError(f"Bitpin returned HTTP {code}") from exc
            raise BitpinAPIError(f"Bitpin public request failed: {exc}") from exc
        try:
            payload = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise BitpinAPIError("Bitpin returned invalid JSON") from exc
        if not isinstance(payload, (dict, list)):
            raise BitpinAPIError("Bitpin JSON root must be an object or array")
        return payload

    def get_markets(self):
        return self._get_json("/api/v1/mkt/markets/", "markets")

    def get_tickers(self):
        return self._get_json("/api/v1/mkt/tickers/", "tickers")

    def get_orderbook(self, symbol):
        if not isinstance(symbol, str) or not symbol.strip():
            raise ValueError("symbol must be a non-empty string")
        encoded = urllib.parse.quote(symbol.strip(), safe="")
        return self._get_json(f"/api/v1/mth/orderbook/{encoded}/", "orderbook")

    def get_recent_trades(self, symbol):
        if not isinstance(symbol, str) or not symbol.strip():
            raise ValueError("symbol must be a non-empty string")
        encoded = urllib.parse.quote(symbol.strip(), safe="")
        return self._get_json(f"/api/v1/mth/matches/{encoded}/", "matches")
