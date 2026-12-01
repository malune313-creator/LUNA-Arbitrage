# LUNA — status (single source of truth)

Current engineering baseline: [main at 35762918](https://github.com/malune313-creator/LUNA-Arbitrage/commit/35762918e853fb5e4691481f7f40783fb803f46a), integrated via PR #9. [CI](https://github.com/malune313-creator/LUNA-Arbitrage/actions/runs/46537197035) passed 656 tests on Python 3.12 and 3.13 for the same contents. See the [NEXUS engine migration plan](../v2/ARCHITECTURE.md#13-nexus-design-and-migration-on-the-current-luna-pipeline) for implementation order and open acceptance work.

## NEXUS migration checkpoint, 2026-12-01

[PR #10](https://github.com/malune313-creator/LUNA-Arbitrage/pull/10) is at step 6 of 7. [Full CI](https://github.com/malune313-creator/LUNA-Arbitrage/actions/runs/46569482942) passed 668 tests on both Python 3.12 and 3.13 for `fb51000d`. The [isolated public-feed check](https://github.com/malune313-creator/LUNA-Arbitrage/actions/runs/46569466613/job/142376688040) saw two advancing Nobitex REST snapshots, readiness on both polls, and zero trades with the unverified-rules gate closed. Feed readiness and verified-rule acceptance are separate checks. The latter remains open, along with complete event-archive replay and recovery against actual paper-state backups.

### Stage 6 handoff when laptop access returns

The working estimate is about 60%. The archive tool now exports timestamped JSONL for the three reference markets, and a [direct integration test](https://github.com/malune313-creator/LUNA-Arbitrage/commit/72824b36b7b1f9abe8ab1ef88754d2fec64afdc3) passed from synthetic recorder streams through the paper service. It verified that the reference book kept its receive time, reset its age on a new valid publication, and disappeared after an invalid update or disconnect. The ledger stayed empty with market rules absent. Separate synthetic checks cover configured-rules parity across restart, fee deduction and JSON recovery. The [full CI](https://github.com/malune313-creator/LUNA-Arbitrage/actions/runs/46658259390) and [archive replay](https://github.com/malune313-creator/LUNA-Arbitrage/actions/runs/46658259757) on `00ac821` reported failure. Real-data acceptance remains open.

| Pending work | Access or evidence needed | Resume point |
|---|---|---|
| Replay the retained 30-minute capture | GitHub CLI access to the private artifact, or a previously downloaded copy. Cloud transfer failed at the proxy and Actions returned no replay report. Retention was scheduled through 2026-12-08 01:01 UTC. | [Run the archive check locally](../v2/ARCHITECTURE.md#laptop-checkpoint-run-the-archive-check-locally). Retain the coverage report, optional snapshot JSONL, manifest and commit. |
| Validate paper/replay decision parity on real data | Time-aligned book inputs, including any REST recovery events, plus confirmed rules and fees for the reference route. | [Reference route evidence](../v2/ARCHITECTURE.md#reference-route-evidence-for-paper-acceptance). Compare route IDs, leg amounts, residuals, decision reasons and ledger outcomes. |
| Recover actual paper state | A quiesced backup of the actual state directory. Keep `ledger.json` and `dedupe.json` from the same capture. | [Operational recovery acceptance](../v2/ARCHITECTURE.md#operational-recovery-acceptance-on-an-isolated-copy). Start from an isolated copy and record reconciliation and restart results. |
| Verify the full test suite | A checkout of the PR branch with Python 3.12 and 3.13 and the test dependencies, or working GitHub runners. | Run `python -m pip install -e '.[test]'` and `python -m pytest -q`. Retain the exact commit and results. |

The service replay now accepts `book_received_ms`, an optional map from each parsed symbol to its integer local receive time. The snapshot `received_ms` remains the replay decision time. Older REST recordings continue to use the snapshot time for every book. A direct synthetic check preserved a 5,001 ms book age and rejected the route as `STALE_AT_DECISION`. Incomplete or future-dated per-book timestamps were rejected, and both legacy clock and configured-rules parity checks passed directly. The archive still needs to provide time-aligned input records, including the arrival of any REST recovery books, before real-data parity can be assessed.

Record each outcome against the [stage 6 acceptance criteria](../v2/ARCHITECTURE.md#remaining-acceptance-work).

The owner confirmed automatic spot arbitrage as the eventual objective. The [live readiness model](LIVE_READINESS_MODEL_2026-11-29.md) documents the account-read, dry-run intent, capped live and scaling gates. It records the official received-asset fee basis and the limits of order lookup by `clientOrderId`. These findings inform the next designs. The present runtime is paper-only.

Historical checkpoint updated 2026-11-29 (luna-sim watchdog, badge fix, random gate test values; see `docs/nexus/SESSION_LOG_2026-11-29.md`). Earlier: 2026-11-27 (market rules require a written `source`; tools/ covered by the paper-only guard). All other status documents are superseded by this file and link here. Counts are not repeated elsewhere.

- Historical review branch: `mvp/paper-pipeline`. Paper only. No keys, no orders, no withdrawals, no live trading path.
- At that checkpoint, no market was executable under the available rules.
- Historical tests: 642 passed, 0 xfail (verified 2026-11-29 on `3fafba9`; 628 earlier on 2026-11-29; 623 on 2026-11-28; 613 on 2026-11-27). Includes the seeded random gate sweep (test values only). Includes a regression test on the owner-supplied `/v2/options` excerpt: `analysis/nobitex_options/nobitex_options_excerpt_2026-11-27.json` (7 in-scope symbols only, not the full response). Run: `PYTHONPATH=src:tests python -m pytest -q`. Compile check: `python -m compileall -q src tests tools`.
- Minimum order value (DECISION-6, owner 2026-11-28): the live `minOrders` only: 500,000 rial (50,000 toman) and 0.5 USDT. The documented `SmallOrder` floor (3,000,000 rial; 11 USDT) is ignored and removed from code. Code: `src/luna/min_notional_floor.py`. Supersedes the 2026-11-23 decision.
- Recorder (read-only, public channels): multi-message WebSocket frames are now classified as publications (fixed 2026-11-24). Known weakness: on mobile networks the connection times out often and the reconnect budget can end a session early. Use a stable connection and check the `reconnect_budget_exhausted` event before trusting a recording's duration.
- Live observation 2026-11-24 (1 h, trades and market status): price gap 10 rial (BTCIRT) and 0.01 USDT (BTCUSDT); volume grid 0.000001 BTC; `isClosed` false. Observed only, see `docs/nexus/MARKET_RULES_EVIDENCE_2026-11-23.md`.
- Market observation (no order is ever sent): `tools/nobitex_market_rules/observe.py` reads recordings from the WebSocket recorder and reports observed price and volume grids from `public:trades-SYMBOL`, and `isClosed` from `public:market-stats-SYMBOL`. Output is OBSERVED only.
- CI: `.github/workflows/ci.yml` runs pytest and compileall on Python 3.12 and 3.13 for `main` and `mvp/paper-pipeline`.
- Deploy: Render, Frankfurt. Blueprint `render.yaml`, Python 3.12.7. Plans on 2026-11-29 (OBSERVED): `luna-sim` is `1c-2g` (changed by the owner at 16:58 UTC); `luna-arbitrage-mvp` is `free` and was silent from 16:05 UTC. Both services auto-deploy on every push to `mvp/paper-pipeline`, and each deploy empties `/tmp` state. Ephemeral state.

## Gates in the paper path (verified in code, 2026-11-23)

| Gate | State | Where |
|---|---|---|
| Feed gate (`MarketFeedGate`): warm-up, liveness, cross-rate quarantine, price-jump hold, denomination exclusion | Wired in the MVP service | `src/luna/mvp/service.py`, `src/luna/data_quality.py` |
| Risk controls (`RunControls`): kill switch, halts, cycle loss, daily loss, failure streak, audit | Wired in the MVP service; kill switch checked before ledger apply | `src/luna/mvp/service.py`, `src/luna/controls.py` |
| Paper ledger (`apply_plan`) | Wired in the MVP service, atomic in memory | `src/luna/mvp/service.py` |
| Market rules gate (fail closed) | Excludes every market unless tick, step, min quantity and min notional are verified or operator-confirmed AND the market carries a non-empty `source`. Today: no market is executable | `src/luna/mvp/rules.py`, `LUNA_MARKET_RULES_PATH` unset |
| Fees | Taker: IRT 0.25%, USDT 0.13% (official base tier, `nobitex.ir/pricing`, operator copy 2026-11-23). Env: `LUNA_FEE_TAKER_IRT`, `LUNA_FEE_TAKER_USDT` | `src/luna/mvp/config.py` |
| Feed source | REST by default; WebSocket when `LUNA_FEED_MODE=ws` (Centrifugo, per-slot connections of at most 300, documented limit 450 per connection) | `src/luna/mvp/ws_feed.py`, `wsclient.py` |
| Cross-rate guard, freshness, hard spread gate | As before; spread gate opt-in | `src/luna/hunter.py`, `src/luna/paper_runner.py` |

## Verified facts used by the rules layer

- API prices for IRT markets are in rial. The app shows toman (1 toman = 10 rial). Observed 2026-11-23.
- `minOrders` (live, `/v2/options`): 500000 rial and 0.5 USDT. Applying it to every market of a quote is INFERRED.
- Precisions (`amountPrecisions`, `pricePrecisions`) are not tick or step. BTCIRT price grid observed at 10 rial in one live book snapshot.
- Public options snapshot (2026-11-27, `https://apiv2.nobitex.ir/v2/options`), received from the owner as the exchange's public response. Owner states the payload is valid. This does NOT confirm what the precision fields mean. Stored raw by `src/luna/mvp/exchange_snapshot.py`, which reads the same `{status, nobitex}` envelope as `luna.nobitex_options` and `tools/nobitex_market_rules/extract.py`; the two agree on symbols and the base fee tier. The snapshot is NOT wired into the service. tick, step and min quantity stay UNKNOWN. A written source stating the field meaning (support reply or dated official page) is still required before any mapping.
- tick, step and min quantity: UNKNOWN for every market.

Details and sources: `docs/nexus/MARKET_RULES_EVIDENCE_2026-11-23.md`.

## Evidence
- One recording of 5.5 minutes (60 snapshots), RECORDED, 2026-11-21. Not in the repo; sha256 b999e140… matches the window store.
- Replay record `analysis/hunt_record_2026-11-21.jsonl` (60 lines, 20 distinct routes). Best unit-free return: IRT 1.245%, USDT 1.212%. These are per-snapshot numbers on one short recording. No profit is claimed.
- Live WebSocket connected on Render (log evidence 2026-11-22). Fresh books per window: about 150 to 250 of 466 markets; the freshness window is an owner decision.

## Known limits (recorded, not fixed)
- Price-jump hold does not catch slow drift.
- Denomination exclusion is prefix-only (`1K_`, `1M_`).
- `hunt_opportunities` defaults `now_ms=None`, which skips the age check; `run_paper_hunt` passes it.
- `RequestBudgetExceeded` is a RuntimeError, not a NobitexRestError (intentional).
- Render log gap 2026-11-22 18:03 UTC is not explained (no failure event found).

## Owner decisions recorded 2026-11-27

- DECISION-3: amountPrecisions = quantity_step; pricePrecisions = price_tick. Source: owner statement on the public `/v2/options` response, OPERATOR_CONFIRMED. Artifact: `analysis/nobitex_options/owner_rules_2026-11-27.json`.
- DECISION-4: min_notional = live `minOrders`: 500000 rial = 50,000 toman (1 toman = 10 rial), and 0.5 USDT. Owner restated 2026-11-27. This supersedes the 2026-11-23 "stricter of live and floor" decision.
- min_quantity: still not published. It stays UNKNOWN, so no market is executable (verified: the real rules loader returns zero markets).
- Options refresh (2026-11-27, owner approved): the production `run` loop fetches `https://apiv2.nobitex.ir/v2/options` with one GET every 6 hours (`src/luna/mvp/options_refresh.py`). It writes `options_snapshot.json` to the state directory and reports the hash, the market count, the diff since the previous stored snapshot (reloaded at startup, so it survives a process restart; a corrupt file is not used as a baseline), and any base-fee mismatch in `/status` under `options_snapshot`. A failure is reported and changes nothing. It never runs from `poll()`, so tests do not touch the network. Render's state directory is ephemeral, so the stored snapshot is lost on a redeploy or instance replacement; only an in-process restart keeps the diff baseline.
- Owner approval 2026-11-27 covers only this read-only refresh. Trading, rules and eligibility are unchanged.

## Not done (owner or approval needed)

| Item | Owner | Blocks |
|---|---|---|
| tick, step, min quantity per market (order form and/or written confirmation) | Operator | Any executable market; any profit wording |
| Confirm `minOrders` applies per quote for non-hub markets | Operator | Min notional for altcoins |
| Market Rules Intelligence module (`src/luna/market_intelligence/`) | Owner decision | Does not exist; not started |
| Long recording (3 to 6 h or 30 days) | Operator | Persistence, latency, fee-grid replay |
| Public-read latency measurement | Operator (run locally) | Latency assumptions |
| Persistent storage for ledger and recordings | Owner | Render free plan is ephemeral |
| Account fee tier (VIP) | Operator (account data) | Tier-specific fees; base tier used |
| LUNA_WS_MAX_AGE_MS for quiet markets | Owner | Fresh-book coverage |
| API keys, orders, live micro-test, release gate G3 | Owner, explicit approval | Excluded by standing rules |
| LICENSE | Owner | Redistribution |
| PR #5 (unrelated histories, 3 conflicts) | Owner approval | Merge to main |

## Not a profit claim
No profit is claimed. Results are per snapshot, on short recordings, with official base-tier taker fees and no slippage model validated on live fills.

- Architecture fixes (2026-11-27, no trading-eligibility change): the quote-to-`minOrders` map now lives once in `luna.min_notional_floor.MIN_ORDER_KEY_BY_QUOTE` and is used by `exchange_snapshot`, `extract.py` and `quote_of`; `strict_min_notional` renamed to `min_notional_for` (it returns the live value); `extract.py` splits symbols with `quote_of`; `exchange_snapshot.load_snapshot` rebuilds a stored snapshot so the refresher diff survives an in-process restart. Tests: 574 passed.

- DECISION-5 (owner, 2026-11-28): derived `min_quantity` = ceil_to_step(min_notional / reference_price), label `DERIVED_FROM_MIN_NOTIONAL`. Implemented in `derived_min_quantity.py` and `rules.py`; inactive until the owner sets `max_reference_age_ms` and the service re-checks freshness per decision. See `DECISION_5_DERIVED_MIN_QUANTITY_2026-11-28.md`.

- DECISION-9 (owner, 2026-11-29): no time cooldown per market (default 0). Gates: freshness, discovery, unchanged-book, depth consumed, risk controls. See DECISION_9.
- DECISION-7 freshness 5 s WIRED (2026-11-29, owner approved): hunt `max_book_age_ms=5000`; decision-time check via `decision_freshness`. Feed window stays 10 s (stricter hunt check applies).
- DECISION-8 activation gate (2026-11-28): `VALUE_BASED_MINIMUM` markets stay excluded until the owner adds an `owner_activation` block to the rules file by hand; the code never writes it. See DECISION_8.
- OPEN ISSUE-001 (2026-11-28): no executable market; blocked by owner input (`max_reference_age_ms`, workspace) and per-decision freshness wiring. See `ISSUE-001_min_quantity_and_live_activation.md`.

- DECISION-6 (owner, 2026-11-28): min order value = live `minOrders` (500000 rial / 0.5 USDT). Documented floor 3,000,000 rial / 11 USDT removed from code and docs as superseded.

- DECISION-7 (owner, 2026-11-28): `max_reference_age_ms` = 5000 (at most 5 s). Recorded in `derived_min_quantity.py`; not active. See `DECISION_7_REFERENCE_AGE_2026-11-28.md`.

- Data log (2026-11-28): `src/luna/data_log.py` builds a manifest (line counts, SHA-256, time range) for public JSONL recordings and prunes files older than 7 days. Prune is dry run unless `dry_run=False`. Recorder unchanged. Live trading is NOT part of this work and needs the project's security, operational, risk and owner gates first.

- Decision journal (2026-11-28): `src/luna/journal.py` writes run.json, journal.jsonl, summary.json and README.md from a recording, with SHA-256, parameters and limitations. Open items and operator runbook: `OPEN_ITEMS_2026-11-28.md`.

- DECISION-8 (owner, 2026-11-28): minimum is the value (`minOrders`); `min_quantity` = 0 for `VALUE_BASED_MINIMUM` markets. Implemented in `rules.py`, tested; NOT deployed to production. See `DECISION_8_VALUE_BASED_MINIMUM_2026-11-28.md`.

- Rate limits (owner, 2026-11-28, OWNER_PROVIDED): public data 60/min (in use, service budget 60); private query 30/min (not used); spot order placement 300/10 min (not used; live orders disabled). See `RATE_LIMITS_OWNER_2026-11-28.md` and `src/luna/rate_policy.py`.

- Consolidated rules (2026-11-28): `RULES_CONSOLIDATED_2026-11-28.md` is the single source for operating rules; older notes are superseded where marked. Structure approval: PENDING owner.

- Structure and stages (2026-11-28): `STRUCTURE_STAGES_2026-11-28.md`. Overall about 55%; paper readiness on real rules about 40%. Request-budget sources not yet reconciled with official pages.

- Request limits table (owner, 2026-11-28, OWNER_PROVIDED): order book 300/min, depth 300/min, trades 60/min, market stats 20/min, order placement 300/10 min, order status 300/min, candles 500/request, WebSocket 100/IP. Service total 60/min. Supersedes earlier private 30/min. See `RATE_LIMITS_OWNER_2026-11-28.md`.

- Simplified limits (owner, 2026-11-28): the service may use up to the order book maximum (300/min) as a ceiling. Default poll is 1 s, which uses about 60/min. The earlier 60/min total is superseded by this request; change `LUNA_REQUEST_BUDGET_PER_MINUTE` to restore it. The sliding window still enforces the ceiling.

- Order guard (2026-11-28): `OrderPlacementGuard` enforces 30 per 60 s and 300 per 600 s atomically. Prepared and tested, not wired. The one-minute cap implies the ten-minute cap.

