"""Read-only dashboard: GET / and GET /api/status, /api/trades. Every other method is refused (405).

Binds 127.0.0.1 by default; reach it from a laptop with an SSH tunnel. No credentials, no writes.
Page text is inserted with textContent only.
"""
from __future__ import annotations

import json
import secrets
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from luna.mvp.config import MvpConfig

SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "Cache-Control": "no-store",
    "Referrer-Policy": "no-referrer",
    "Content-Security-Policy": "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'",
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
            """Open when no token is configured; otherwise the ?token= query value must match."""
            token = cfg.dashboard_token
            if not token:
                return True
            given = parse_qs(urlparse(self.path).query).get("token", [""])[0]
            return secrets.compare_digest(given.encode("utf-8"), token.encode("utf-8"))

        def _challenge(self) -> None:
            self._send(401, b"unauthorized", "text/plain; charset=utf-8")

        def do_GET(self) -> None:  # noqa: N802
            path = urlparse(self.path).path
            if path == "/healthz":
                self._send(200, b"ok", "text/plain; charset=utf-8")
                return
            if not self._authorized():
                self._challenge()
                return
            if path == "/":
                self._send(200, PAGE.encode("utf-8"), "text/html; charset=utf-8")
            elif path == "/api/status":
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
            if not self._authorized():
                self._challenge()
                return
            self._send(405, b"read-only dashboard", "text/plain; charset=utf-8")

        do_POST = do_PUT = do_PATCH = do_DELETE = do_OPTIONS = _refuse  # noqa: N815

        def log_message(self, fmt, *args):  # quiet by default; systemd journal gets errors only
            return

    return Handler


def _read_json(path: Path, default: dict) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return dict(default)


def make_server(cfg: MvpConfig) -> ThreadingHTTPServer:
    return ThreadingHTTPServer((cfg.dashboard_host, cfg.dashboard_port), make_handler(cfg))
