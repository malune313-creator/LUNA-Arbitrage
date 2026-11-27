"""Read-only dashboard API with separate liveness and data-readiness probes.

The HTML shell is public and contains no private data. Status and ledger APIs require
a bearer token. No write, account, or exchange-order endpoints are exposed.
"""
from __future__ import annotations

import json
import secrets
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

from luna.mvp.config import MvpConfig

SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Cache-Control": "no-store",
    "Referrer-Policy": "no-referrer",
    "Content-Security-Policy": "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; frame-ancestors 'none'",
}

PLACEHOLDER = {"status": "no-data", "labels": {"mode": "PAPER ONLY"}, "note": "service has not written status yet"}

from luna.mvp.dashboard_page import PAGE  # noqa: E402  (page lives in its own module)


def make_handler(cfg: MvpConfig):
    class Handler(BaseHTTPRequestHandler):
        server_version = "LUNA-MVP-Dashboard"
        sys_version = ""

        def _send(self, code: int, body: bytes, ctype: str) -> None:
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            for k, v in SECURITY_HEADERS.items():
                self.send_header(k, v)
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(body)

        def _json(self, doc: dict, code: int = 200) -> None:
            self._send(code, json.dumps(doc, ensure_ascii=False, default=str).encode("utf-8"),
                       "application/json; charset=utf-8")

        def _authorized(self) -> bool:
            """Authenticate data APIs with a header; never accept credentials in API query strings."""
            token = cfg.dashboard_token
            if not token:
                return True
            authorization = self.headers.get("Authorization", "")
            given = authorization[7:].strip() if authorization.lower().startswith("bearer ") else ""
            if not given:
                given = self.headers.get("X-LUNA-Token", "")
            return secrets.compare_digest(given.encode("utf-8"), token.encode("utf-8"))

        def _challenge(self) -> None:
            self._send(401, b"unauthorized", "text/plain; charset=utf-8")

        def _ready(self) -> tuple[bool, str]:
            """Data-plane readiness; independent of the always-available process liveness probe."""
            status = _read_json(cfg.status_path, {})
            if not status:
                return False, "status unavailable"
            if status.get("status") != "running":
                return False, "service status is not running"
            now_ms = int(time.time() * 1000)
            max_age_ms = max(30_000, int(float(cfg.poll_seconds) * 4_000))
            try:
                generated_ms = int(status.get("generated_ms") or 0)
                received_ms = int((status.get("last_snapshot") or {}).get("received_ms") or 0)
            except (TypeError, ValueError):
                return False, "invalid status timestamps"
            if not generated_ms or not received_ms:
                return False, "no complete market snapshot yet"
            generated_age = now_ms - generated_ms
            received_age = now_ms - received_ms
            if generated_age < 0 or generated_age > max_age_ms:
                return False, "status heartbeat is stale"
            if received_age < 0 or received_age > max_age_ms:
                return False, "market snapshot is stale"
            return True, "ready"

        def do_GET(self) -> None:  # noqa: N802
            path = urlparse(self.path).path
            if path == "/healthz":
                self._send(200, b"ok", "text/plain; charset=utf-8")
                return
            if path == "/readyz":
                ready, reason = self._ready()
                self._send(200 if ready else 503, reason.encode("utf-8"), "text/plain; charset=utf-8")
                return
            # The page is a static shell. Sensitive status and ledger data remain protected below.
            if path == "/":
                self._send(200, PAGE.encode("utf-8"), "text/html; charset=utf-8")
                return
            if path in ("/api/status", "/api/trades") and not self._authorized():
                self._challenge()
                return
            if path == "/api/status":
                self._json(_read_json(cfg.status_path, PLACEHOLDER))
            elif path == "/api/trades":
                ledger = _read_json(cfg.ledger_path, {"trades": []})
                trades = ledger.get("trades", [])[-200:]
                self._json({"paper_only": True, "trades": trades})
            else:
                self._send(404, b"not found", "text/plain; charset=utf-8")

        def do_HEAD(self) -> None:  # noqa: N802
            self.do_GET()

        def _refuse(self) -> None:
            self._send(405, b"read-only dashboard", "text/plain; charset=utf-8")

        do_POST = do_PUT = do_PATCH = do_DELETE = do_OPTIONS = _refuse  # noqa: N815

        def log_message(self, fmt, *args):
            return

    return Handler


def _read_json(path: Path, default: dict) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return dict(default)


def make_server(cfg: MvpConfig) -> ThreadingHTTPServer:
    return ThreadingHTTPServer((cfg.dashboard_host, cfg.dashboard_port), make_handler(cfg))
