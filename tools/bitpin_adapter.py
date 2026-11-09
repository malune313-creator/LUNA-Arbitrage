"""Read-only Bitpin public REST adapter.

This layer returns exchange payloads unchanged. Normalization is intentionally
separate until live/official response fixtures establish exact field semantics.
Only unauthenticated GET market-data endpoints are implemented.
"""
import json
import urllib.parse
import urllib.request


REST_BASE = "https://api.bitpin.org"


class BitpinAPIError(RuntimeError):
    pass


class BitpinAdapter:
    def __init__(self, timeout_seconds=15, opener=None):
        if isinstance(timeout_seconds, bool) or timeout_seconds <= 0:
            raise ValueError("timeout_seconds must be positive")
        self.timeout_seconds = timeout_seconds
        self._opener = opener or urllib.request.urlopen

    def _get_json(self, path):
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
            raise BitpinAPIError(f"Bitpin public request failed: {exc}") from exc
        try:
            payload = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise BitpinAPIError("Bitpin returned invalid JSON") from exc
        if not isinstance(payload, (dict, list)):
            raise BitpinAPIError("Bitpin JSON root must be an object or array")
        return payload

    def get_markets(self):
        return self._get_json("/api/v1/mkt/markets/")

    def get_tickers(self):
        return self._get_json("/api/v1/mkt/tickers/")

    def get_orderbook(self, symbol):
        if not isinstance(symbol, str) or not symbol.strip():
            raise ValueError("symbol must be a non-empty string")
        encoded = urllib.parse.quote(symbol.strip(), safe="")
        return self._get_json(f"/api/v1/mth/orderbook/{encoded}/")

    def get_recent_trades(self, symbol):
        if not isinstance(symbol, str) or not symbol.strip():
            raise ValueError("symbol must be a non-empty string")
        encoded = urllib.parse.quote(symbol.strip(), safe="")
        return self._get_json(f"/api/v1/mth/matches/{encoded}/")
