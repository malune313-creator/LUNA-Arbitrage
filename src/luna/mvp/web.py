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
:root { --bg:#f7f7f5; --fg:#1d1d1b; --muted:#6b6b66; --card:#fff; --line:#dcdcd6; --ok:#2d6a2d; --warn:#9a5b00; --bad:#a1260d; --irt:#2456a6; --usdt:#1e7a6a; }
@media (prefers-color-scheme: dark) { :root:not([data-theme="light"]) { --bg:#161614; --fg:#ecebe6; --muted:#9c9c94; --card:#20201d; --line:#3a3a35; --ok:#7fd07f; --warn:#e0a54a; --bad:#ff8a73; --irt:#8fb4ff; --usdt:#7fd6c3; } }
:root[data-theme="dark"] { --bg:#161614; --fg:#ecebe6; --muted:#9c9c94; --card:#20201d; --line:#3a3a35; --ok:#7fd07f; --warn:#e0a54a; --bad:#ff8a73; --irt:#8fb4ff; --usdt:#7fd6c3; }
* { box-sizing:border-box; }
body { margin:0; background:var(--bg); color:var(--fg); font:14px/1.5 system-ui,sans-serif; }
main { max-width:1040px; margin:0 auto; padding:16px; min-width:0; }
h1 { font-size:20px; margin:4px 0; display:flex; gap:8px; align-items:center; flex-wrap:wrap; }
h2 { font-size:13px; margin:0 0 10px; color:var(--muted); font-weight:600; text-transform:uppercase; letter-spacing:.04em; }
.card { background:var(--card); border:1px solid var(--line); border-radius:8px; padding:12px 14px; margin:12px 0; min-width:0; }
.grid { display:grid; grid-template-columns:repeat(auto-fit,minmax(170px,1fr)); gap:12px; }
.kpi { font-size:19px; font-variant-numeric:tabular-nums; overflow-wrap:anywhere; }
.label { color:var(--muted); font-size:12px; }
.badge { display:inline-block; padding:1px 8px; border-radius:999px; border:1px solid var(--line); font-size:12px; white-space:nowrap; }
.ok { color:var(--ok); } .warn { color:var(--warn); } .bad { color:var(--bad); }
.irt { color:var(--irt); } .usdt { color:var(--usdt); }
.alerts { display:none; border-left:4px solid var(--bad); }
.alerts.on { display:block; }
.alerts li { margin:2px 0; }
ul { margin:0; padding-left:18px; }
.scroll { overflow-x:auto; max-width:100%; display:block; -webkit-overflow-scrolling:touch; }
table { width:100%; border-collapse:collapse; font-size:12.5px; font-variant-numeric:tabular-nums; }
th,td { text-align:left; padding:5px 6px; border-bottom:1px solid var(--line); vertical-align:top; }
td.num, th.num { text-align:right; white-space:nowrap; }
td.wrap { overflow-wrap:anywhere; min-width:140px; }
.note { color:var(--muted); font-size:12.5px; overflow-wrap:anywhere; }
.tabs button { font:inherit; font-size:12px; padding:3px 10px; margin-right:6px; border:1px solid var(--line); border-radius:6px; background:transparent; color:var(--fg); cursor:pointer; }
.tabs button[aria-pressed="true"] { background:var(--fg); color:var(--bg); }
svg { width:100%; height:150px; display:block; }
.legend span { margin-right:12px; font-size:12px; }
</style></head>
<body><main>
<h1>LUNA MVP <span class="badge">PAPER ONLY</span> <span id="fresh" class="badge">-</span></h1>
<p class="note" id="labels">Loading status…</p>

<section class="card alerts" id="alerts" aria-live="polite"><h2>Attention</h2><ul id="alertlist"></ul></section>

<section class="card"><h2>Health</h2>
  <div class="grid">
    <div><div class="label">Service</div><div class="kpi" id="status">-</div></div>
    <div><div class="label">Halt</div><div class="kpi" id="halt">-</div></div>
    <div><div class="label">Kill switch file</div><div class="kpi" id="kill">-</div></div>
    <div><div class="label">Feed failures in a row</div><div class="kpi" id="fails">-</div></div>
    <div><div class="label">Polls</div><div class="kpi" id="polls">-</div></div>
    <div><div class="label">Snapshots admitted</div><div class="kpi" id="snaps">-</div></div>
  </div>
  <p class="note" id="lasterr"></p>
</section>

<section class="card"><h2>Paper accounts</h2>
  <div class="grid">
    <div><div class="label irt">IRT (rial)</div><div class="kpi irt" id="bal_irt">-</div><div class="note" id="pnl_irt"></div><div class="note" id="lim_irt"></div></div>
    <div><div class="label usdt">USDT</div><div class="kpi usdt" id="bal_usdt">-</div><div class="note" id="pnl_usdt"></div><div class="note" id="lim_usdt"></div></div>
    <div><div class="label">Trades total</div><div class="kpi" id="trades_total">-</div><div class="note">last hour: <span id="trades_hour">-</span></div></div>
  </div>
  <p class="note" style="margin-top:10px">Paper figures only. The fee and market constraints are UNVERIFIED placeholders. Replay and paper trades are not profit evidence.</p>
</section>

<section class="card"><h2>Balance over time (paper)</h2>
  <div class="legend"><span class="irt">■ IRT</span><span class="usdt">■ USDT</span></div>
  <svg id="chart" viewBox="0 0 800 150" preserveAspectRatio="none" role="img" aria-label="Paper balance over time"></svg>
  <p class="note" id="chartnote"></p>
</section>

<section class="card"><h2>Decision reasons (since start)</h2>
  <div class="scroll"><table><thead><tr><th>Rule</th><th>Meaning</th><th class="num">Count</th></tr></thead><tbody id="rules"></tbody></table></div>
  <h2 style="margin-top:14px">Cool-down</h2>
  <p class="note">After a trade, its markets cannot be reused for LUNA_MARKET_COOLDOWN_SECONDS, even if the book changes. This limits how often the same markets trade, because the paper model does not track real depth over time.</p>
  <div class="scroll"><table><thead><tr><th>Market</th><th class="num">Time left</th></tr></thead><tbody id="cooldowns"></tbody></table></div>
</section>

<section class="card"><h2>Last snapshot</h2>
  <div class="grid">
    <div><div class="label">Markets / books</div><div class="kpi" id="mk">-</div></div>
    <div><div class="label">Routes found / allowed</div><div class="kpi" id="rt">-</div></div>
    <div><div class="label">Applied to ledger</div><div class="kpi" id="applied">-</div></div>
    <div><div class="label">Snapshot time (Tehran)</div><div class="kpi" id="snaptime">-</div></div>
  </div>
  <p class="note" id="ledgererr"></p>
  <h2 style="margin-top:14px">Gate rejections</h2>
  <div class="scroll"><table><thead><tr><th>Reason</th><th class="num">Markets</th></tr></thead><tbody id="gates"></tbody></table></div>
  <h2 style="margin-top:14px">Routes in this snapshot (first 50)</h2>
  <div class="scroll"><table><thead><tr><th>Route</th><th>Origin</th><th>Decision</th><th>Reason</th><th class="num">Net profit</th></tr></thead><tbody id="dec"></tbody></table></div>
</section>

<section class="card"><h2>Recent paper trades (last 200)</h2>
  <div class="tabs" role="group" aria-label="Filter by origin">
    <button type="button" data-f="ALL" aria-pressed="true">All</button>
    <button type="button" data-f="IRT" aria-pressed="false">IRT</button>
    <button type="button" data-f="USDT" aria-pressed="false">USDT</button>
  </div>
  <div class="scroll" style="margin-top:8px"><table><thead><tr><th>Time (Tehran)</th><th>Origin</th><th class="num">Amount</th><th class="num">Net profit</th><th class="num">Balance after</th><th>Route</th></tr></thead><tbody id="tr"></tbody></table></div>
</section>

<p class="note">Read-only view. No keys, no orders. Fee and constraints are UNVERIFIED placeholders.</p>
</main>
<script>
(function () {
  "use strict";
  var MEANING = {
    ALLOWED: "Passed all controls and was applied to the paper ledger",
    UNCHANGED_BOOK: "Books unchanged since this route was last applied (not booked twice)",
    DEPTH_CONSUMED: "A market is already used by an applied route until its book changes",
    MARKET_COOLDOWN: "A market was traded recently; cooldown not yet over",
    KILL_SWITCH: "Kill switch file is present; trading blocked",
    HALTED: "A halt is active; trading blocked until an operator resets it",
    DAILY_LOSS_LIMIT: "Daily loss limit for this origin reached; halted",
    DAILY_LOSS_UNKNOWN: "Daily P&L unavailable; blocked (fail closed)",
    CYCLE_LOSS_LIMIT: "Loss of this cycle exceeds the per-cycle limit",
    CONSECUTIVE_FAILURES: "Too many consecutive feed failures; halted",
    UNPROFITABLE: "Not profitable after fees at this snapshot",
    MISSING_BOOK: "A leg has no valid book in this snapshot",
    DAILY_LOSS_PLANNED: "Losses already planned in this snapshot would reach the daily limit",
    STALE_AT_DECISION: "Books were older than the age limit when the decision was made",
    NEGATIVE_NET_PROFIT: "No size is profitable after fees (price product not above 1)",
    CROSS_RATE_UNCONFIRMED: "Cross-rate could not be confirmed for a market (gate)"
  };
  var TOKEN = new URLSearchParams(location.search).get("token");
  var FILTER = "ALL";
  var LAST = { trades: [] };
  function el(id) { return document.getElementById(id); }
  function txt(id, v, cls) { var n = el(id); n.textContent = v == null ? "-" : String(v); n.className = (n.className.split(" ").filter(function(c){return c==="kpi"||c==="badge"||c==="label"||c==="irt"||c==="usdt";}).join(" ") + " " + (cls || "")).trim(); }
  function note(id, v) { el(id).textContent = v == null ? "" : String(v); }
  // Times are shown in Iran time (Asia/Tehran, UTC+03:30; no DST since 2022).
  function tehran(ms) {
    try {
      var parts = {};
      new Intl.DateTimeFormat("en-GB", { timeZone: "Asia/Tehran", year: "numeric", month: "2-digit", day: "2-digit",
        hour: "2-digit", minute: "2-digit", second: "2-digit", hourCycle: "h23" })
        .formatToParts(new Date(Number(ms))).forEach(function (x) { parts[x.type] = x.value; });
      return parts.year + "-" + parts.month + "-" + parts.day + " " + parts.hour + ":" + parts.minute + ":" + parts.second;
    } catch (e) { return "-"; }
  }
  function num(v) { return v == null ? "" : String(v); }
  // Display only: values stay Decimal strings in the status; this just formats them for reading.
  function amt(v, dp) {
    if (v == null || v === "") return "-";
    var n = Number(v); if (!isFinite(n)) return String(v);
    return n.toLocaleString("en-US", { minimumFractionDigits: dp, maximumFractionDigits: dp });
  }
  function cell(text, cls) { var td = document.createElement("td"); if (cls) td.className = cls; td.textContent = text == null ? "" : String(text); return td; }
  function row(cells) { var tr = document.createElement("tr"); cells.forEach(function (c) { tr.appendChild(c); }); return tr; }
  function withToken(url) { return TOKEN ? url + (url.indexOf("?") < 0 ? "?" : "&") + "token=" + encodeURIComponent(TOKEN) : url; }
  function getJSON(url) {
    return fetch(withToken(url), { cache: "no-store", credentials: "omit" }).then(function (r) {
      if (!r.ok) throw new Error("HTTP " + r.status); return r.json();
    });
  }
  function alerts(s, ageS) {
    var list = [];
    if (s.halt_reason) list.push("Halted: " + s.halt_reason);
    if (s.kill_switch) list.push("Kill switch file is present; no trades");
    if (s.last_error) list.push("Feed error: " + s.last_error);
    if (s.consecutive_failures) list.push("Feed failures in a row: " + s.consecutive_failures);
    if (s.last_snapshot && s.last_snapshot.ledger_error) list.push("Ledger rejected a plan (nothing applied): " + s.last_snapshot.ledger_error);
    if (ageS != null && ageS > 60) list.push("Status is " + Math.round(ageS) + " s old: the service may be asleep or stopped");
    var ul = el("alertlist"); ul.textContent = "";
    list.forEach(function (t) { var li = document.createElement("li"); li.textContent = t; ul.appendChild(li); });
    el("alerts").className = "card alerts" + (list.length ? " on" : "");
  }
  function renderStatus(s) {
    var lab = s.labels || {};
    note("labels", Object.keys(lab).map(function (k) { return k + ": " + lab[k]; }).join("  |  "));
    var age = s.generated_ms ? (Date.now() - Number(s.generated_ms)) / 1000 : null;
    var fresh = el("fresh");
    if (age == null) { fresh.textContent = "no data"; fresh.className = "badge warn"; }
    else { fresh.textContent = "updated " + Math.max(0, Math.round(age)) + " s ago"; fresh.className = "badge " + (age > 60 ? "bad" : "ok"); }
    txt("status", s.status, s.status === "running" ? "ok" : "warn");
    txt("halt", s.halt_reason ? "HALTED" : "none", s.halt_reason ? "bad" : "ok");
    txt("kill", s.kill_switch ? "ON" : "off", s.kill_switch ? "bad" : "ok");
    txt("fails", s.consecutive_failures || 0, s.consecutive_failures ? "warn" : "");
    txt("polls", s.polls); txt("snaps", s.snapshots_admitted);
    note("lasterr", s.last_error ? "Last feed error: " + s.last_error : "");
    var b = s.balances || {}, r = s.realized || {}, lim = s.daily_loss_remaining || {};
    txt("bal_irt", amt(b.IRT, 0)); txt("bal_usdt", amt(b.USDT, 4));
    note("pnl_irt", "realized: " + amt(r.IRT, 0)); note("pnl_usdt", "realized: " + amt(r.USDT, 6));
    note("lim_irt", "daily loss room: " + amt(lim.IRT, 0)); note("lim_usdt", "daily loss room: " + amt(lim.USDT, 4));
    txt("trades_total", s.trades_total);
    txt("trades_hour", s.trades_last_hour == null ? "-" : s.trades_last_hour);
    var cd = el("cooldowns"); cd.textContent = "";
    (s.cooldowns || []).forEach(function (c) { cd.appendChild(row([cell(c.market), cell(c.seconds_left + " s", "num")])); });
    if (!cd.childNodes.length) cd.appendChild(row([cell("no market is cooling down")]));
    var rules = s.rule_totals || {};
    var tb = el("rules"); tb.textContent = "";
    Object.keys(rules).sort(function (a, c) { return rules[c] - rules[a]; }).forEach(function (k) {
      tb.appendChild(row([cell(k), cell(MEANING[k] || "(not described)", "wrap"), cell(rules[k], "num")]));
    });
    if (!tb.childNodes.length) tb.appendChild(row([cell("no decisions yet")]));
    var snap = s.last_snapshot || {};
    txt("mk", (snap.markets == null ? "-" : snap.markets) + " / " + (snap.books == null ? "-" : snap.books));
    txt("rt", (snap.routes_found == null ? "-" : snap.routes_found) + " / " + (snap.routes_allowed == null ? "-" : snap.routes_allowed));
    txt("applied", snap.applied == null ? "-" : (snap.applied ? "yes" : "no"), snap.applied ? "ok" : "");
    txt("snaptime", snap.received_ms ? tehran(snap.received_ms) : "-");
    note("ledgererr", snap.ledger_error ? "Ledger rejected the plan: " + snap.ledger_error : "");
    var gt = el("gates"); gt.textContent = "";
    Object.keys(snap.gate_rejections || {}).forEach(function (k) { gt.appendChild(row([cell(k, "wrap"), cell(snap.gate_rejections[k], "num")])); });
    if (!gt.childNodes.length) gt.appendChild(row([cell("none in this snapshot")]));
    var dec = el("dec"); dec.textContent = "";
    (snap.decisions || []).forEach(function (d) {
      dec.appendChild(row([cell(d.route_id, "wrap"), cell(d.origin), cell(d.allowed ? "ALLOWED" : d.rule, d.allowed ? "ok" : "warn"), cell(d.reason, "wrap"), cell(d.net_profit, "num")]));
    });
    if (!dec.childNodes.length) dec.appendChild(row([cell("no routes in the last snapshot")]));
    alerts(s, age);
  }
  function renderTrades() {
    var tb = el("tr"); tb.textContent = "";
    var list = (LAST.trades || []).filter(function (t) { return FILTER === "ALL" || t.origin === FILTER; }).slice().reverse();
    list.forEach(function (t) {
      tb.appendChild(row([cell(tehran(t.ts)), cell(t.origin, t.origin === "IRT" ? "irt" : "usdt"), cell(t.amount, "num"), cell(t.net_profit, "num"), cell(t.balance_after, "num"), cell(t.route_id, "wrap")]));
    });
    if (!tb.childNodes.length) tb.appendChild(row([cell("no paper trades for this filter yet")]));
    renderChart(LAST.trades || []);
  }
  function renderChart(trades) {
    var svg = el("chart");
    var W = 800, H = 150, P = 6;
    var byOrigin = { IRT: [], USDT: [] };
    trades.forEach(function (t) { if (byOrigin[t.origin]) byOrigin[t.origin].push([Number(t.ts), Number(t.balance_after)]); });
    var colors = { IRT: "var(--irt)", USDT: "var(--usdt)" };
    var notes = [], parts = [];
    Object.keys(byOrigin).forEach(function (o) {
      var pts = byOrigin[o];
      if (pts.length < 2) { notes.push(o + ": not enough trades to plot"); return; }
      var ys = pts.map(function (p) { return p[1]; });
      var lo = Math.min.apply(null, ys), hi = Math.max.apply(null, ys);
      var span = hi - lo || 1;
      var t0 = pts[0][0], t1 = pts[pts.length - 1][0], tspan = t1 - t0 || 1;
      var d = pts.map(function (p, i) {
        var x = P + (p[0] - t0) / tspan * (W - 2 * P);
        var y = H - P - (p[1] - lo) / span * (H - 2 * P);
        return (i ? "L" : "M") + x.toFixed(1) + "," + y.toFixed(1);
      }).join(" ");
      parts.push('<path d="' + d + '" fill="none" stroke="' + colors[o] + '" stroke-width="2" vector-effect="non-scaling-stroke"></path>');
      notes.push(o + ": " + lo.toFixed(o === "IRT" ? 0 : 4) + " to " + hi.toFixed(o === "IRT" ? 0 : 4));
    });
    svg.innerHTML = parts.join("");
    note("chartnote", notes.join("   |   ") || "No paper trades yet.");
  }
  function tick() {
    getJSON("/api/status").then(renderStatus).catch(function (e) { note("labels", "Status unavailable: " + e.message); });
    getJSON("/api/trades").then(function (d) { LAST = d; renderTrades(); }).catch(function () {});
  }
  document.querySelectorAll(".tabs button").forEach(function (btn) {
    btn.addEventListener("click", function () {
      FILTER = btn.getAttribute("data-f");
      document.querySelectorAll(".tabs button").forEach(function (b) { b.setAttribute("aria-pressed", b === btn ? "true" : "false"); });
      renderTrades();
    });
  });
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
