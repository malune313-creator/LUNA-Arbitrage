"""Read-only live probe for Ramzinex public market-data endpoints.

The paths are based on publicly discoverable community API references and remain
unverified against a current official specification. The probe records live HTTP
and JSON evidence; it never authenticates or calls private/trading endpoints.
"""
import json
import sys
import time
import urllib.error
import urllib.request

BASE = "https://publicapi.ramzinex.com"
HEADERS = {
    "Accept": "application/json",
    "User-Agent": "ReadOnly-Ramzinex-Connectivity-Probe/1.1",
}
TIMEOUT = 20


def get_json(name, path):
    request = urllib.request.Request(BASE + path, headers=HEADERS)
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
            "endpoint": name,
            "path": path,
            "error_type": type(exc).__name__,
            "error": str(exc)[:500],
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


def pair_candidates(payload):
    """Find BTC market records without assuming a response envelope."""
    candidates = []
    seen = set()
    for item in walk(payload):
        text = json.dumps(item, ensure_ascii=False).lower()
        if "btc" not in text:
            continue
        pair_id = item.get("pair_id", item.get("id"))
        if pair_id is None or str(pair_id) in seen:
            continue
        seen.add(str(pair_id))
        candidates.append({
            "pair_id": str(pair_id),
            "record_keys": sorted(item.keys())[:40],
            "record_preview": {
                key: item[key] for key in item
                if key in {"symbol", "name", "url_name", "base_currency_symbol",
                           "quote_currency_symbol", "base_currency", "quote_currency"}
            },
        })
    return candidates


def main():
    pairs = get_json("pairs", "/exchange/api/v1.0/exchange/pairs")
    prices = get_json("prices", "/exchange/api/exchange/prices")
    all_books = get_json(
        "all_orderbooks",
        "/exchange/api/v1.0/exchange/orderbooks/buys_sells",
    )

    candidates = pair_candidates(pairs) if pairs is not None else []
    print(json.dumps({
        "btc_pair_candidates": candidates[:10],
        "candidate_count": len(candidates),
    }, ensure_ascii=False))

    pair_book_ok = False
    if candidates:
        pair_id = candidates[0]["pair_id"]
        book = get_json(
            "btc_pair_orderbook",
            f"/exchange/api/v1.0/exchange/orderbooks/{pair_id}/buys_sells",
        )
        pair_book_ok = book is not None

    successes = sum(value is not None for value in (pairs, prices, all_books))
    if pair_book_ok:
        successes += 1
    total = 4
    complete = successes == total and pair_book_ok
    print(json.dumps({
        "summary": "PASS" if complete else "PARTIAL",
        "successful_endpoints": successes,
        "total_endpoints": total,
        "scope": "public read-only only",
        "pair_book_tested": pair_book_ok,
    }))
    return 0 if complete else 1


if __name__ == "__main__":
    sys.exit(main())
