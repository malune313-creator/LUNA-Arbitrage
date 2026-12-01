#!/usr/bin/env python3
"""Read-only HTTP probes for the LUNA Render services (contract IDs from docs/RENDER_LUNA_UNIFIED_OPERATIONS.md section 7).

Only GET, OPTIONS and POST requests are sent. POST/OPTIONS are expected to be refused (405) and change nothing.
No secret is read from the repo. A valid bearer token (SEC-04) is used only if LUNA_PROBE_TOKEN is set
in the environment, for example from a GitHub secret that the owner has created after rotating tokens.
Output: one JSON document on stdout; exit code 0 always (results are the evidence, not a gate).
"""
from __future__ import annotations

import json
import os
import sys
import time
import urllib.error
import urllib.request

TIMEOUT = 20
UA = "luna-render-probe/1.0 (read-only)"


def call(url: str, method: str = "GET", headers: dict | None = None) -> tuple[int | str, str, float]:
    req = urllib.request.Request(url, method=method, headers={"User-Agent": UA, **(headers or {})})
    t0 = time.monotonic()
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
            body = resp.read(400).decode("utf-8", "replace")
            return resp.status, body, round((time.monotonic() - t0) * 1000, 1)
    except urllib.error.HTTPError as exc:
        body = exc.read(400).decode("utf-8", "replace")
        return exc.code, body, round((time.monotonic() - t0) * 1000, 1)
    except Exception as exc:  # network failure is recorded, never guessed
        return f"ERROR {exc!r}"[:200], "", round((time.monotonic() - t0) * 1000, 1)


def check(results: list, cid: str, desc: str, got, expected, note: str = "") -> None:
    status = "PASS" if got == expected else ("NOT_RUN" if got is None else "FAIL")
    results.append({"id": cid, "check": desc, "got": got, "expected": expected, "result": status, "note": note})


def probe_service(name: str, base: str, token: str | None, expect_label: str) -> dict:
    res: list = []
    code, _, ms = call(f"{base}/healthz")
    check(res, "OPS-01", "/healthz returns 200", code, 200, f"{ms} ms")
    code, body, ms = call(f"{base}/readyz")
    res.append({"id": "OPS-02..04", "check": "/readyz current state (503 before first snapshot, 200 when fresh)",
                "got": code, "expected": "503 or 200", "result": "INFO", "note": f"{ms} ms; body: {body[:120]}"})
    code, _, _ = call(f"{base}/api/status")
    check(res, "SEC-01", "/api/status without Authorization returns 401", code, 401)
    code, _, _ = call(f"{base}/api/status", headers={"Authorization": "Bearer definitely-wrong-token"})
    check(res, "SEC-02", "/api/status with wrong bearer returns 401", code, 401)
    code, _, _ = call(f"{base}/api/status?token=definitely-wrong-token")
    check(res, "SEC-03", "/api/status with token in query only returns 401", code, 401)
    if token:
        code, _, _ = call(f"{base}/api/status", headers={"Authorization": f"Bearer {token}"})
        check(res, "SEC-04", "/api/status with valid bearer returns 200", code, 200)
    else:
        res.append({"id": "SEC-04", "check": "valid bearer returns 200", "got": None, "expected": 200,
                    "result": "NOT_RUN", "note": "no LUNA_PROBE_TOKEN set (owner must rotate and provide)"})
    for method in ("POST", "PUT", "PATCH", "DELETE", "OPTIONS"):
        code, _, _ = call(f"{base}/api/status", method=method)
        check(res, "SEC-05", f"{method} returns 405", code, 405)
    code, html, _ = call(f"{base}/")
    label_ok = expect_label in html if isinstance(html, str) else False
    res.append({"id": "UI-01/02", "check": f"page shows label '{expect_label}'", "got": code,
                "expected": 200, "result": "PASS" if (code == 200 and label_ok) else "FAIL",
                "note": "label found" if label_ok else "label not found in first 400 bytes"})
    return {"service": name, "base": base, "checks": res}


def main() -> int:
    token = os.environ.get("LUNA_PROBE_TOKEN") or None
    out = {
        "run_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "services": [
            probe_service("luna-arbitrage-mvp", "https://luna-arbitrage-mvp.onrender.com", token, "PAPER ONLY"),
            probe_service("luna-sim", "https://luna-sim.onrender.com", token, "SIMULATED RULES"),
        ],
        "not_tested": ["DATA-01..03 (need inspection of the live WS and REST snapshot sets)",
                       "INT-01 (checked separately via Render deploy metadata)", "INT-02 (code review)"],
    }
    json.dump(out, sys.stdout, ensure_ascii=False, indent=1)
    print()
    return 0


if __name__ == "__main__":
    sys.exit(main())
