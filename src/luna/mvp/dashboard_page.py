"""Read-only dashboard page. Served by luna.mvp.web at GET /.

Rules for this page: no external resources, no innerHTML, every value written with textContent,
SVG built with DOM APIs. The server sends it under a Content-Security-Policy that allows only inline
script and style. Status fields are read from /api/status; nothing here sends a write.
"""

PAGE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>LUNA paper dashboard</title>
<style>
:root {
  --bg:#f3f4f8; --surface:#ffffff; --surface-2:#f5f6fa; --fg:#12141a; --muted:#646b78; --line:#e3e7ef;
  --ok:#0f7a3c; --warn:#8f5a0a; --bad:#c0271d; --irt:#2456d6; --usdt:#0b7c72; --accent:#5b5bd6;
  --radius:14px; --shadow:0 1px 2px rgba(16,24,40,.05), 0 10px 28px -14px rgba(16,24,40,.16);
  --mono:ui-monospace, SFMono-Regular, Menlo, Consolas, "Liberation Mono", monospace;
  --glow:radial-gradient(900px 420px at 0% -10%, rgba(91,91,214,.12), transparent 60%);
}
@media (prefers-color-scheme: dark) {
  :root:not([data-theme="light"]) {
    --bg:#0c0e13; --surface:#151921; --surface-2:#1b202a; --fg:#e9ecf2; --muted:#98a0ae; --line:#262c38;
    --ok:#4ade80; --warn:#fbbf24; --bad:#fb7185; --irt:#8fb0ff; --usdt:#5eead4; --accent:#8b8bff;
    --shadow:none; --glow:radial-gradient(900px 420px at 0% -10%, rgba(139,139,255,.10), transparent 60%);
  }
}
:root[data-theme="dark"] {
  --bg:#0c0e13; --surface:#151921; --surface-2:#1b202a; --fg:#e9ecf2; --muted:#98a0ae; --line:#262c38;
  --ok:#4ade80; --warn:#fbbf24; --bad:#fb7185; --irt:#8fb0ff; --usdt:#5eead4; --accent:#8b8bff;
  --shadow:none; --glow:radial-gradient(900px 420px at 0% -10%, rgba(139,139,255,.10), transparent 60%);
}
* { box-sizing:border-box; }
html, body { background:var(--bg); }
body { margin:0; color:var(--fg); min-height:100vh; background:var(--glow), var(--bg);
  font:14px/1.55 system-ui, -apple-system, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
  -webkit-font-smoothing:antialiased; }
main { max-width:1140px; margin:0 auto; padding:24px 18px 48px; min-width:0; }

header.top { display:flex; flex-wrap:wrap; gap:14px; align-items:center; justify-content:space-between; margin-bottom:18px; }
.brand { display:flex; align-items:center; gap:12px; }
.mark { display:inline-grid; place-items:center; width:38px; height:38px; border-radius:11px; font-weight:800; font-size:18px;
  color:#fff; background:linear-gradient(135deg, var(--accent), var(--irt)); box-shadow:0 6px 18px -8px var(--accent); }
h1 { font-size:20px; margin:0; font-weight:700; letter-spacing:-.015em; }
h2 { font-size:11px; margin:0 0 14px; color:var(--muted); font-weight:700; text-transform:uppercase; letter-spacing:.09em; }
h3 { font-size:12px; margin:22px 0 10px; color:var(--muted); font-weight:700; text-transform:uppercase; letter-spacing:.07em; }
.sub { color:var(--muted); font-size:13px; margin:4px 0 0; overflow-wrap:anywhere; }
.badges { display:flex; flex-wrap:wrap; gap:8px; }
.badge { display:inline-flex; align-items:center; gap:6px; padding:3px 11px; border-radius:999px; border:1px solid var(--line);
  background:var(--surface); font-size:12px; font-weight:650; white-space:nowrap; }
.badge::before { content:""; width:6px; height:6px; border-radius:50%; background:currentColor; opacity:.9; }
.badge.ok, .badge.bad, .badge.warn { border-color:transparent; }

.card { position:relative; background:var(--surface); border:1px solid var(--line); border-radius:var(--radius);
  box-shadow:var(--shadow); padding:18px 20px; margin:16px 0; min-width:0; animation:rise .45s ease both; }
@keyframes rise { from { opacity:0; transform:translateY(6px); } to { opacity:1; transform:none; } }

.grid { display:grid; grid-template-columns:repeat(auto-fit, minmax(160px, 1fr)); gap:10px; }
.grid > div { background:var(--surface-2); border:1px solid var(--line); border-radius:11px; padding:12px 14px; min-width:0; }
.two { display:grid; grid-template-columns:repeat(auto-fit, minmax(320px, 1fr)); gap:14px; }
.kpi-label { color:var(--muted); font-size:12px; font-weight:600; margin-bottom:4px; }
.kpi { font-size:19px; font-weight:700; font-variant-numeric:tabular-nums; letter-spacing:-.01em; overflow-wrap:anywhere; }
.kpi-note { color:var(--muted); font-size:12px; overflow-wrap:anywhere; margin-top:4px; }
.ok { color:var(--ok); } .warn { color:var(--warn); } .bad { color:var(--bad); }
.irt { color:var(--irt); } .usdt { color:var(--usdt); }

.banner { display:none; border:1px solid color-mix(in srgb, var(--bad) 40%, var(--line)); background:var(--surface);
  box-shadow:inset 4px 0 0 var(--bad), var(--shadow); }
.banner.on { display:block; }
.banner ul { margin:0; padding-left:18px; }
.banner li { margin:3px 0; }

.exec { overflow:hidden; padding:20px 22px; box-shadow:inset 4px 0 0 var(--warn), var(--shadow); }
.exec.ok-state { box-shadow:inset 4px 0 0 var(--ok), var(--shadow); }
.exec .title { display:flex; gap:12px; align-items:center; flex-wrap:wrap; margin-bottom:8px; }
.exec p { margin:0; color:var(--muted); overflow-wrap:anywhere; font-size:14px; }

table { width:100%; border-collapse:separate; border-spacing:0; font-size:13px; font-variant-numeric:tabular-nums; }
th, td { text-align:left; padding:9px 10px; border-bottom:1px solid var(--line); vertical-align:top; }
tbody tr:hover td { background:var(--surface-2); }
thead th { color:var(--muted); font-weight:700; font-size:11px; text-transform:uppercase; letter-spacing:.07em;
  background:var(--surface); position:sticky; top:0; z-index:1; }
th.num, td.num { text-align:right; white-space:nowrap; font-family:var(--mono); font-size:12.5px; }
td.wrap { overflow-wrap:anywhere; min-width:150px; }
td.time { font-family:var(--mono); font-size:12.5px; white-space:nowrap; color:var(--muted); }
.scroll { overflow-x:auto; max-width:100%; -webkit-overflow-scrolling:touch; border:1px solid var(--line); border-radius:11px; }
.empty td { color:var(--muted); font-style:italic; }

.tabs { display:inline-flex; gap:2px; padding:3px; background:var(--surface-2); border:1px solid var(--line); border-radius:10px; flex-wrap:wrap; }
.tabs button { font:inherit; font-size:12px; font-weight:650; padding:5px 13px; border:0; border-radius:7px;
  background:transparent; color:var(--muted); cursor:pointer; transition:background .15s, color .15s; }
.tabs button[aria-pressed="true"] { background:var(--surface); color:var(--fg); box-shadow:var(--shadow); }
button:focus-visible { outline:2px solid var(--accent); outline-offset:2px; }

.charts { display:grid; grid-template-columns:repeat(auto-fit, minmax(300px, 1fr)); gap:14px; }
.chart-box { background:var(--surface-2); border:1px solid var(--line); border-radius:11px; padding:12px 14px; }
.chart-box canvas { width:100%; height:132px; display:block; border-radius:8px; }
.chart-box .kpi-note { margin-top:8px; }
.section-head { display:flex; justify-content:space-between; align-items:center; gap:12px; flex-wrap:wrap; margin-bottom:12px; }
.section-head h2 { margin:0; }

footer { margin-top:28px; color:var(--muted); font-size:12px; line-height:1.7; border-top:1px solid var(--line); padding-top:14px; }
@media (max-width:560px) {
  main { padding:16px 12px 36px; } .kpi { font-size:17px; } .hide-sm { display:none; }
  td.time { white-space:nowrap; } .card { padding:16px 14px; } .mark { width:34px; height:34px; }
}
@media (prefers-reduced-motion: reduce) { *, *::before { animation:none !important; transition:none !important; } }
</style></head>
<body><main>

<header class="top">
  <div>
    <div class="brand"><span class="mark" aria-hidden="true">L</span><h1>LUNA paper dashboard</h1></div>
    <p class="sub" id="labels">Loading status…</p>
  </div>
  <div class="badges" aria-live="polite">
    <span class="badge">PAPER ONLY</span>
    <span class="badge" id="fresh">-</span>
  </div>
</header>

<section class="card banner" id="alerts" role="alert" aria-live="assertive">
  <h2>Attention</h2>
  <ul id="alertlist"></ul>
</section>

<section class="card exec" id="execCard" aria-labelledby="execTitle">
  <div class="title">
    <h2 id="execTitle" style="margin:0">Execution</h2>
    <span class="badge" id="execBadge">-</span>
  </div>
  <p id="execReason">Waiting for status.</p>
</section>

<section class="card" aria-labelledby="healthTitle">
  <h2 id="healthTitle">Service</h2>
  <div class="grid">
    <div><div class="kpi-label">Status</div><div class="kpi" id="status">-</div></div>
    <div><div class="kpi-label">Halt</div><div class="kpi" id="halt">-</div></div>
    <div><div class="kpi-label">Kill switch file</div><div class="kpi" id="kill">-</div></div>
    <div><div class="kpi-label">Feed failures in a row</div><div class="kpi" id="fails">-</div></div>
    <div><div class="kpi-label">Polls</div><div class="kpi" id="polls">-</div></div>
    <div><div class="kpi-label">Snapshots admitted</div><div class="kpi" id="snaps">-</div></div>
  </div>
  <p class="kpi-note" id="lasterr"></p>
</section>

<section class="card" aria-labelledby="feedTitle">
  <h2 id="feedTitle">Market feed</h2>
  <div class="grid">
    <div><div class="kpi-label">Mode (configured)</div><div class="kpi" id="feedMode">-</div></div>
    <div><div class="kpi-label">Source in use</div><div class="kpi" id="feedSource">-</div></div>
    <div><div class="kpi-label">WebSocket</div><div class="kpi" id="feedWs">-</div></div>
    <div><div class="kpi-label">Fresh books (WebSocket)</div><div class="kpi" id="feedFresh">-</div></div>
    <div><div class="kpi-label">Publications received</div><div class="kpi" id="feedPubs">-</div></div>
    <div><div class="kpi-label">Dropped messages</div><div class="kpi" id="feedDropped">-</div></div>
  </div>
  <p class="kpi-note" id="feedErr"></p>
</section>

<section class="card" aria-labelledby="acctTitle">
  <h2 id="acctTitle">Paper accounts</h2>
  <div class="grid">
    <div>
      <div class="kpi-label irt">IRT balance (rial)</div>
      <div class="kpi irt" id="balIrt">-</div>
      <div class="kpi-note" id="pnlIrt"></div>
      <div class="kpi-note" id="limIrt"></div>
    </div>
    <div>
      <div class="kpi-label usdt">USDT balance</div>
      <div class="kpi usdt" id="balUsdt">-</div>
      <div class="kpi-note" id="pnlUsdt"></div>
      <div class="kpi-note" id="limUsdt"></div>
    </div>
    <div>
      <div class="kpi-label">Paper trades, total</div>
      <div class="kpi" id="tradesTotal">-</div>
      <div class="kpi-note">last hour: <span id="tradesHour">-</span></div>
    </div>
  </div>
  <p class="kpi-note" style="margin-top:12px">Paper figures only. They are not profit evidence. Fees and market rules: see the repository status document.</p>
</section>

<section class="card" aria-labelledby="chartTitle">
  <h2 id="chartTitle">Paper balance over time</h2>
  <div class="charts">
    <div class="chart-box">
      <div class="kpi-label irt">IRT</div>
      <canvas id="chartIrt" class="irt" role="img" aria-label="IRT paper balance over time"></canvas>
      <div class="kpi-note" id="chartIrtNote"></div>
    </div>
    <div class="chart-box">
      <div class="kpi-label usdt">USDT</div>
      <canvas id="chartUsdt" class="usdt" role="img" aria-label="USDT paper balance over time"></canvas>
      <div class="kpi-note" id="chartUsdtNote"></div>
    </div>
  </div>
  <p class="kpi-note">Each chart uses its own scale. The lowest and highest balance are printed under it.</p>
</section>

<section class="card" aria-labelledby="decTitle">
  <h2 id="decTitle">Decision reasons (since start)</h2>
  <div class="scroll"><table>
    <caption class="kpi-note" style="text-align:left;padding:0 0 8px">Counts of each rule that rejected or allowed a route.</caption>
    <thead><tr><th scope="col">Rule</th><th scope="col">Meaning</th><th scope="col" class="num">Count</th></tr></thead>
    <tbody id="rules"></tbody>
  </table></div>

  <h3>Cool-down</h3>
  <p class="kpi-note">After a trade, its markets cannot be reused for LUNA_MARKET_COOLDOWN_SECONDS, even if the book changes.</p>
  <div class="scroll"><table>
    <thead><tr><th scope="col">Market</th><th scope="col" class="num">Time left</th></tr></thead>
    <tbody id="cooldowns"></tbody>
  </table></div>
</section>

<section class="card" aria-labelledby="snapTitle">
  <h2 id="snapTitle">Last snapshot</h2>
  <div class="grid">
    <div><div class="kpi-label">Markets / books</div><div class="kpi" id="mk">-</div></div>
    <div><div class="kpi-label">Routes found / allowed</div><div class="kpi" id="rt">-</div></div>
    <div><div class="kpi-label">Applied to ledger</div><div class="kpi" id="applied">-</div></div>
    <div><div class="kpi-label">Snapshot time (Tehran)</div><div class="kpi" id="snaptime">-</div></div>
  </div>
  <p class="kpi-note" id="ledgererr"></p>

  <h3>Gate rejections</h3>
  <div class="scroll"><table>
    <thead><tr><th scope="col">Reason</th><th scope="col" class="num">Markets</th></tr></thead>
    <tbody id="gates"></tbody>
  </table></div>

  <h3>Routes in this snapshot (first 50)</h3>
  <div class="scroll"><table>
    <thead><tr><th scope="col">Route</th><th scope="col">Origin</th><th scope="col">Decision</th><th scope="col">Reason</th><th scope="col" class="num">Net profit</th></tr></thead>
    <tbody id="dec"></tbody>
  </table></div>
</section>

<section class="card" aria-labelledby="trTitle">
  <div class="title" style="display:flex;justify-content:space-between;gap:10px;flex-wrap:wrap;align-items:center">
    <h2 id="trTitle" style="margin:0">Recent paper trades (last 200)</h2>
    <div class="tabs" role="group" aria-label="Filter by origin">
      <button type="button" data-f="ALL" aria-pressed="true">All</button>
      <button type="button" data-f="IRT" aria-pressed="false">IRT</button>
      <button type="button" data-f="USDT" aria-pressed="false">USDT</button>
    </div>
  </div>
  <div class="scroll" style="margin-top:10px"><table>
    <thead><tr><th scope="col">Time (Tehran)</th><th scope="col">Origin</th><th scope="col" class="num">Amount</th><th scope="col" class="num">Net profit</th><th scope="col" class="num">Balance after</th><th scope="col" class="hide-sm">Route</th></tr></thead>
    <tbody id="tr"></tbody>
  </table></div>
</section>

<footer>
  Read-only view. No keys, no orders, no withdrawals. Paper ledger only.<br>
  A market is executable only when its tick size, step size, minimum quantity and minimum order value are verified or confirmed by the operator. Until then no market trades, and the Execution card says so.
</footer>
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
  function setText(id, value, state) {
    var n = el(id);
    n.textContent = (value === null || value === undefined || value === "") ? "-" : String(value);
    n.classList.remove("ok", "warn", "bad");
    if (state) { n.classList.add(state); }
  }
  function setNote(id, value) { el(id).textContent = (value === null || value === undefined) ? "" : String(value); }
  function cell(text, cls) {
    var td = document.createElement("td");
    if (cls) { td.className = cls; }
    td.textContent = (text === null || text === undefined) ? "" : String(text);
    return td;
  }
  function row(cells) { var tr = document.createElement("tr"); cells.forEach(function (c) { tr.appendChild(c); }); return tr; }
  function emptyRow(tbody, text, cols) {
    var tr = document.createElement("tr"); tr.className = "empty";
    var td = document.createElement("td"); td.colSpan = cols; td.textContent = text; tr.appendChild(td);
    tbody.appendChild(tr);
  }
  // Times in Iran time (Asia/Tehran, UTC+03:30; no DST since 2022).
  function tehran(ms) {
    try {
      var parts = {};
      new Intl.DateTimeFormat("en-GB", { timeZone: "Asia/Tehran", year: "numeric", month: "2-digit", day: "2-digit",
        hour: "2-digit", minute: "2-digit", second: "2-digit", hourCycle: "h23" })
        .formatToParts(new Date(Number(ms))).forEach(function (x) { parts[x.type] = x.value; });
      return parts.year + "-" + parts.month + "-" + parts.day + " " + parts.hour + ":" + parts.minute + ":" + parts.second;
    } catch (e) { return "-"; }
  }
  // Display only. Values stay Decimal strings in the status; this formats them for reading.
  function amt(v, dp) {
    if (v === null || v === undefined || v === "") { return "-"; }
    var n = Number(v);
    if (!isFinite(n)) { return String(v); }
    return n.toLocaleString("en-US", { minimumFractionDigits: dp, maximumFractionDigits: dp });
  }
  function withToken(url) {
    if (!TOKEN) { return url; }
    return url + (url.indexOf("?") < 0 ? "?" : "&") + "token=" + encodeURIComponent(TOKEN);
  }
  function getJSON(url) {
    return fetch(withToken(url), { cache: "no-store", credentials: "omit" }).then(function (r) {
      if (!r.ok) { throw new Error("HTTP " + r.status); }
      return r.json();
    });
  }

  function alerts(s, ageS) {
    var list = [];
    if (s.halt_reason) { list.push("Halted: " + s.halt_reason); }
    if (s.kill_switch) { list.push("Kill switch file is present; no trades"); }
    if (s.last_error) { list.push("Feed error: " + s.last_error); }
    if (s.consecutive_failures) { list.push("Feed failures in a row: " + s.consecutive_failures); }
    if (s.last_snapshot && s.last_snapshot.ledger_error) {
      list.push("Ledger rejected a plan (nothing applied): " + s.last_snapshot.ledger_error);
    }
    if (ageS !== null && ageS > 60) { list.push("Status is " + Math.round(ageS) + " s old: the service may be asleep or stopped"); }
    var ul = el("alertlist"); ul.textContent = "";
    list.forEach(function (t) { var li = document.createElement("li"); li.textContent = t; ul.appendChild(li); });
    el("alerts").classList.toggle("on", list.length > 0);
  }

  function renderExecution(s) {
    var reason = s.execution_blocked_reason;
    var card = el("execCard");
    if (reason) {
      setText("execBadge", "BLOCKED", "bad");
      setNote("execReason", reason);
      card.classList.remove("ok-state");
    } else {
      setText("execBadge", "ENABLED", "ok");
      setNote("execReason", "Markets with verified rules may trade in paper mode. Every other gate still applies.");
      card.classList.add("ok-state");
    }
    if (s.halt_reason || s.kill_switch) {
      setText("execBadge", "HALTED", "bad");
      setNote("execReason", s.halt_reason ? "Halt active: " + s.halt_reason : "Kill switch file is present.");
    }
  }

  function renderStatus(s) {
    var lab = s.labels || {};
    setNote("labels", Object.keys(lab).map(function (k) { return k + ": " + lab[k]; }).join("  |  ") || "No labels");
    var age = s.generated_ms ? (Date.now() - Number(s.generated_ms)) / 1000 : null;
    if (age === null) { setText("fresh", "no data", "warn"); }
    else { setText("fresh", "updated " + Math.max(0, Math.round(age)) + " s ago", age > 60 ? "bad" : "ok"); }

    var feed = s.feed || {};
    renderExecution(s);
    setText("status", s.status, s.status === "running" ? "ok" : "warn");
    setText("halt", s.halt_reason ? "HALTED" : "none", s.halt_reason ? "bad" : "ok");
    setText("kill", s.kill_switch ? "ON" : "off", s.kill_switch ? "bad" : "ok");
    setText("fails", s.consecutive_failures || 0, s.consecutive_failures ? "warn" : null);
    setText("polls", s.polls);
    setText("snaps", s.snapshots_admitted);
    setNote("lasterr", s.last_error ? "Last feed error: " + s.last_error : "");

    setText("feedMode", feed.mode);
    setText("feedSource", feed.source, feed.source === "ws" ? "ok" : "warn");
    if (feed.ws_connected === undefined) { setText("feedWs", "-"); }
    else { setText("feedWs", feed.ws_connected ? "connected" : "not connected", feed.ws_connected ? "ok" : "warn"); }
    setText("feedFresh", feed.ws_fresh_books);
    setText("feedPubs", feed.ws_publications);
    setText("feedDropped", feed.ws_dropped, feed.ws_dropped ? "warn" : null);
    setNote("feedErr", feed.ws_last_error ? "Last WebSocket error: " + feed.ws_last_error : "");

    var b = s.balances || {}, r = s.realized || {}, lim = s.daily_loss_remaining || {};
    setText("balIrt", amt(b.IRT, 0));
    setText("balUsdt", amt(b.USDT, 4));
    setNote("pnlIrt", "realized: " + amt(r.IRT, 0));
    setNote("pnlUsdt", "realized: " + amt(r.USDT, 6));
    setNote("limIrt", "daily loss room: " + amt(lim.IRT, 0));
    setNote("limUsdt", "daily loss room: " + amt(lim.USDT, 4));
    setText("tradesTotal", s.trades_total);
    setText("tradesHour", s.trades_last_hour);

    var cd = el("cooldowns"); cd.textContent = "";
    (s.cooldowns || []).forEach(function (c) { cd.appendChild(row([cell(c.market), cell(c.seconds_left + " s", "num")])); });
    if (!cd.childNodes.length) { emptyRow(cd, "No market is cooling down", 2); }

    var rules = s.rule_totals || {};
    var tb = el("rules"); tb.textContent = "";
    Object.keys(rules).sort(function (a, c) { return rules[c] - rules[a]; }).forEach(function (k) {
      tb.appendChild(row([cell(k), cell(MEANING[k] || "(not described)", "wrap"), cell(rules[k], "num")]));
    });
    if (!tb.childNodes.length) { emptyRow(tb, "No decisions yet", 3); }

    var snap = s.last_snapshot || {};
    setText("mk", (snap.markets == null ? "-" : snap.markets) + " / " + (snap.books == null ? "-" : snap.books));
    setText("rt", (snap.routes_found == null ? "-" : snap.routes_found) + " / " + (snap.routes_allowed == null ? "-" : snap.routes_allowed));
    setText("applied", snap.applied == null ? "-" : (snap.applied ? "yes" : "no"), snap.applied ? "ok" : null);
    setText("snaptime", snap.received_ms ? tehran(snap.received_ms) : "-");
    setNote("ledgererr", snap.ledger_error ? "Ledger rejected the plan: " + snap.ledger_error : "");

    var gt = el("gates"); gt.textContent = "";
    Object.keys(snap.gate_rejections || {}).forEach(function (k) {
      gt.appendChild(row([cell(k, "wrap"), cell(snap.gate_rejections[k], "num")]));
    });
    if (!gt.childNodes.length) { emptyRow(gt, "None in this snapshot", 2); }

    var dec = el("dec"); dec.textContent = "";
    (snap.decisions || []).forEach(function (d) {
      dec.appendChild(row([cell(d.route_id, "wrap"), cell(d.origin),
        cell(d.allowed ? "ALLOWED" : d.rule, d.allowed ? "ok" : "warn"), cell(d.reason, "wrap"), cell(d.net_profit, "num")]));
    });
    if (!dec.childNodes.length) { emptyRow(dec, "No routes in the last snapshot", 5); }

    alerts(s, age);
  }

  function drawChart(canvasId, noteId, pts, label, dp) {
    var cv = el(canvasId);
    var dpr = window.devicePixelRatio || 1;
    var cssW = cv.clientWidth || 600, cssH = cv.clientHeight || 132;
    cv.width = Math.round(cssW * dpr);
    cv.height = Math.round(cssH * dpr);
    var ctx = cv.getContext ? cv.getContext("2d") : null;
    if (!ctx) { setNote(noteId, label + ": chart not available in this browser"); return; }
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, cssW, cssH);
    if (pts.length < 2) { setNote(noteId, label + ": fewer than two paper trades, nothing to plot"); return; }
    var P = 10;
    var ys = pts.map(function (p) { return p.y; });
    var lo = Math.min.apply(null, ys), hi = Math.max.apply(null, ys);
    var span = (hi - lo) || 1;
    var t0 = pts[0].x, tspan = (pts[pts.length - 1].x - t0) || 1;
    var color = getComputedStyle(cv).color;
    var coords = pts.map(function (p) {
      return [P + (p.x - t0) / tspan * (cssW - 2 * P), cssH - P - (p.y - lo) / span * (cssH - 2 * P)];
    });
    ctx.strokeStyle = "rgba(128,134,148,.28)";
    ctx.lineWidth = 1;
    ctx.setLineDash([4, 4]);
    ctx.beginPath(); ctx.moveTo(P, cssH / 2); ctx.lineTo(cssW - P, cssH / 2); ctx.stroke();
    ctx.setLineDash([]);
    var grad = ctx.createLinearGradient(0, P, 0, cssH - P);
    grad.addColorStop(0, color);
    grad.addColorStop(1, "rgba(0,0,0,0)");
    ctx.globalAlpha = 0.18;
    ctx.fillStyle = grad;
    ctx.beginPath();
    ctx.moveTo(coords[0][0], cssH - P);
    coords.forEach(function (c) { ctx.lineTo(c[0], c[1]); });
    ctx.lineTo(coords[coords.length - 1][0], cssH - P);
    ctx.closePath();
    ctx.fill();
    ctx.globalAlpha = 1;
    ctx.strokeStyle = color;
    ctx.lineWidth = 2;
    ctx.lineJoin = "round";
    ctx.beginPath();
    coords.forEach(function (c, i) { if (i) { ctx.lineTo(c[0], c[1]); } else { ctx.moveTo(c[0], c[1]); } });
    ctx.stroke();
    setNote(noteId, label + ": from " + amt(lo, dp) + " to " + amt(hi, dp) + " over " + pts.length + " trades");
  }

  function renderTrades() {
    var tb = el("tr"); tb.textContent = "";
    var all = LAST.trades || [];
    var list = all.filter(function (t) { return FILTER === "ALL" || t.origin === FILTER; }).slice().reverse();
    list.forEach(function (t) {
      tb.appendChild(row([cell(tehran(t.ts), "time"), cell(t.origin, t.origin === "IRT" ? "irt" : "usdt"),
        cell(t.amount, "num"), cell(t.net_profit, "num"), cell(t.balance_after, "num"), cell(t.route_id, "wrap hide-sm")]));
    });
    if (!tb.childNodes.length) { emptyRow(tb, "No paper trades for this filter yet", 6); }

    ["IRT", "USDT"].forEach(function (origin) {
      var pts = [];
      all.forEach(function (t) {
        if (t.origin !== origin) { return; }
        var x = Number(t.ts), y = Number(t.balance_after);
        if (isFinite(x) && isFinite(y)) { pts.push({ x: x, y: y }); }
      });
      var dp = origin === "IRT" ? 0 : 4;
      if (origin === "IRT") { drawChart("chartIrt", "chartIrtNote", pts, "IRT", dp); }
      else { drawChart("chartUsdt", "chartUsdtNote", pts, "USDT", dp); }
    });
  }

  function tick() {
    getJSON("/api/status").then(renderStatus).catch(function (e) {
      setNote("labels", "Status unavailable: " + e.message);
      setText("fresh", "unavailable", "bad");
    });
    getJSON("/api/trades").then(function (d) { LAST = d; renderTrades(); }).catch(function () {});
  }

  document.querySelectorAll(".tabs button").forEach(function (btn) {
    btn.addEventListener("click", function () {
      FILTER = btn.getAttribute("data-f");
      document.querySelectorAll(".tabs button").forEach(function (b) {
        b.setAttribute("aria-pressed", b === btn ? "true" : "false");
      });
      renderTrades();
    });
  });
  tick();
  setInterval(tick, 5000);
})();
</script>
</body></html>
"""
