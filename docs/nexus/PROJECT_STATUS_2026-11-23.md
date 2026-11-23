# LUNA — Project status, 2026-11-23

> SUPERSEDED. The current status is in `docs/nexus/STATUS.md` (492 tests, head `608af82`). This file is kept as a dated record of the 2026-11-23 state at head `95e3d25`.

Scope: paper-only, read-only public Nobitex data. No orders, keys, withdrawals. Branch `mvp/paper-pipeline`, head `95e3d25`, 480 tests passing.

## Completed (verified in repo or live logs)

| Item | Evidence |
|---|---|
| Repository audit and component map | Session audit; module list recorded in review notes |
| Official fee, base tier (taker IRT 0.25%, USDT 0.13%) | Operator screenshot of nobitex.ir/pricing, read 2026-11-22. Classified OBSERVED, not API-verified. VIP tiers not applied. Commit `e076c83` |
| Precision values no longer treated as tick or step | `nobitex_options.py`; test pins it. Commit `67f0b65` |
| Fail-closed market rules in the paper path | `mvp/rules.py`, `markets_for`. Without verified rules nothing is executable. Commit `95e3d25`. Live: `markets: 0`, `applied: false` |
| Placeholder constraints removed from execution | Same commit |
| Public API inventory (8 endpoints and WS channels) | `artifacts/nobitex/api_inventory_public.json`, docs-api rev `d5330f0`. Commit `04397e7` |
| REST 429 and backOff handling | `nobitex_rest.py`, already in code with tests (old protocol note was stale) |
| Offline market-rules extractor | `tools/nobitex_market_rules/extract.py`; tick, step and min quantity stay UNKNOWN. Tests use synthetic fixtures only |
| Latency benchmark tool | `tools/nobitex_latency_benchmark/bench.py`; 300/min pacing guard; nearest-rank percentiles. Tests pass; no field measurement yet |
| Public WebSocket client and raw recorder | `tools/nobitex_ws_recorder/` (stdlib only, no SDK). 11 offline tests against a local test-only server. Commit `7cd83a3` |
| Render deploy with fail-closed behaviour | Deploy `dep-dc1i64lg1s2s73bcdhtg` succeeded 2026-11-22 17:15 UTC |
| Cross-rate gate warm-up understood | CROSS_RATE_UNCONFIRMED is the 3-observation warm-up, not a fault |

## Blocked (cannot complete from this environment)

| Item | Blocker |
|---|---|
| Live `/v2/options` and other public endpoints | Sandbox egress proxy returns 403 for apiv2.nobitex.ir (retried 2026-11-23, still blocked). Not bypassed |
| Live WebSocket capture | Same proxy restriction on ws.nobitex.ir |
| Tick and step values for any market | Not in official docs (only decimal precisions). Needs operator screenshot of order-form minimums or an operator-run `/v2/options` JSON |
| Latency measurements from the target machine | Needs an operator run of `bench.py` on the machine that will host LUNA |
| Long recordings (6 to 24 h) | Needs an operator run on a machine with persistent disk. Render has no persistent disk |

## Remaining work (in order)

1. **Operator inputs:** `nobitex_options.json`; verified tick and step for at least BTCIRT and BTCUSDT (order-form screenshot); a 1-hour WS recording from the target network; a latency run from the target machine.
2. **Build `market_rules.json` from those inputs** and set `LUNA_MARKET_RULES_PATH` on Render. Paper trading resumes only after this.
3. **Wire WebSocket into the feed** (decision needed: replace polling or run alongside). Behaviour change, requires approval.
4. **Speed up the cycle search.** Currently about 102,604 cycles per snapshot, first snapshot about 9.5 s. Target under 1 s. Search-space reduction is a strategy change, requires approval.
5. **Decide the unchanged-book guard** (`max_unchanged_ms`). Requires approval; needs recorded data to choose the threshold.
6. **Execution model (paper):** partial fills, queue position, unwind on leg failure. Replay-based, no order code.
7. **Persistent storage** for ledger, logs and recordings (Render paid disk or operator VPS). Operator decision.
8. **Historical data and database** (OHLC via `udf/history`, trades). Design only so far.
9. **Risk limits confirmation** (per-trade cap, daily loss, per-cycle loss, cooldown). Proposed values are not approved.
10. **Release gate:** no real-money trading. Would require a rule change and a G3 review.

## Open risks found in review

- **Render service silence.** The last log line is `2026-11-22 18:03 UTC`. Event history shows no failure or suspension event, so the cause is unknown. Likely idle spin-down on the free plan or a stopped log stream. Needs a check from the Render dashboard or a public request. Until confirmed, do not assume the paper poller is running.
- **Paper trade before the fix** (`allowed_net_sum` about 746, at 17:13 UTC) used placeholder constraints. It is not valid evidence and should not be counted.
- Content-age guard (`lastUpdate` from the venue) is not used; book age is measured on receipt.
- Cycle search is slow; first-snapshot latency is 9.5 s.

## Completion estimate

About 50% of engineering packages (weighted, rough). About 15 to 20% toward the goal of making a real arbitrage decision, because tick and step, live WebSocket, measured latency and long recordings are still missing.

## Update 2026-11-23 (later): WebSocket connected

- `LUNA_FEED_MODE=ws` set on Render (deploy `dep-dc231fe8bjmc73b67j60`, then the connection-limit fix). Live logs show `poll ok source=ws` with 153 to 244 fresh books per poll. Render can reach `ws.nobitex.ir`; the sandbox cannot.
- Subscriptions are split across connections of at most 300 markets (documented limit 450 per connection). An earlier version put all markets on one connection; that is fixed in `9c93cee`.
- About 230 of 466 markets are fresh within `LUNA_WS_MAX_AGE_MS` (10 s). The others are quiet: the venue publishes only on change, so a quiet market is treated as stale. Changing this window is a decision for the owner.
- Still no paper trades: tick and step are not verified for any market (fail-closed).
