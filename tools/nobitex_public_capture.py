#!/usr/bin/env python3
"""Read-only Nobitex public market-data capture utility.

No authentication, private endpoints, order placement, cancellation, or withdrawals.
Uses only Python's standard library. Live compatibility must be validated in the
user's permitted network environment before operational use.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

BASE = "https://apiv2.nobitex.ir"
DEFAULT_SYMBOLS = ("BTCIRT", "BTCUSDT")
USER_AGENT = "LUNA-Nobitex-Public-Capture/0.1"


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def build_requests(symbols: tuple[str, ...]) -> list[tuple[str, str]]:
    requests = [
        ("options", f"{BASE}/v2/options"),
        ("orderbook_all", f"{BASE}/v3/orderbook/all"),
        ("market_stats_all", f"{BASE}/market/stats"),
    ]
    for symbol in symbols:
        safe = symbol.upper()
        if not safe.isalnum():
            raise ValueError(f"Invalid market symbol: {symbol!r}")
        requests.extend([
            (f"orderbook_{safe}", f"{BASE}/v3/orderbook/{safe}"),
            (f"trades_{safe}", f"{BASE}/v2/trades/{safe}"),
        ])
    return requests


def fetch(url: str, timeout: float = 12.0) -> dict[str, Any]:
    started_utc = utc_now()
    started = time.monotonic()
    req = urllib.request.Request(url, headers={"Accept": "application/json", "User-Agent": USER_AGENT}, method="GET")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as response:
            body = response.read()
            status = response.status
            headers = {k.lower(): v for k, v in response.headers.items()
                       if k.lower() in {"content-type", "date", "cache-control", "etag", "retry-after"}}
    except urllib.error.HTTPError as exc:
        body = exc.read()
        status = exc.code
        headers = {k.lower(): v for k, v in exc.headers.items()
                   if k.lower() in {"content-type", "date", "cache-control", "etag", "retry-after"}}
    duration_ms = round((time.monotonic() - started) * 1000, 3)
    parsed = None
    parse_error = None
    try:
        parsed = json.loads(body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        parse_error = str(exc)
    return {
        "request_started_at_utc": started_utc,
        "response_received_at_utc": utc_now(),
        "duration_ms": duration_ms,
        "http_status": status,
        "headers": headers,
        "api_status": parsed.get("status") if isinstance(parsed, dict) else None,
        "api_code": parsed.get("code") if isinstance(parsed, dict) else None,
        "back_off_seconds": parsed.get("backOff") if isinstance(parsed, dict) else None,
        "parse_error": parse_error,
        "body": body,
        "sha256": hashlib.sha256(body).hexdigest(),
    }


def capture(output_dir: Path, symbols: tuple[str, ...], timeout: float = 12.0,
            pause_seconds: float = 1.1) -> dict[str, Any]:
    requests = build_requests(symbols)
    output_dir.mkdir(parents=True, exist_ok=False)
    manifest: dict[str, Any] = {
        "schema_version": "1.0",
        "collector": USER_AGENT,
        "capture_started_at_utc": utc_now(),
        "base_url": BASE,
        "authentication_used": False,
        "write_endpoints_used": False,
        "records": [],
    }
    for index, (name, url) in enumerate(requests):
        try:
            result = fetch(url, timeout=timeout)
            body = result.pop("body")
            raw_path = output_dir / f"{name}.json"
            raw_path.write_bytes(body)
            record = {"name": name, "method": "GET", "url": url,
                      "raw_file": raw_path.name, **result}
            record["accepted"] = (record["http_status"] == 200
                                  and record["api_status"] == "ok"
                                  and not record["parse_error"])
        except Exception as exc:
            record = {"name": name, "method": "GET", "url": url,
                      "request_started_at_utc": utc_now(),
                      "error": f"{type(exc).__name__}: {exc}", "accepted": False}
        manifest["records"].append(record)
        if index + 1 < len(requests):
            time.sleep(pause_seconds)
    manifest["capture_finished_at_utc"] = utc_now()
    manifest["accepted_count"] = sum(bool(x.get("accepted")) for x in manifest["records"])
    manifest["record_count"] = len(manifest["records"])
    (output_dir / "manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    hash_lines = []
    for path in sorted(output_dir.glob("*.json")):
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        hash_lines.append(f"{digest}  {path.name}")
    (output_dir / "SHA256SUMS.txt").write_text(
        "\n".join(hash_lines) + "\n", encoding="ascii")
    return manifest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Capture unauthenticated Nobitex public market data (GET only).")
    parser.add_argument("--output-dir", default=None,
                        help="New output directory; must not already exist")
    parser.add_argument("--symbols", nargs="+", default=list(DEFAULT_SYMBOLS))
    parser.add_argument("--timeout", type=float, default=12.0)
    parser.add_argument("--pause", type=float, default=1.1,
                        help="Delay between sequential public GET requests; minimum 1 second")
    args = parser.parse_args(argv)
    if args.timeout <= 0 or args.pause < 1.0:
        parser.error("--timeout must be positive and --pause must be at least 1.0 second")
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    output = Path(args.output_dir or f"nobitex_capture_{stamp}").expanduser()
    try:
        result = capture(output, tuple(args.symbols), args.timeout, args.pause)
    except FileExistsError:
        print(f"Refusing to overwrite existing directory: {output}", file=sys.stderr)
        return 2
    except Exception as exc:
        print(f"Capture failed: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
    print(json.dumps({"output_dir": str(output), "accepted": result["accepted_count"],
                      "total": result["record_count"],
                      "manifest": str(output / "manifest.json")}, indent=2))
    return 0 if result["accepted_count"] == result["record_count"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
