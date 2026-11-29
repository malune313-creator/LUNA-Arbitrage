"""Read-only dashboard page. Served by luna.mvp.web at GET /.

Rules for this page: no external resources, no innerHTML, every value written with textContent.
The triangle and the logo are static inline SVG (no script-built SVG, so no namespace URL is needed).
The server sends it under a Content-Security-Policy that allows only inline script and style.
Every figure comes from /api/status or /api/trades; nothing is estimated or invented here.
"""

PAGE = r"""<!doctype html>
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

.app { display:grid; grid-template-columns:232px minmax(0,1fr); min-height:100vh; }
.side { position:sticky; top:0; height:100vh; padding:22px 14px; border-right:1px solid var(--line);
  background:color-mix(in srgb, var(--surface) 92%, transparent); display:flex; flex-direction:column; gap:20px; }
.brand { display:flex; align-items:center; gap:11px; padding:2px 8px; }
.logo { width:42px; height:42px; flex:none; }
.wordmark { font-weight:800; font-size:20px; letter-spacing:.14em; line-height:1; }
.tagline { color:var(--muted); font-size:11px; margin-top:4px; letter-spacing:.02em; }
.nav { display:flex; flex-direction:column; gap:3px; }
.nav a { color:var(--muted); text-decoration:none; padding:9px 12px; border-radius:10px; font-weight:600; font-size:13.5px; }
.nav a:hover { background:var(--surface-2); color:var(--fg); }
.nav a[aria-current="true"] { background:var(--surface-2); color:var(--fg); box-shadow:inset 3px 0 0 var(--accent); }
.side-foot { margin-top:auto; padding:12px; border:1px solid var(--line); border-radius:12px; background:var(--surface-2); font-size:12px; color:var(--muted); }
.side-foot b { color:var(--fg); }

main { min-width:0; padding:22px 26px 44px; }
header.top { display:flex; flex-wrap:wrap; gap:14px; align-items:center; justify-content:space-between; margin-bottom:18px; }
h1 { font-size:22px; margin:0; font-weight:750; letter-spacing:-.02em; }
h2 { font-size:11px; margin:0 0 14px; color:var(--muted); font-weight:700; text-transform:uppercase; letter-spacing:.09em; }
h3 { font-size:11px; margin:20px 0 10px; color:var(--muted); font-weight:700; text-transform:uppercase; letter-spacing:.08em; }
.sub { color:var(--muted); font-size:13px; margin:4px 0 0; overflow-wrap:anywhere; }
.chips { display:flex; flex-wrap:wrap; gap:8px; align-items:center; }
.chip { display:inline-flex; align-items:center; gap:7px; padding:6px 12px; border-radius:999px; border:1px solid var(--line);
  background:var(--surface); font-size:12.5px; font-weight:650; white-space:nowrap; }
.dot { width:7px; height:7px; border-radius:50%; background:var(--muted); }
.dot.ok { background:var(--ok); } .dot.warn { background:var(--warn); } .dot.bad { background:var(--bad); }
.mono { font-family:var(--mono); font-variant-numeric:tabular-nums; }

.card { position:relative; background:var(--surface); border:1px solid var(--line); border-radius:var(--radius);
  box-shadow:var(--shadow); padding:18px 20px; margin:16px 0; min-width:0; animation:rise .45s ease both; scroll-margin-top:16px; }
@keyframes rise { from { opacity:0; transform:translateY(6px); } to { opacity:1; transform:none; } }
.split { display:grid; grid-template-columns:minmax(0,1.5fr) minmax(0,1fr); gap:16px; }
.split > .card { margin:16px 0; }
.kpis { display:grid; grid-template-columns:repeat(4, minmax(0,1fr)); gap:14px; margin-top:16px; }
.kpis .card { margin:0; padding:16px 18px; }
.kpi-label { color:var(--muted); font-size:12px; font-weight:650; display:flex; align-items:center; gap:8px; }
.kpi-value { font-size:24px; font-weight:750; font-variant-numeric:tabular-nums; letter-spacing:-.02em; margin-top:6px; overflow-wrap:anywhere; }
.kpi-note { color:var(--muted); font-size:12px; overflow-wrap:anywhere; margin-top:4px; }
.grid { display:grid; grid-template-columns:repeat(auto-fit, minmax(160px, 1fr)); gap:10px; }
.grid > div { background:var(--surface-2); border:1px solid var(--line); border-radius:11px; padding:12px 14px; min-width:0; }
.kpi { font-size:19px; font-weight:700; font-variant-numeric:tabular-nums; letter-spacing:-.01em; overflow-wrap:anywhere; }
.ok { color:var(--ok); } .warn { color:var(--warn); } .bad { color:var(--bad); }
.irt { color:var(--irt); } .usdt { color:var(--usdt); }

.banner { display:none; border:1px solid color-mix(in srgb, var(--bad) 40%, var(--line)); background:var(--surface);
  box-shadow:inset 4px 0 0 var(--bad), var(--shadow); }
.banner.on { display:block; }
.banner ul { margin:0; padding-left:18px; } .banner li { margin:3px 0; }

.exec { overflow:hidden; box-shadow:inset 4px 0 0 var(--warn), var(--shadow); }
.exec.ok-state { box-shadow:inset 4px 0 0 var(--ok), var(--shadow); }
.exec .title { display:flex; gap:12px; align-items:center; flex-wrap:wrap; margin-bottom:8px; }
.exec p { margin:0; color:var(--muted); overflow-wrap:anywhere; font-size:14px; }

.tri-wrap { display:grid; grid-template-columns:minmax(0,1fr) minmax(0,1fr); gap:18px; align-items:center; }
.tri { width:100%; max-width:320px; height:auto; display:block; margin:0 auto; }
.tri .node { fill:var(--surface-2); stroke:var(--line); stroke-width:1.5; }
.tri .node-label { font-size:13px; font-weight:750; fill:var(--fg); text-anchor:middle; }
.tri .edge { stroke:var(--accent); stroke-width:2.2; fill:none; }
.tri .edge-label { font-size:10.5px; fill:var(--muted); font-family:var(--mono); text-anchor:middle; }
.path-rows { display:grid; gap:0; }
.path-row { display:flex; justify-content:space-between; gap:12px; padding:9px 0; border-bottom:1px solid var(--line); font-size:13px; }
.path-row:last-child { border-bottom:0; }
.path-row span:first-child { color:var(--muted); }
.path-row span:last-child { font-variant-numeric:tabular-nums; text-align:right; overflow-wrap:anywhere; }
.route-text { font-family:var(--mono); font-size:12px; color:var(--muted); overflow-wrap:anywhere; margin-top:12px; }

ul.health { list-style:none; margin:0; padding:0; display:grid; gap:2px; }
ul.health li { display:flex; justify-content:space-between; gap:10px; padding:8px 0; border-bottom:1px solid var(--line); font-size:13px; }
ul.health li:last-child { border-bottom:0; }
ul.health .state { font-weight:750; font-size:12px; letter-spacing:.04em; white-space:nowrap; }

table { width:100%; border-collapse:separate; border-spacing:0; font-size:13px; font-variant-numeric:tabular-nums; }
th, td { text-align:left; padding:9px 10px; border-bottom:1px solid var(--line); vertical-align:top; }
tbody tr:hover td { background:var(--surface-2); }
thead th { color:var(--muted); font-weight:700; font-size:11px; text-transform:uppercase; letter-spacing:.07em; background:var(--surface); position:sticky; top:0; z-index:1; }
th.num, td.num { text-align:right; white-space:nowrap; font-family:var(--mono); font-size:12.5px; }
td.wrap { overflow-wrap:anywhere; min-width:140px; }
td.time { font-family:var(--mono); font-size:12.5px; white-space:nowrap; color:var(--muted); }
td.route { font-family:var(--mono); font-size:12px; overflow-wrap:anywhere; min-width:200px; }
.scroll { overflow-x:auto; max-width:100%; -webkit-overflow-scrolling:touch; border:1px solid var(--line); border-radius:11px; }
.empty td { color:var(--muted); font-style:italic; }
.tabs { display:inline-flex; gap:2px; padding:3px; background:var(--surface-2); border:1px solid var(--line); border-radius:10px; flex-wrap:wrap; }
.tabs button { font:inherit; font-size:12px; font-weight:650; padding:5px 13px; border:0; border-radius:7px;
  background:transparent; color:var(--muted); cursor:pointer; }
.tabs button[aria-pressed="true"] { background:var(--surface); color:var(--fg); box-shadow:var(--shadow); }
button:focus-visible, a:focus-visible { outline:2px solid var(--accent); outline-offset:2px; }

.charts { display:grid; grid-template-columns:repeat(auto-fit, minmax(280px, 1fr)); gap:14px; }
.chart-box { background:var(--surface-2); border:1px solid var(--line); border-radius:11px; padding:12px 14px; }
.chart-box canvas { width:100%; height:132px; display:block; border-radius:8px; }
.chart-box .kpi-note { margin-top:8px; }
.section-head { display:flex; justify-content:space-between; align-items:center; gap:12px; flex-wrap:wrap; margin-bottom:12px; }
.section-head h2 { margin:0; }
.caption { color:var(--muted); font-size:12px; margin:0 0 10px; }

footer { margin-top:26px; color:var(--muted); font-size:12px; line-height:1.7; border-top:1px solid var(--line); padding-top:14px; }

@media (max-width:1100px) {
  .kpis { grid-template-columns:repeat(2, minmax(0,1fr)); }
  .split { grid-template-columns:1fr; }
}
@media (max-width:900px) {
  .app { grid-template-columns:1fr; }
  .side { position:static; height:auto; border-right:0; border-bottom:1px solid var(--line); flex-direction:row; align-items:center;
    overflow-x:auto; gap:12px; padding:10px 12px; }
  .side-foot { display:none; }
  .nav { flex-direction:row; flex:none; gap:4px; }
  .nav a { white-space:nowrap; padding:7px 10px; }
  .brand .tagline { display:none; }
}
@media (max-width:560px) {
  main { padding:16px 12px 36px; }
  .kpis { grid-template-columns:1fr; }
  .kpi-value { font-size:21px; }
  .tri-wrap { grid-template-columns:1fr; }
  .card { padding:16px 14px; }
  .hide-sm { display:none; }
  .wordmark { font-size:18px; }
}
@media (prefers-reduced-motion: reduce) { *, *::before { animation:none !important; transition:none !important; } }
</style></head>
<body><div class="app">

<aside class="side" aria-label="Sections">
  <div class="brand">
    <svg class="logo" viewBox="0 0 48 48" aria-hidden="true" focusable="false">
      <defs>
        <linearGradient id="lg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#8b8bff"/><stop offset="1" stop-color="#5eead4"/></linearGradient>
        <mask id="lm"><rect width="48" height="48" fill="#fff"/><circle cx="34" cy="15" r="13.5" fill="#000"/></mask>
      </defs>
      <circle cx="23" cy="26" r="18" fill="url(#lg)" mask="url(#lm)"/>
      <path d="M13 34 L24 17 L35 34 Z" fill="none" stroke="#ffffff" stroke-width="1.7" stroke-linejoin="round" opacity=".9"/>
      <circle cx="13" cy="34" r="2.8" fill="#2456d6"/>
      <circle cx="24" cy="17" r="2.8" fill="#7c5cf0"/>
      <circle cx="35" cy="34" r="2.8" fill="#0b7c72"/>
    </svg>
    <div>
      <div class="wordmark">LUNA</div>
      <div class="tagline">Triangular arbitrage engine</div>
    </div>
  </div>
  <nav class="nav" aria-label="Page sections">
    <a href="#overview" aria-current="true">Overview</a>
    <a href="#opps">Opportunities</a>
    <a href="#path">Best path</a>
    <a href="#exec">Execution</a>
    <a href="#risk">Risk</a>
    <a href="#trades">Trades</a>
  </nav>
  <div class="side-foot">
    <div><b>Paper only.</b> No keys, no orders, no withdrawals.</div>
    <div style="margin-top:6px">Fees: official base tier. Market rules: see STATUS.</div>
  </div>
</aside>

<main id="overview">
  <header class="top">
    <div>
      <h1>Arbitrage dashboard</h1>
      <p class="sub" id="labels">Loading status…</p>
    </div>
    <div class="chips" aria-live="polite">
      <span class="chip" id="runtimeMode">PAPER ONLY</span>
      <span class="chip"><span class="dot" id="venueDot"></span>Nobitex <span class="mono" id="feedWs">-</span></span>
      <span class="chip mono" id="fresh">-</span>
      <span class="chip mono" id="clock">--:--:--</span>
    </div>
  </header>

  <section class="card banner" id="alerts" role="alert" aria-live="assertive">
    <h2>Attention</h2>
    <ul id="alertlist"></ul>
  </section>

  <section class="kpis" aria-label="Key figures">
    <div class="card">
      <div class="kpi-label">Routes in last snapshot</div>
      <div class="kpi-value mono" id="rt">-</div>
      <div class="kpi-note">allowed by controls: <span id="routesAllowed">-</span></div>
    </div>
    <div class="card">
      <div class="kpi-label">Best net profit, last snapshot</div>
      <div class="kpi-value mono" id="bestNet">-</div>
      <div class="kpi-note">model estimate, not evidence</div>
    </div>
    <div class="card">
      <div class="kpi-label">Executable markets</div>
      <div class="kpi-value mono" id="kpiExec">-</div>
      <div class="kpi-note" id="kpiExecNote">-</div>
    </div>
    <div class="card">
      <div class="kpi-label">Paper trades, total</div>
      <div class="kpi-value mono" id="tradesTotal">-</div>
      <div class="kpi-note">last hour: <span id="tradesHour">-</span></div>
    </div>
  </section>

  <section class="split" id="path">
    <div class="card" aria-labelledby="triTitle">
      <div class="section-head">
        <h2 id="triTitle">Best triangular path, last snapshot</h2>
        <span class="chip" id="triDecision">-</span>
      </div>
      <div class="tri-wrap">
        <svg class="tri" viewBox="0 0 320 250" role="img" aria-label="Triangular path between three assets">
          <defs>
            <marker id="ah" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
              <path d="M0 0 L10 5 L0 10 z" fill="#5b5bd6"/>
            </marker>
          </defs>
          <path class="edge" d="M160 76 L76 190" marker-end="url(#ah)"/>
          <path class="edge" d="M92 214 L228 214" marker-end="url(#ah)"/>
          <path class="edge" d="M244 190 L160 76" marker-end="url(#ah)"/>
          <circle class="node" cx="160" cy="46" r="30"/>
          <circle class="node" cx="60" cy="216" r="30"/>
          <circle class="node" cx="260" cy="216" r="30"/>
          <text class="node-label" x="160" y="51" id="triA">-</text>
          <text class="node-label" x="60" y="221" id="triB">-</text>
          <text class="node-label" x="260" y="221" id="triC">-</text>
          <text class="edge-label" x="92" y="138" id="triE1">-</text>
          <text class="edge-label" x="160" y="236" id="triE2">-</text>
          <text class="edge-label" x="232" y="138" id="triE3">-</text>
        </svg>
        <div>
          <div class="path-rows">
            <div class="path-row"><span>Net profit (origin units)</span><span class="mono" id="triNet">-</span></div>
            <div class="path-row"><span>Origin hub</span><span class="mono" id="triOrigin">-</span></div>
            <div class="path-row"><span>Legs</span><span class="mono" id="triLegs">-</span></div>
            <div class="path-row"><span>Reason</span><span id="triReason">-</span></div>
          </div>
        </div>
      </div>
      <div class="route-text" id="triRoute">No route priced in the last snapshot.</div>
    </div>

    <div class="card" aria-labelledby="healthTitle">
      <h2 id="healthTitle">System health</h2>
      <ul class="health" id="health"></ul>
      <p class="kpi-note" id="lasterr"></p>
    </div>
  </section>

  <section class="card exec" id="exec" aria-labelledby="execTitle">
    <div class="section-head">
      <h2 id="execTitle" style="margin:0">Execution</h2>
      <span class="chip" id="execBadge">-</span>
    </div>
    <p id="execReason">Waiting for status.</p>
  </section>

  <section class="card" id="opps" aria-labelledby="oppTitle">
    <div class="section-head">
      <h2 id="oppTitle">Opportunities, last snapshot (top 12 by net profit)</h2>
    </div>
    <p class="caption">Net profit is in the origin currency and comes from the paper model. Negative values are shown so that rejections stay visible.</p>
    <div class="scroll"><table>
      <thead><tr><th scope="col">Route</th><th scope="col">Origin</th><th scope="col">Decision</th><th scope="col" class="num">Net profit</th><th scope="col" class="hide-sm">Reason</th></tr></thead>
      <tbody id="dec"></tbody>
    </table></div>
    <h3>Gate rejections in the last snapshot</h3>
    <div class="scroll"><table>
      <thead><tr><th scope="col">Reason</th><th scope="col" class="num">Markets</th></tr></thead>
      <tbody id="gates"></tbody>
    </table></div>
    <p class="kpi-note" id="ledgererr"></p>
    <p class="kpi-note">Snapshot: <span class="mono" id="snaptime">-</span> · markets / books: <span class="mono" id="mk">-</span> · applied to ledger: <span id="applied">-</span></p>
  </section>

  <section class="card" aria-labelledby="feedTitle">
    <h2 id="feedTitle">Market feed</h2>
    <div class="grid">
      <div><div class="kpi-label">Mode (configured)</div><div class="kpi" id="feedMode">-</div></div>
      <div><div class="kpi-label">Source in use</div><div class="kpi" id="feedSource">-</div></div>
      <div><div class="kpi-label">WebSocket</div><div class="kpi" id="feedWsState">-</div></div>
      <div><div class="kpi-label">Fresh books (WebSocket)</div><div class="kpi" id="feedFresh">-</div></div>
      <div><div class="kpi-label">Publications received</div><div class="kpi" id="feedPubs">-</div></div>
      <div><div class="kpi-label">Dropped messages</div><div class="kpi" id="feedDropped">-</div></div>
    </div>
    <p class="kpi-note" id="feedErr"></p>
  </section>

  <section class="card" id="balances" aria-labelledby="acctTitle">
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
        <div class="kpi-label">Best net profit, IRT / USDT</div>
        <div class="kpi mono" id="bestByOrigin">-</div>
        <div class="kpi-note">largest single route in the last snapshot</div>
      </div>
    </div>
    <p class="kpi-note" style="margin-top:12px">Paper figures only. They are not profit evidence.</p>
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

  <section class="card" id="risk" aria-labelledby="decTitle">
    <h2 id="decTitle">Decision reasons, since start</h2>
    <div class="scroll"><table>
      <thead><tr><th scope="col">Rule</th><th scope="col">Meaning</th><th scope="col" class="num">Count</th></tr></thead>
      <tbody id="rules"></tbody>
    </table></div>
    <h3>Cool-down</h3>
    <p class="kpi-note">Markets are reusable once their books change (DECISION-9). LUNA_MARKET_COOLDOWN_SECONDS is 0 by default; a positive value re-enables a time cooldown.</p>
    <div class="scroll"><table>
      <thead><tr><th scope="col">Market</th><th scope="col" class="num">Time left</th></tr></thead>
      <tbody id="cooldowns"></tbody>
    </table></div>
  </section>

  <section class="card" id="trades" aria-labelledby="trTitle">
    <div class="section-head">
      <h2 id="trTitle">Recent paper trades (last 200)</h2>
      <div class="tabs" role="group" aria-label="Filter by origin">
        <button type="button" data-f="ALL" aria-pressed="true">All</button>
        <button type="button" data-f="IRT" aria-pressed="false">IRT</button>
        <button type="button" data-f="USDT" aria-pressed="false">USDT</button>
      </div>
    </div>
    <div class="scroll"><table>
      <thead><tr><th scope="col">Time (Tehran)</th><th scope="col">Origin</th><th scope="col" class="num">Amount</th><th scope="col" class="num">Net profit</th><th scope="col" class="num">Balance after</th><th scope="col" class="hide-sm">Route</th></tr></thead>
      <tbody id="tr"></tbody>
    </table></div>
  </section>

  <footer>
    Read-only view. No keys, no orders, no withdrawals. Paper ledger only.<br>
    A market is executable only when its tick size, step size, minimum quantity and minimum order value are verified or confirmed by the operator, and it carries a written source. Until then no market trades, and the Execution card says so.
  </footer>
</main>
</div>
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
  var params = new URLSearchParams(location.search);
  var TOKEN = params.get("token") || sessionStorage.getItem("luna_dashboard_token") || "";
  if (params.has("token") && TOKEN) {
    try { sessionStorage.setItem("luna_dashboard_token", TOKEN); } catch (_) {}
    // Remove the one-time legacy query credential from the address bar and browser history.
    history.replaceState(null, document.title, location.pathname + location.hash);
  }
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
  function setDot(id, state) {
    var n = el(id);
    n.classList.remove("ok", "warn", "bad");
    if (state) { n.classList.add(state); }
  }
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
  function tehranParts(ms) {
    var parts = {};
    new Intl.DateTimeFormat("en-GB", { timeZone: "Asia/Tehran", year: "numeric", month: "2-digit", day: "2-digit",
      hour: "2-digit", minute: "2-digit", second: "2-digit", hourCycle: "h23" })
      .formatToParts(new Date(Number(ms))).forEach(function (x) { parts[x.type] = x.value; });
    return parts;
  }
  function tehran(ms) {
    try {
      var p = tehranParts(ms);
      return p.year + "-" + p.month + "-" + p.day + " " + p.hour + ":" + p.minute + ":" + p.second;
    } catch (e) { return "-"; }
  }
  function clockTick() {
    try { var p = tehranParts(Date.now()); setText("clock", p.hour + ":" + p.minute + ":" + p.second + " IRST"); } catch (e) {}
  }
  // Display only. Values stay Decimal strings in the status; this formats them for reading.
  function amt(v, dp) {
    if (v === null || v === undefined || v === "") { return "-"; }
    var n = Number(v);
    if (!isFinite(n)) { return String(v); }
    return n.toLocaleString("en-US", { minimumFractionDigits: dp, maximumFractionDigits: dp });
  }
  function getJSON(url) {
    var headers = TOKEN ? { "Authorization": "Bearer " + TOKEN } : {};
    return fetch(url, { headers: headers, cache: "no-store", credentials: "omit" }).then(function (r) {
      if (!r.ok) { throw new Error("HTTP " + r.status); }
      return r.json();
    });
  }

  // Route ids look like "IRT>BTC@BTCIRT|BTC>USDT@BTCUSDT|USDT>IRT@USDTIRT".
  function parseRoute(id) {
    return String(id || "").split("|").map(function (part) {
      var m = part.match(/^(.+)>(.+)@(.+)$/);
      return m ? { src: m[1], dst: m[2], market: m[3] } : null;
    }).filter(function (x) { return x !== null; });
  }
  function netNumber(d) { var n = Number(d.net_profit); return isFinite(n) ? n : null; }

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
    var card = el("exec");
    if (reason) {
      setText("execBadge", "BLOCKED", "bad");
      setNote("execReason", reason);
      card.classList.remove("ok-state");
    } else {
      setText("execBadge", "PAPER ONLY", "ok");
      setNote("execReason", "Paper simulation only. No live orders are sent by this service.");
      card.classList.add("ok-state");
    }
    if (s.halt_reason || s.kill_switch) {
      setText("execBadge", "HALTED", "bad");
      setNote("execReason", s.halt_reason ? "Halt active: " + s.halt_reason : "Kill switch file is present.");
    }
  }

  // Net profit is in the origin currency (rial or USDT), so routes are compared only within one origin.
  // The origin with more priced routes is used; allowed routes rank above rejected ones.
  function pickBest(decisions) {
    var counts = { IRT: 0, USDT: 0 };
    decisions.forEach(function (d) { if (counts[d.origin] !== undefined) { counts[d.origin] += 1; } });
    var origin = counts.USDT > counts.IRT ? "USDT" : "IRT";
    var best = null;
    decisions.forEach(function (d) {
      if (d.origin !== origin) { return; }
      var n = netNumber(d);
      if (n === null) { return; }
      var rank = (d.allowed ? 1e18 : 0) + n;
      if (best === null || rank > best.rank) { best = { d: d, n: n, rank: rank }; }
    });
    return best;
  }

  function renderBestPath(decisions) {
    var best = pickBest(decisions);
    var legs = best ? parseRoute(best.d.route_id) : [];
    var nodes = [];
    legs.forEach(function (l) { if (nodes.indexOf(l.src) < 0) { nodes.push(l.src); } });
    setText("triA", nodes[0] || "-");
    setText("triB", nodes[1] || "-");
    setText("triC", nodes[2] || "-");
    setText("triE1", legs[0] ? legs[0].market : "-");
    setText("triE2", legs[1] ? legs[1].market : "-");
    setText("triE3", legs[2] ? legs[2].market : "-");
    if (!best) {
      setText("triDecision", "no route");
      setText("triNet", "-");
      setText("triOrigin", "-");
      setText("triLegs", "-");
      setText("triReason", "-");
      setNote("triRoute", "No route priced in the last snapshot for the origin that has the most routes.");
      return;
    }
    var allowed = !!best.d.allowed;
    setText("triDecision", allowed ? "ALLOWED" : best.d.rule, allowed ? "ok" : "warn");
    setText("triNet", amt(best.d.net_profit, best.d.origin === "IRT" ? 0 : 4) + " " + best.d.origin);
    setText("triOrigin", best.d.origin);
    setText("triLegs", legs.length);
    setText("triReason", best.d.reason || (MEANING[best.d.rule] || "-"));
    setNote("triRoute", best.d.route_id + (legs.length > 3 ? "  (more than three legs; the triangle shows the first three assets)" : "") + "  · compared within " + best.d.origin + " only");
  }

  function renderHealth(s, snap, ageS) {
    var feed = s.feed || {};
    var checks = [
      ["Service running", s.status === "running", s.status || "unknown"],
      ["No halt", !s.halt_reason, s.halt_reason ? "HALTED" : "none"],
      ["Kill switch off", !s.kill_switch, s.kill_switch ? "ON" : "off"],
      ["Feed failures in a row", !s.consecutive_failures, String(s.consecutive_failures || 0)],
      ["WebSocket connected", feed.ws_connected === true, feed.ws_connected === undefined ? "n/a" : (feed.ws_connected ? "yes" : "no")],
      ["Fresh books in use", (Number(feed.ws_fresh_books) > 0) || (Number(snap.books) > 0), String(snap.books == null ? "-" : snap.books)],
      ["Ledger writes ok", !(snap.ledger_error), snap.ledger_error ? "ERROR" : "ok"],
      ["Status is recent", ageS !== null && ageS <= 60, ageS === null ? "no data" : Math.round(ageS) + " s"]
    ];
    var ul = el("health"); ul.textContent = "";
    checks.forEach(function (c) {
      var li = document.createElement("li");
      var label = document.createElement("span"); label.textContent = c[0];
      var state = document.createElement("span");
      state.className = "state " + (c[1] ? "ok" : "warn");
      state.textContent = (c[1] ? "OK" : "CHECK") + " · " + c[2];
      li.appendChild(label); li.appendChild(state);
      ul.appendChild(li);
    });
  }

  function renderStatus(s) {
    var lab = s.labels || {};
    setText("runtimeMode", lab.mode || "PAPER ONLY", lab.mode === "SIMULATED RULES" ? "warn" : "ok");
    setNote("labels", Object.keys(lab).map(function (k) { return k + ": " + lab[k]; }).join("  |  ") || "No labels");
    var age = s.generated_ms ? (Date.now() - Number(s.generated_ms)) / 1000 : null;
    if (age === null) { setText("fresh", "no data", "warn"); }
    else { setText("fresh", "updated " + Math.max(0, Math.round(age)) + " s ago", age > 60 ? "bad" : "ok"); }

    var feed = s.feed || {};
    renderExecution(s);
    setText("feedMode", feed.mode);
    setText("feedSource", feed.source, feed.source === "ws" ? "ok" : "warn");
    if (feed.ws_connected === undefined) { setText("feedWs", "-"); setText("feedWsState", "-"); setDot("venueDot", null); }
    else {
      setText("feedWs", feed.ws_connected ? "connected" : "not connected");
      setText("feedWsState", feed.ws_connected ? "connected" : "not connected", feed.ws_connected ? "ok" : "warn");
      setDot("venueDot", feed.ws_connected ? "ok" : "warn");
    }
    setText("feedFresh", feed.ws_fresh_books);
    setText("feedPubs", feed.ws_publications);
    setText("feedDropped", feed.ws_dropped, feed.ws_dropped ? "warn" : null);
    var feedMessages = [];
    if (feed.ws_last_error) { feedMessages.push("Last WebSocket error: " + feed.ws_last_error); }
    if (feed.ws_fallback_reason) { feedMessages.push("WebSocket fallback: " + feed.ws_fallback_reason); }
    setNote("feedErr", feedMessages.join(" · "));
    setNote("lasterr", s.last_error ? "Last feed error: " + s.last_error : "");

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
    var decisions = (snap.decisions || []).slice();
    setText("rt", snap.routes_found == null ? "-" : snap.routes_found);
    setText("routesAllowed", snap.allowed == null ? "-" : snap.allowed);
    var bestIrt = null, bestUsdt = null;
    decisions.forEach(function (d) {
      var n = netNumber(d); if (n === null) { return; }
      if (d.origin === "IRT" && (bestIrt === null || n > bestIrt)) { bestIrt = n; }
      if (d.origin === "USDT" && (bestUsdt === null || n > bestUsdt)) { bestUsdt = n; }
    });
    setText("bestNet", bestIrt === null && bestUsdt === null ? "-" :
      (bestIrt === null ? "-" : amt(bestIrt, 0) + " IRT") + " / " + (bestUsdt === null ? "-" : amt(bestUsdt, 4) + " USDT"));
    setText("bestByOrigin", (bestIrt === null ? "-" : amt(bestIrt, 0)) + " / " + (bestUsdt === null ? "-" : amt(bestUsdt, 4)));
    if (s.execution_blocked_reason) {
      setText("kpiExec", "0", "bad");
      setNote("kpiExecNote", "no market has verified rules");
    } else {
      setText("kpiExec", "paper only", "ok");
      setNote("kpiExecNote", "verified rules in paper mode; no live orders");
    }
    setText("applied", snap.applied == null ? "-" : (snap.applied ? "yes" : "no"), snap.applied ? "ok" : null);
    setText("mk", (snap.markets == null ? "-" : snap.markets) + " / " + (snap.books == null ? "-" : snap.books));
    setText("snaptime", snap.received_ms ? tehran(snap.received_ms) : "-");
    setNote("ledgererr", snap.ledger_error ? "Ledger rejected the plan: " + snap.ledger_error : "");

    var gt = el("gates"); gt.textContent = "";
    Object.keys(snap.gate_rejections || {}).forEach(function (k) {
      gt.appendChild(row([cell(k, "wrap"), cell(snap.gate_rejections[k], "num")]));
    });
    if (!gt.childNodes.length) { emptyRow(gt, "None in this snapshot", 2); }

    decisions.sort(function (a, c) {
      var na = netNumber(a), nc = netNumber(c);
      if (na === null) { return 1; }
      if (nc === null) { return -1; }
      return nc - na;
    });
    var dec = el("dec"); dec.textContent = "";
    decisions.slice(0, 12).forEach(function (d) {
      var n = netNumber(d);
      var nCls = n === null ? "num" : (n > 0 ? "num ok" : "num bad");
      dec.appendChild(row([cell(d.route_id, "route"), cell(d.origin),
        cell(d.allowed ? "ALLOWED" : d.rule, d.allowed ? "ok" : "warn"),
        cell(amt(d.net_profit, d.origin === "IRT" ? 0 : 4), nCls), cell(d.reason, "wrap hide-sm")]));
    });
    if (!dec.childNodes.length) { emptyRow(dec, "No routes in the last snapshot", 5); }

    renderBestPath(decisions);
    renderHealth(s, snap, age);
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
        cell(t.amount, "num"), cell(t.net_profit, "num"), cell(t.balance_after, "num"), cell(t.route_id, "route hide-sm")]));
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
  document.querySelectorAll(".nav a").forEach(function (a) {
    a.addEventListener("click", function () {
      document.querySelectorAll(".nav a").forEach(function (b) { b.setAttribute("aria-current", b === a ? "true" : "false"); });
    });
  });
  clockTick();
  setInterval(clockTick, 1000);
  tick();
  setInterval(tick, 5000);
})();
</script>
</body></html>
"""
