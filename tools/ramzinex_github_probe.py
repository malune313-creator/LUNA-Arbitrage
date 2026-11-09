"""Read-only live probe for Ramzinex public market-data endpoints.

Endpoint paths are community-documented candidates, not official-doc verified.
This probe verifies current reachability and JSON response shape only.
It does not authenticate or call private/trading endpoints.
"""
import json
import sys
import time
import urllib.error
import urllib.request

BASE = "https://publicapi.ramzinex.com"
ENDPOINTS = (
    ("pairs", "/exchange/api/v1.0/exchange/pairs"),
    ("all_orderbooks", "/exchange/api/v1.0/exchange/orderbooks/buys_sells"),
    ("prices", "/exchange/api/exchange/prices"),
)


def probe(name, path):
    url = BASE + path
    request = urllib.request.Request(
        url,
        headers={
            "Accept": "application/json",
            "User-Agent": "ReadOnly-Ramzinex-Connectivity-Probe/1.0",
        },
    )
    started = time.monotonic()
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            raw = response.read()
            elapsed_ms = round((time.monotonic() - started) * 1000)
            body = json.loads(raw.decode("utf-8"))
            if not isinstance(body, (dict, list)):
                raise ValueError("JSON root must be an object or array")
            result = {
                "endpoint": name,
                "path": path,
                "http_status": response.status,
                "latency_ms": elapsed_ms,
                "content_type": response.headers.get("Content-Type"),
                "json_root_type": type(body).__name__,
                "top_level_keys": sorted(body.keys())[:30] if isinstance(body, dict) else None,
                "item_count": len(body) if isinstance(body, (dict, list)) else None,
                "response_bytes": len(raw),
            }
            print(json.dumps(result, ensure_ascii=False))
            return True
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, ValueError) as exc:
        print(json.dumps({
            "endpoint": name,
            "path": path,
            "error_type": type(exc).__name__,
            "error": str(exc)[:500],
        }, ensure_ascii=False))
        return False


def main():
    outcomes = [probe(name, path) for name, path in ENDPOINTS]
    successes = sum(outcomes)
    print(json.dumps({
        "summary": "PASS" if successes == len(ENDPOINTS) else "PARTIAL",
        "successful_endpoints": successes,
        "total_endpoints": len(ENDPOINTS),
        "scope": "public read-only only",
    }))
    return 0 if successes >= 2 else 1


if __name__ == "__main__":
    sys.exit(main())
