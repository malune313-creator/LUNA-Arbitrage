#!/usr/bin/env python3
"""LUNA laptop probe: one run, public data only, one report file to send back.

Paper only. No API key, no login, no order, no withdrawal. Only HTTPS GET to apiv2.nobitex.ir and
a public WebSocket subscription to ws.nobitex.ir. The script refuses any other host.

What it measures on THIS machine and network:
  1. Environment: Python version, UTC time, clock offset from the server Date header.
  2. Public rules: /v2/options (minOrders, precisions, fees) saved raw with its SHA-256.
  3. Rate-limit evidence: any rate-limit or backOff header or body on responses.
  4. REST latency: 300 samples at 1.0 s spacing (about 5 minutes), via tools/nobitex_latency_benchmark.
  5. WebSocket: 10 minutes of public order-book and trade frames, via tools/nobitex_ws_recorder
     (connection quality only; the journal does not read this format).
  6. REST snapshots of /v3/orderbook/all for 10 minutes (one every 5 s), via src/luna/recorder.py.
  7. Manifest (SHA-256) of the REST recording and the journal over it.

Run from the repository root, on the same network you will use for LUNA:

    python3 tools/laptop_probe/probe.py            # full run, about 16 minutes
    python3 tools/laptop_probe/probe.py --quick    # 30 latency samples, 1 minute WebSocket (test run)

Output: probe_out/<UTC timestamp>/ and probe_out/<UTC timestamp>.zip. Send the .zip only.
Requires Python 3.12 or newer. No pip install is needed. Termux: `pkg install python`.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import platform
import subprocess
import sys
import time
import zipfile
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

ALLOWED_HOSTS = {"apiv2.nobitex.ir", "ws.nobitex.ir"}
OPTIONS_URL = "https://apiv2.nobitex.ir/v2/options"
ROOT = Path(__file__).resolve().parents[2]
SYMBOLS = ("BTCIRT", "USDTIRT")
RATE_HINTS = ("rate", "limit", "retry", "backoff", "throttl")


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def check_host(url: str) -> None:
    host = urlsplit(url).hostname or ""
    if host not in ALLOWED_HOSTS:
        raise RuntimeError(f"host not allowed for the probe: {host}")


def step_environment() -> dict:
    return {
        "python": sys.version.split()[0],
        "python_ok": sys.version_info >= (3, 12),
        "platform": platform.platform(),
        "utc_now": utc_now(),
        "repo_root": str(ROOT),
        "repo_has_src": (ROOT / "src" / "luna").is_dir(),
    }


def http_get(url: str, timeout: float = 10.0) -> dict:
    check_host(url)
    req = Request(url, headers={"User-Agent": "luna-laptop-probe/1", "Accept": "application/json"}, method="GET")
    local_before = time.time()
    t0 = time.perf_counter()
    try:
        with urlopen(req, timeout=timeout) as resp:  # noqa: S310 - host checked above
            body = resp.read()
            status = resp.status
            headers = dict(resp.headers.items())
    except Exception as exc:  # the probe records failures; it does not stop
        return {"ok": False, "error": f"{type(exc).__name__}: {exc}", "elapsed_ms": round((time.perf_counter() - t0) * 1000, 1)}
    elapsed = (time.perf_counter() - t0) * 1000
    server_date = headers.get("Date")
    offset_s = None
    if server_date:
        try:
            offset_s = round(parsedate_to_datetime(server_date).timestamp() - (local_before + elapsed / 2000), 3)
        except (TypeError, ValueError):
            offset_s = None
    return {"ok": True, "status": status, "elapsed_ms": round(elapsed, 1), "body": body,
            "headers": headers, "server_date": server_date, "clock_offset_s_estimate": offset_s}


def step_options(out: Path) -> dict:
    res = http_get(OPTIONS_URL)
    report: dict = {k: v for k, v in res.items() if k != "body"}
    if not res.get("ok"):
        return report
    body = res["body"]
    (out / "options_raw.json").write_bytes(body)
    report["body_sha256"] = hashlib.sha256(body).hexdigest()
    report["body_bytes"] = len(body)
    report["rate_related_headers"] = {k: v for k, v in res["headers"].items()
                                      if any(h in k.lower() for h in RATE_HINTS)}
    try:
        doc = json.loads(body)
    except json.JSONDecodeError as exc:
        report["parse_error"] = str(exc)
        return report
    report["envelope_status"] = doc.get("status")
    nob = doc.get("nobitex") if isinstance(doc, dict) else None
    report["has_nobitex_object"] = isinstance(nob, dict)
    if isinstance(nob, dict):
        report["minOrders"] = nob.get("minOrders")
        report["pricePrecisions"] = {s: (nob.get("pricePrecisions") or {}).get(s) for s in SYMBOLS}
        report["amountPrecisions"] = {s: (nob.get("amountPrecisions") or {}).get(s) for s in SYMBOLS}
        report["tradingFees"] = nob.get("tradingFees")
        report["top_level_keys"] = sorted(doc.keys())
        report["nobitex_keys"] = sorted(nob.keys())
    rate_text = body.decode("utf-8", "replace").lower()
    report["rate_words_in_body"] = [w for w in ("ratelimit", "rate limit", "backoff", "429") if w in rate_text]
    return report


def run_child(args: list[str], label: str, out: Path, timeout_s: int) -> dict:
    env = {"PYTHONPATH": str(ROOT / "src")}  # minimal env: no inherited variables, no secrets
    t0 = time.time()
    try:
        proc = subprocess.run(args, cwd=ROOT, env=env, capture_output=True, text=True, timeout=timeout_s)
        result = {"exit_code": proc.returncode, "stdout_tail": proc.stdout[-2000:], "stderr_tail": proc.stderr[-2000:]}
    except subprocess.TimeoutExpired as exc:
        result = {"exit_code": None, "error": f"timeout after {timeout_s}s", "stderr_tail": str(exc)[-500:]}
    result["seconds"] = round(time.time() - t0, 1)
    result["label"] = label
    return result


def step_latency(out: Path, quick: bool) -> dict:
    count = 30 if quick else 300
    out_dir = out / "latency"
    cmd = [sys.executable, str(ROOT / "tools" / "nobitex_latency_benchmark" / "bench.py"),
           "--symbol", "BTCIRT", "--count", str(count), "--delay", "1.0", "--out-dir", str(out_dir)]
    res = run_child(cmd, "latency", out, timeout_s=count * 2 + 120)
    summary = out_dir / "latency_summary.json"
    if summary.exists():
        res["summary"] = json.loads(summary.read_text(encoding="utf-8"))
    return res


def step_websocket(out: Path, quick: bool) -> dict:
    hours = (1 / 60) if quick else (10 / 60)
    out_dir = out / "ws"
    cmd = [sys.executable, str(ROOT / "tools" / "nobitex_ws_recorder" / "recorder.py"),
           "--channels", "public:orderbook-BTCIRT", "public:trades-BTCIRT",
           "--hours", f"{hours:.4f}", "--out-dir", str(out_dir)]
    res = run_child(cmd, "websocket", out, timeout_s=int(hours * 3600) + 180)
    files = sorted(out_dir.glob("*.jsonl")) if out_dir.exists() else []
    res["files"] = [{"name": f.name, "bytes": f.stat().st_size, "lines": sum(1 for _ in f.open("rb"))} for f in files]
    return res


def step_rest_recording(out: Path, quick: bool) -> dict:
    """REST snapshots of /v3/orderbook/all, the only format the journal reads (runbook step 2)."""
    polls = 12 if quick else 120  # one poll every 5 s: 12 per minute, well under the 60/min ceiling
    out_dir = out / "rest"
    cmd = [sys.executable, str(ROOT / "src" / "luna" / "recorder.py"),
           "--out-dir", str(out_dir), "--interval", "5", "--max-polls", str(polls)]
    res = run_child(cmd, "rest_recording", out, timeout_s=polls * 5 + 180)
    res["files"] = sorted(p.name for p in out_dir.glob("*")) if out_dir.exists() else []
    return res


def step_manifest_and_journal(out: Path) -> dict:
    ws_dir = out / "rest"
    res: dict = {}
    if not ws_dir.exists() or not any(ws_dir.rglob("*.jsonl")):
        return {"skipped": "no REST recording files"}
    code = ("from pathlib import Path; from luna.data_log import write_manifest; "
            f"write_manifest(Path({str(ws_dir)!r}), Path({str(out / 'manifest.json')!r}))")
    res["manifest"] = run_child([sys.executable, "-c", code], "manifest", out, timeout_s=300)
    for rec in sorted(ws_dir.rglob("*.jsonl"))[:1]:
        code = ("from pathlib import Path; from luna.journal import run_journal; "
                f"run_journal(Path({str(rec)!r}), Path({str(out / 'journal')!r}))")
        res["journal"] = run_child([sys.executable, "-c", code], "journal", out, timeout_s=900)
    return res


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--quick", action="store_true", help="short test run")
    args = ap.parse_args(argv)

    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out = ROOT / "probe_out" / stamp
    out.mkdir(parents=True, exist_ok=True)
    report: dict = {"schema": "luna.laptop_probe.v1", "started_utc": utc_now(), "quick": args.quick,
                    "paper_only": True, "credentials_used": False}

    report["environment"] = step_environment()
    if not report["environment"]["python_ok"] or not report["environment"]["repo_has_src"]:
        report["aborted"] = "need Python 3.12+ and the repository root (src/luna present)"
    else:
        report["options"] = step_options(out)
        report["latency"] = step_latency(out, args.quick)
        report["websocket"] = step_websocket(out, args.quick)
        report["rest_recording"] = step_rest_recording(out, args.quick)
        report["recording_checks"] = step_manifest_and_journal(out)

    report["finished_utc"] = utc_now()
    (out / "report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    zip_path = out.with_suffix(".zip")
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for f in out.rglob("*"):
            if f.is_file():
                zf.write(f, f.relative_to(out.parent))
    print(f"Done. Send this file: {zip_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
