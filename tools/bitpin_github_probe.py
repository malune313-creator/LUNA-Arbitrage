"""Read-only Bitpin public market-data connectivity probe.

Uses only unauthenticated GET endpoints. No credentials, account endpoints,
orders, withdrawals, or write operations are used.
"""
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

BASE = "https://api.bitpin.org"
HEADERS = {
    "Accept": "application/json",
    "User-Agent": "ReadOnly-Bitpin-Connectivity-Probe/1.0",
}
TIMEOUT = 20


def get_json(name, path):
    request = urllib.request.Request(BASE + path, headers=HEADERS, method="GET")
    started = time.monotonic()
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
            raw = response.read()
            body = json.loads(raw.decode("utf-8"))
            if not isinstance(body, (dict, list)):
                raise ValueError("JSON root must be an object or array")
            result = {
                "endpoint": name,
                "path": path,
                "http_status": response.status,
                "latency_ms": round((time.monotonic() - started) * 1000),
                "content_type": response.headers.get("Content-Type"),
                "json_root_type": type(body).__name__,
                "top_level_keys": sorted(body.keys())[:40] if isinstance(body, dict) else None,
                "item_count": len(body),
                "response_bytes": len(raw),
            }
            print(json.dumps(result, ensure_ascii=False))
            return body
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, ValueError) as exc:
        print(json.dumps({
            "endpoint": name, "path": path,
            "error_type": type(exc).__name__, "error": str(exc)[:500],
        }, ensure_ascii=False))
        return None


def walk(value):
    if isinstance(value, dict):
        yield value
        for child in value.values():
            yield from walk(child)
    elif isinstance(value, list):
        for child in value:
            yield from walk(child)


def discover_btc_symbols(markets):
    found = []
    seen = set()
    for item in walk(markets):
        for key in ("symbol", "market", "code", "url_symbol"):
            value = item.get(key)
            if isinstance(value, str) and "btc" in value.lower():
                normalized = value.strip()
                if normalized and normalized not in seen:
                    seen.add(normalized)
                    found.append(normalized)
    for fallback in ("BTC_IRT", "BTCIRT", "BTC/IRT"):
        if fallback not in seen:
            found.append(fallback)
    return found[:12]


def main():
    markets = get_json("markets", "/api/v1/mkt/markets/")
    tickers = get_json("tickers", "/api/v1/mkt/tickers/")
    symbols = discover_btc_symbols(markets) if markets is not None else [
        "BTC_IRT", "BTCIRT", "BTC/IRT"
    ]
    print(json.dumps({"btc_symbol_candidates": symbols}, ensure_ascii=False))

    orderbook_ok = False
    matches_ok = False
    tested_symbol = None
    for symbol in symbols:
        encoded = urllib.parse.quote(symbol, safe="")
        book = get_json(
            "btc_orderbook",
            f"/api/v1/mth/orderbook/{encoded}/",
        )
        if book is not None:
            orderbook_ok = True
            tested_symbol = symbol
            matches = get_json(
                "btc_recent_matches",
                f"/api/v1/mth/matches/{encoded}/",
            )
            matches_ok = matches is not None
            break

    successes = sum(x is not None for x in (markets, tickers))
    successes += int(orderbook_ok) + int(matches_ok)
    total = 4
    complete = successes == total
    print(json.dumps({
        "summary": "PASS" if complete else "PARTIAL",
        "successful_endpoints": successes,
        "total_endpoints": total,
        "selected_symbol": tested_symbol,
        "scope": "public read-only only",
    }, ensure_ascii=False))
    return 0 if complete else 1


if __name__ == "__main__":
    sys.exit(main())
