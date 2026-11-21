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

PAGE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>LUNA MVP (paper)</title>
<style>
:root { --bg:#f7f7f5; --fg:#1d1d1b; --muted:#6b6b66; --card:#fff; --line:#dcdcd6; --warn:#9a5b00; --bad:#a1260d; }
@media (prefers-color-scheme: dark) { :root:not([data-theme="light"]) { --bg:#161614; --fg:#ecebe6; --muted:#9c9c94; --card:#20201d; --line:#3a3a35; --warn:#e0a54a; --bad:#ff8a73; } }
:root[data-theme="dark"] { --bg:#161614; --fg:#ecebe6; --muted:#9c9c94; --card:#20201d; --line:#3a3a35; --warn:#e0a54a; --bad:#ff8a73; }
body { margin:0; background:var(--bg); color:var(--fg); font:15px/1.5 system-ui,sans-serif; }
main { max-width:960px; margin:0 auto; padding:16px; }
h1 { font-size:20px; margin:8px 0; }
h2 { font-size:15px; margin:0 0 8px; color:var(--muted); font-weight:600; }
.card { background:var(--card); border:1px solid var(--line); border-radius:8px; padding:12px 14px; margin:12px 0; }
.grid { display:grid; grid-template-columns:repeat(auto-fit,minmax(180px,1fr)); gap:12px; }
.big { font-size:20px; font-variant-numeric:tabular-nums; }
table { width:100%; border-collapse:collapse; font-size:13px; font-variant-numeric:tabular-nums; }
th,td { text-align:left; padding:4px 6px; border-bottom:1px solid var(--line); }
td.num, th.num { text-align:right; }
.badge { display:inline-block; padding:1px 8px; border-radius:999px; border:1px solid var(--line); font-size:12px; }
.warn { color:var(--warn); } .bad { color:var(--bad); }
.note { color:var(--muted); font-size:13px; }
.scroll { display:block; width:100%; max-width:100%; min-width:0; overflow-x:auto; -webkit-overflow-scrolling:touch; }
main, .card { min-width:0; max-width:100%; box-sizing:border-box; }
.note, .big { overflow-wrap:anywhere; }
</style></head>
<body><main>
<h1>LUNA MVP <span id="mode" class="badge">PAPER ONLY</span></h1>
<p class="note" id="labels">Loading status…</p>
<section class="card"><h2>State</h2>
  <div class="grid">
    <div><div class="note">Status</div><div class="big" id="status">-</div></div>
    <div><div class="note">Halt</div><div class="big" id="halt">-</div></div>
    <div><div class="note">Kill switch file</div><div class="big" id="kill">-</div></div>
    <div><div class="note">Feed failures in a row</div><div class="big" id="fails">-</div></div>
  </div>
  <p class="note" id="lasterr"></p>
</section>
<section class="card"><h2>Paper balances and realized PnL (paper, not a profit claim)</h2>
  <div class="grid">
    <div><div class="note">IRT (rial)</div><div class="big" id="bal_irt">-</div><div class="note" id="pnl_irt"></div></div>
    <div><div class="note">USDT</div><div class="big" id="bal_usdt">-</div><div class="note" id="pnl_usdt"></div></div>
    <div><div class="note">Trades total</div><div class="big" id="trades_total">-</div></div>
  </div>
</section>
<section class="card"><h2>Last snapshot</h2>
  <div class="grid">
    <div><div class="note">Markets / books</div><div class="big" id="mk">-</div></div>
    <div><div class="note">Routes found / allowed</div><div class="big" id="rt">-</div></div>
    <div><div class="note">Applied to ledger</div><div class="big" id="applied">-</div></div>
  </div>
  <p class="note" id="ledgererr"></p>
  <h2 style="margin-top:12px">Decisions (first 50)</h2>
  <div class="scroll"><table><thead><tr><th>Route</th><th>Origin</th><th>Allowed</th><th>Rule</th><th>Reason</th><th class="num">Net profit</th></tr></thead><tbody id="dec"></tbody></table></div>
  <h2 style="margin-top:12px">Gate rejections</h2><p class="note" id="gates">-</p>
</section>
<section class="card"><h2>Recent trades (paper ledger, last 200)</h2>
  <div class="scroll"><table><thead><tr><th>Time (UTC)</th><th>Origin</th><th class="num">Amount</th><th class="num">Net profit</th><th class="num">Balance after</th><th>Route</th></tr></thead><tbody id="tr"></tbody></table></div>
</section>
<p class="note">Read-only view. Fee and market constraints are UNVERIFIED placeholders. Evidence is one 5.5-minute recording; no profit is claimed.</p>
</main>
<script>
(function () {
  "use strict";
  function el(id) { return document.getElementById(id); }
  function set(id, text, cls) { var n = el(id); n.textContent = text == null ? "-" : String(text); n.className = "big " + (cls || ""); }
  function note(id, text) { el(id).textContent = text == null ? "" : String(text); }
  function utc(ms) { try { return new Date(Number(ms)).toISOString().replace("T", " ").slice(0, 19); } catch (e) { return "-"; } }
  function cell(text, num) { var td = document.createElement("td"); if (num) td.className = "num"; td.textContent = text == null ? "" : String(text); return td; }
  function row(cells) { var tr = document.createElement("tr"); cells.forEach(function (c) { tr.appendChild(c); }); return tr; }
  function render(s) {
    var lab = s.labels || {};
    note("labels", Object.keys(lab).map(function (k) { return k + ": " + lab[k]; }).join("  |  "));
    set("status", s.status, s.status === "running" ? "" : "warn");
    set("halt", s.halt_reason ? "HALTED: " + s.halt_reason : "none", s.halt_reason ? "bad" : "");
    set("kill", s.kill_switch ? "ON (trading blocked)" : "off", s.kill_switch ? "bad" : "");
    set("fails", s.consecutive_failures || 0);
    note("lasterr", s.last_error ? "Last feed error: " + s.last_error : "");
    var b = s.balances || {}, r = s.realized || {};
    set("bal_irt", b.IRT); set("bal_usdt", b.USDT);
    note("pnl_irt", "realized: " + (r.IRT == null ? "-" : r.IRT)); note("pnl_usdt", "realized: " + (r.USDT == null ? "-" : r.USDT));
    set("trades_total", s.trades_total);
    var snap = s.last_snapshot || {};
    set("mk", (snap.markets == null ? "-" : snap.markets) + " / " + (snap.books == null ? "-" : snap.books));
    set("rt", (snap.routes_found == null ? "-" : snap.routes_found) + " / " + (snap.routes_allowed == null ? "-" : snap.routes_allowed));
    set("applied", snap.applied == null ? "-" : (snap.applied ? "yes" : "no"));
    note("ledgererr", snap.ledger_error ? "Ledger rejected the plan (nothing applied): " + snap.ledger_error : "");
    note("gates", JSON.stringify(snap.gate_rejections || {}));
    var dec = el("dec"); dec.textContent = "";
    (snap.decisions || []).forEach(function (d) {
      dec.appendChild(row([cell(d.route_id), cell(d.origin), cell(d.allowed ? "yes" : "no"), cell(d.rule), cell(d.reason), cell(d.net_profit, true)]));
    });
    if (!dec.childNodes.length) dec.appendChild(row([cell("no routes in the last snapshot")]));
  }
  function renderTrades(list) {
    var tb = el("tr"); tb.textContent = "";
    (list || []).slice().reverse().forEach(function (t) {
      tb.appendChild(row([cell(utc(t.ts)), cell(t.origin), cell(t.amount, true), cell(t.net_profit, true), cell(t.balance_after, true), cell(t.route_id)]));
    });
    if (!tb.childNodes.length) tb.appendChild(row([cell("no paper trades yet")]));
  }
  var TOKEN = new URLSearchParams(location.search).get("token");
  function withToken(url) { return TOKEN ? url + (url.indexOf("?") < 0 ? "?" : "&") + "token=" + encodeURIComponent(TOKEN) : url; }
  function getJSON(url) {
    return fetch(withToken(url), { cache: "no-store", credentials: "omit" }).then(function (r) {
      if (!r.ok) throw new Error("HTTP " + r.status); return r.json();
    });
  }
  function tick() {
    getJSON("/api/status").then(render).catch(function (e) { note("labels", "Status unavailable: " + e.message); });
    getJSON("/api/trades").then(function (d) { renderTrades(d.trades); }).catch(function () {});
  }
  tick(); setInterval(tick, 5000);
})();
</script></body></html>
"""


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
