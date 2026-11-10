"""Bounded, read-only live probe for Ramzinex public market-data candidates.

Endpoint paths are community-sourced discovery candidates, not an official
contract. This probe never authenticates or calls private/trading endpoints.
"""
import json
import sys
import time
import urllib.error
import urllib.request

BASE = "https://publicapi.ramzinex.com"
HEADERS = {
    "Accept": "application/json",
    "User-Agent": "LUNA-Ramzinex-Public-Probe/1.2",
}
TIMEOUT = 12
MAX_RESPONSE_BYTES = 5 * 1024 * 1024
MAX_ATTEMPTS = 3
RETRYABLE_STATUS = {429, 500, 502, 503, 504}


def _retry_delay(attempt, retry_after=None):
    """Bound server-provided Retry-After and exponential fallback delays."""
    if retry_after:
        try:
            return min(5.0, max(0.0, float(retry_after)))
        except (TypeError, ValueError):
            pass
    return min(4.0, 0.5 * (2 ** (attempt - 1)))


def get_json(name, path):
    """Fetch one public endpoint with bounded retries and response size."""
    request = urllib.request.Request(BASE + path, headers=HEADERS)
    started = time.monotonic()
    last_error = None

    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
                raw = response.read(MAX_RESPONSE_BYTES + 1)
                if len(raw) > MAX_RESPONSE_BYTES:
                    raise ValueError("response exceeds configured size limit")
                content_type = response.headers.get("Content-Type", "")
                if "json" not in content_type.lower():
                    raise ValueError("unexpected content type; expected JSON")
                body = json.loads(raw.decode("utf-8"))
                if not isinstance(body, (dict, list)):
                    raise ValueError("JSON root must be an object or array")
                result = {
                    "endpoint": name,
                    "path": path,
                    "http_status": response.status,
                    "attempt": attempt,
                    "latency_ms": round((time.monotonic() - started) * 1000),
                    "content_type": content_type,
                    "json_root_type": type(body).__name__,
                    "top_level_keys": sorted(body.keys())[:40] if isinstance(body, dict) else None,
                    "item_count": len(body),
                    "response_bytes": len(raw),
                }
                print(json.dumps(result, ensure_ascii=False))
                return body
        except urllib.error.HTTPError as exc:
            last_error = {"error_type": "HTTPError", "http_status": exc.code}
            if exc.code not in RETRYABLE_STATUS or attempt == MAX_ATTEMPTS:
                break
            delay = _retry_delay(attempt, exc.headers.get("Retry-After"))
            time.sleep(delay)
        except (urllib.error.URLError, TimeoutError) as exc:
            last_error = {"error_type": type(exc).__name__, "error": str(exc)[:250]}
            if attempt == MAX_ATTEMPTS:
                break
            time.sleep(_retry_delay(attempt))
        except (json.JSONDecodeError, UnicodeDecodeError, ValueError) as exc:
            last_error = {"error_type": type(exc).__name__, "error": str(exc)[:250]}
            break

    result = {
        "endpoint": name,
        "path": path,
        "attempts": attempt,
        "latency_ms": round((time.monotonic() - started) * 1000),
        **(last_error or {"error_type": "UnknownError"}),
    }
    print(json.dumps(result, ensure_ascii=False))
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
    """Find candidate BTC market records without hardcoding pair IDs."""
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
    if len(candidates) == 1:
        pair_id = candidates[0]["pair_id"]
        book = get_json(
            "btc_pair_orderbook",
            f"/exchange/api/v1.0/exchange/orderbooks/{pair_id}/buys_sells",
        )
        pair_book_ok = book is not None
    elif len(candidates) > 1:
        print(json.dumps({
            "endpoint": "btc_pair_orderbook",
            "status": "SKIPPED_AMBIGUOUS_PAIR",
            "reason": "multiple BTC pair candidates; refusing to select an arbitrary pair ID",
        }))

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
        "retry_policy": {"max_attempts": MAX_ATTEMPTS, "retryable_status": sorted(RETRYABLE_STATUS)},
    }))
    return 0 if complete else 1


if __name__ == "__main__":
    sys.exit(main())
