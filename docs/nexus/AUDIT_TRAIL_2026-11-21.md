# NEXUS audit trail — LUNA paper pipeline (2026-11-21)

Method: NEXUS v4.2 governance layer; operating method is the v4.1 methodology preserved in `skills/nexus-v4.2/references/nexus_v4_1_full_methodology.md`.
Branch: `mvp/paper-pipeline`. Test counts are recorded per decision below; the current count is in `docs/nexus/STATUS.md`.

## 1. Decision contract

- Decision supported: whether LUNA's intra-exchange multi-leg spot arbitrage has evidence worth moving to the next stage (more recording, then an executability review). It does not decide whether to trade.
- Owner: Darvish. Affected: the user's capital and any future operator.
- Scope: Nobitex public data only; IRT and USDT hubs; paper only. No keys, no orders, no withdrawals.
- Consequence of a wrong decision: wrong capital allocation or false confidence in a profit claim. Reversibility: high (paper only), but a profit claim, once shared, is hard to retract.
- Minimum evidence needed: a multi-hour recording replayed through gates and execution evaluation, plus verified fee and symbol constraints.
- Current gate: **no profit claim.** Evidence is insufficient; the next actions are data collection and approval-gated design choices.

## 2. Research plan and stop record

| Workstream | Depth | Stop state | Reason |
|---|---|---|---|
| Trading fee schedule | D3 | BLOCKED-UNVERIFIED | Public docs publish no fee schedule (`docs/research/NOBITEX_PROTOCOL.md` §4). Needs exchange confirmation or account data. |
| Symbol constraints (step, min, tick, 1M_/100K_/1B_ units) | D3 | BLOCKED-UNVERIFIED | Not in public docs. Replay uses a placeholder rule (`UNVERIFIED`). |
| Execution latency per leg (M-11) | D2 | PAUSED-RESOURCE-LIMITED | Needs live timing; sandbox network is blocked. |
| Market-data semantics (lastUpdate, change signal) | D3 | COMPLETE-TO-DECISION | Measured on the recording: lastUpdate is a poll stamp; content identical in ~47.7% of polls. |
| Cross-rate consistency | D2 | COMPLETE-TO-DECISION | Median deviation 0.23%; one persistent outlier (RDNT, −46%) quarantined in tests. |
| Execution realism (unwind, latency, stale snapshots) | D3 | COMPLETE-TO-DECISION for the current question | Replay shows acceptance means quiet quotes, not executability. |
| WebSocket feed | D2 | DEFERRED-TRIGGER-BASED | Trigger: a recorded frame sample from the user. Frame envelope and fossil delta unverified. |
| Chaining beyond 4 legs | D2 | DEFERRED-TRIGGER-BASED | Trigger: a 4-leg replay that shows value. Not built. |
| Live mode | — | CANCELLED (v1) | Outside the paper-only constraint. |

## 3. Module activation register

- **MANDATORY:** market-policy and hub rules; fail-closed gates (freshness, status, constraints, depth, liveness, cross-rate quarantine); paper-only enforcement; risk controls (`trading-risk-controls` skill: kill switch, loss limits, audit log).
- **ACTIVE:** discovery (`discovery.py`, hub fix 8076c2d); stepped depth-aware pricing; execution evaluation (`execution_eval.py`); recorder and replay; data-quality filter; persistence and settlement stores.
- **LIGHT:** operator dashboard (paper tab only; live tab "Not connected").
- **DEFERRED:** WebSocket adapter (I3); chaining (see §2); orchestrator loop; default-on quarantine and liveness wiring in the paper path (awaiting decision); hub default change IRR→IRT (I6).
- **CANCELLED:** live trading; any order or key path.
- **NOT APPLICABLE:** credential handling (no keys in scope).

## 4. Evidence and claim ledger

| ID | Claim | Tier | Source |
|---|---|---|---|
| E1 | `/v3/orderbook/all` returns 524 symbols, all IRT or USDT | RECORDED | One 28.8 MB (27.5 MiB) recording (not in repo) |
| E2 | `lastUpdate` is a poll stamp, not a change signal | RECORDED | Same recording; `docs/RECORDED_SNAPSHOT_ANALYSIS.md` |
| E3 | Cross-rate median deviation 0.23%; RDNT ~−46% | RECORDED | Same recording |
| E4 | Replay of 80 routes at indices 15/30/45/59: 79 ACCEPTED; latency changes profit on 32 of 80 routes (example: PUMP→USDT→JUP route: 92.48 at 0 ms, 88.46 at 5 s, 92.48 at 10 s). One route (PROVE>USDT>KAITO) is infeasible at 5 s. The non-monotonic 0/5/10 s pattern is an OPEN question, not a finding. Acceptance still means quiet quotes, not executability. | REPLAYED | `replay.py`, fee 0.001 UNVERIFIED |
| E5 | Public docs publish no fee schedule and no symbol constraints | SOURCE-CHECKED | `docs/api-verification.md`, `docs/research/NOBITEX_PROTOCOL.md` |
| E6 | WebSocket endpoint and subscribe message | DOCUMENTED | `docs/NOBITEX_WEBSOCKET_SPEC.md`; frame envelope UNVERIFIED |
| E7 | Test suite (count at this record superseded; see STATUS.md) | TESTED (synthetic fixtures) | `pytest`; proves code paths, not market profit |
| E8 | Profitability of any route | NOT ESTABLISHED | Blocked by E5-type gaps and a short recording |

## 5. Decision and cancellation log

- D-01 (fixed): discovery ignored `config.hubs`; now honored (8076c2d). Regression test added.
- D-02 (fixed): content-age guard (60 s) rejected a quiet, working hub. Split into liveness (30 s) and an optional content guard (default off).
- D-03 (fixed): recurrence accessed a private attribute. Replaced with `OpportunityAdmission.is_route_unreconciled` (no behavior change).
- D-04 (done 2026-11-21, after NEXUS review and user direction): default hub IRR→IRT. Red test first (failed on the old default), then src and fixture migration (17 failures, all fixture-driven). Result: 275 passed, 1 xfail. Rial/toman ratio is still unconfirmed and not used.
- D-05 (pending approval): D5 step-alignment design; strict xfail stays until approved.
- D-06 (pending approval): sync `main` to clear red CI (I4). Not done; `main` untouched.
- D-07 (deferred): chaining; recommendation is not to build until a 4-leg replay shows value.
- D-08 (cancelled): live mode for v1.
- D-09 (repo): NEXUS packages reduced to v4.2 only. v3.4 removed from the working tree; it remains in git history.
- D-10 (done, user-directed): pipeline leg limit set to 4 (`DiscoveryConfig.max_legs` default and bound). Two-hub policy: a simple cycle has at most 4 legs; the measured maximum in tests is 4. `find_cycles` keeps its generic bound of 5 for graph utilities. Regression test added (275 passed, 1 xfail).
- D-12 (decided by operator 2026-11-21): price unit option 1 — keep Nobitex API units (IRT-market prices are rial), no conversion, absolute IRT thresholds in rial. Open follow-up I9: capital grid defaults are rial-scale tiny; operator sets them.
- D-13 (analysis, 2026-11-21): operator capital 10,000,000 toman = 100,000,000 rial (IRT origin); USDT-origin equivalent 36.82 USDT at the recorded USDTIRT mid. Screen on the last snapshot (`analysis/capital_screen.py`, placeholder constraints, UNVERIFIED fee): fee 0.1% and fee 0 both price 0 routes. Rejections: mostly NEGATIVE_NET_PROFIT with fee; INSUFFICIENT_DEPTH for the rest. With zero fee, depth still blocks every route. Conclusion: at this capital, visible depth is the binding constraint on this snapshot. Not a profit claim; one snapshot only.
- D-14 (done, user-approved options A and B, 2026-11-21): (A) net profit is ranked only within one origin; origins are interleaved by return (net profit / best amount), so IRT rial and USDT profits are never compared as raw numbers. Found by review: 1.5M rial ranked above 5 USDT. Latent: no route is accepted on the current recording. (B) cycle enumeration starts only from the configured origins (`find_cycles(starts=...)`); output identical to the filtered full set (107,184 cycles, verified on the recording); enumeration 1.75 s -> 0.30 s. Tests: 278 passed, 1 xfail (D5 unchanged).
- D-15 (done, user-approved 2026-11-21): I9 — `DiscoveryConfig.capital_grids` gives each origin its own grid in its own unit (IRT origin: rial; USDT origin: USDT). Origins without an entry use `capital_grid`. Validated (origin must be configured; grids non-empty, positive, unique). Tests: 283 passed, 1 xfail (D5 unchanged).
- D-16 (done, user-approved 2026-11-21): D5 — the constrained gate prices through the stepped pricer: legs are floored DOWN to quantity_step, residuals are never profit; minimum quantity and minimum notional still reject. Contract change: a step mismatch is no longer a rejection (the old rejection test was replaced by a floor-alignment test). xfail removed.
- D-17 (done, user-approved 2026-11-21): S4 — `MarketFeedGate` (stateful: observe every snapshot, then admit). Fail closed: a non-hub asset needs `consecutive` cross-rate observations (one snapshot admits nothing); liveness; cross-rate quarantine; optional content freshness. `run_paper_session` requires `feed_gate` or an explicit `ungated=True` opt-out (existing synthetic tests now opt out explicitly). `filter_for_discovery` is unchanged (replay contract). Tests: 288 passed, 0 xfail.
- D-18 (correction, 2026-11-21): buy-side conversion left a Decimal rounding residue (-1E-22) on the last partial level, so affordable amounts were reported NOT fully executable (false INSUFFICIENT_DEPTH). Fixed in conversion.buy_base_with_quote (exact spend of the remainder); 6 regression tests. Consequence: D-13 is WRONG. With the fix, depth is not binding at small sizes: 100,000 rial and 0.05 USDT pass on many routes in the last snapshot (and across the 60-snapshot scan). At the operator capital (100,000,000 rial) no route is depth-feasible and profitable in any snapshot. Tests: 294 passed, 0 xfail.
- D-19 (done, user direction 2026-11-21): depth-sized entry (opt-in via `DiscoveryConfig.size_bounds`). Each route is sized to the largest amount that is depth-feasible and profitable within bounds (log grid + bisection for capacity). Lossless pre-filter: best-price product after fees at or below 1 cannot be profitable at any size. `capacity` is now the true depth limit (it was the largest grid point). `plan_concurrent` picks at most K market-disjoint routes within each origin's capital (K default proposal: 5). Default behavior unchanged. Tests: 299 passed, 0 xfail. Snapshot result (one 5.5 min file): 659 routes priced in 1.9 s; the 5-route plan deploys ~219,500 rial of the 100,000,000 rial capital (profit ~176 rial); objective is absolute net profit, so ROI per route is only 0.07% to 0.18%. Capital utilisation is low because depth, not route count, is the constraint at this size.
- D-20 (done, user direction 2026-11-21): entry policy. Minimum entry per trade is 100,000 toman = 1,000,000 rial (IRT origin); the USDT-origin floor must be set by the operator from the rate at run time (about 0.37 USDT at the recorded USDTIRT mid; derived, not verified). `size_bounds` lower bound carries the minimum; tests check every priced route meets it. `plan_concurrent(per_origin_slots=...)` runs at most the given count per origin, so one IRT trade and one USDT trade can run together, market-disjoint and within each origin's capital. Interpretation: 'تتر' and 'USDT' were read as the same origin (USDT). Tests: 301 passed, 0 xfail.
- D-21 (done, user direction 2026-11-21): opportunity hunter (`luna.hunter.hunt_opportunities`). Pipeline: discovery over both hubs -> route-level cross-rate guard (opt-in in discovery; default 5% in the hunter; fail closed, no history needed) -> depth sizing within [min entry, capital] per origin -> exact plan over the top 60 ranked routes per origin (`discovery.plan_best`). Objective, units never mixed: origins covered first, then number of routes, then sum of unit-free returns. Found: a pool of 12 misses a disjoint IRT+USDT pair that exists at pool 60; greedy planning took the top IRT route and blocked USDT. Snapshot result: 2 routes, one IRT (1,000,000 rial, net 9,055 rial, 0.91%) and one USDT (0.37 USDT, net 0.0010 USDT, 0.28%). RDNT routes are not in the plan; the cause is not established (the 1M-rial lower bound removes them in this snapshot; not a verified fix). The guard rejected nothing on this snapshot. Tests: 305 passed, 0 xfail.
- D-22 (done, user direction 2026-11-21): hunt session (`luna.hunt_session`): feed gate (required, fail closed) -> hunter -> append-only record, one line per snapshot (`analysis/hunt_record_2026-11-21.jsonl`, replay script `analysis/run_hunt_replay.py`). Replay over the 60-snapshot recording (334 s): 20 distinct routes (11 IRT, 9 USDT); 58 of 60 snapshots had at least one route; best unit-free return IRT 1.245%, USDT 1.212% (corrected in D-26; an earlier 0.347% figure was wrong); 2 routes per origin persisted in at least 10 snapshots. RDNT: zero routes recorded. At the last snapshot the feed gate quarantines RDNT (QUARANTINED_CROSS_RATE:RDNT, RDNTIRT and RDNTUSDT). The cause of the ~48% cross-rate dislocation is NOT established (real dislocation or data artifact). Tests: 309 passed, 0 xfail. Not a profit claim.
- D-23 (done, user direction 2026-11-21): opportunity-window store `analysis/opportunity_windows_2026-11-21.json` (built by `analysis/build_windows.py`). Per route: first/last recorded time (UTC and ms), presence in snapshots, longest consecutive run in seconds, per-snapshot amount, net, return, capacity. Minimum-entry evidence: profitable sizes exist down to about 16,000 rial (IRT) and 0.0064 USDT (USDT) on the last snapshot, but net at those sizes is about 20 rial and 0.000007 USDT; the practical floor is set by policy (100,000 toman) and by the UNVERIFIED minimum notional. Windows (corrected 2026-11-21 from the JSON store): longest consecutive run 94.8 s; median route span 15.3 s; the best-return IRT route (1.245%) has a longest consecutive run of 58.2 s and a total span of 323.6 s across its recorded snapshots. Recorded time only; not executable time. Not a profit claim.
- D-24 (done, user direction 2026-11-21): paper ledger (E2, `luna.paper_ledger`). Balances start at 100,000,000 rial and 100 USDT; a paper round trip changes the origin balance by its net profit; insufficient balance rejects; realized PnL per origin; JSON save and load. No exchange calls. Live order placement remains out of scope (D-08); a live micro-test needs explicit rule change and a G3 review first. Tests: 316 passed, 0 xfail.
- D-25 (done): E3 `PaperLedger.apply_plan`: a hunter plan is applied atomically (per-origin committed total checked against balance first; all or none). End-to-end test on synthetic books: balances and realized PnL match the plan's net profits. Synthetic test proves code path only, not market profit. Tests: 318 passed, 0 xfail.
- D-26 (done, E1): cross-rate guard tolerance widened by the half-spreads of the three mids (irt, usdt, USDTIRT); deviation beyond max_deviation+band is CROSS_RATE_INCONSISTENT. Hard spread gate (max_spread) added, opt-in only: at 1% it rejected 82,348 of 108,112 cycles on the last snapshot (many valid depth-priced altcoin routes), so the hunter does not enable it. Recording replay (60 snapshots) identical to D-21 record: best IRT 1.245%, USDT 1.212%, RDNT 0 routes; the RDNT exclusion was already done by the 5% deviation guard, so E1 changes no recorded outcome. Measured: RDNTUSDT median spread 21.5%, RDNTIRT 14.1%; 1% threshold is UNVERIFIED. Tests: 328 passed.
- D-11 (decided): S4 kept opt-in; default-on requires a stateful feed object (see NEXT_STAGE_PLAN S4).

## Ownership boundary (set by user, 2026-11-21)
- The assistant owns continuation of the project. It decides and executes reversible, non-contract work and documents each decision here.
- Changes to contracts or to behavior the user has not approved wait for approval: D5 (step alignment design), merge to `main` (I4), and any default-on gate change.
- Live use, keys, orders, withdrawals and any profit wording remain out of scope.

## 6. Open questions and residual risk register

| ID | Risk | Likelihood | Impact | Mitigation | Owner decision |
|---|---|---|---|---|---|
| R1 | Fee assumed (0.1%) and not verified | High | High | Keep UNVERIFIED; break-even grid only | Exchange or account confirmation |
| R2 | Symbol constraints unknown; sizing may be wrong | High | High | Placeholder rule flagged; no sizing claims | Official constraints or account API |
| R3 | Latency not measured; first leg priced at t0 | High | Medium | Latency grid in replay; no live claim | Recorder run or live timing |
| R4 | Unwind model simplified (single direct market, residue zero) | Medium | High | Documented as a limit | Review with trading-risk-controls |
| R5 | Recording is short (one file); persistence and content guard untested on long windows | High | Medium | Multi-hour recorder run | User runs `luna.recorder` for several hours |
| R6 | Hub default IRR misclassified IRT markets | Closed | — | Default is now IRT (D-04) | None |
| R7 | Quarantine and liveness not default in paper path | Medium | Medium | Opt-in hooks exist | Decide default wiring |
| R8 | D5 xfail: realistic prices rejected for step misalignment | Known | Medium | Strict xfail; design pending | Approve design |
| R9 | `main` CI red; feature branch not merged | Known | Low | Feature branch tested locally | Approve merge |
| R10 | docs/v2 (28 files) is historical: it describes branch `rebuild-v2`, CI run IDs not in this repo, and an older `src/arbitrage/` layout (9 cited code paths missing: 7 under src/arbitrage, 2 under tests). No current file depends on it. | Known | Low | Flag only; proposed move to `docs/archive/v2/` with a banner, awaiting approval | Approve the archive move |
| R11 | Remote repo moved (GitHub notice) | Known | Low | Push still succeeds to configured URL | Update remote URL if desired |
| R12 | NEXUS v4.2 behavioral validation not run on host; its link checker verifies nothing (0 Markdown links in package) | Known | Low | Treat NEXUS as method, not verified runtime | None |

## 7. Next decision gate

Approve or reject D-04, D-05, D-06, R7 wiring, and the recorder run. Until then, LUNA's status is: paper pipeline complete on synthetic and one recorded snapshot; no profit claim; no live connectivity.

## 8. NEXUS v4.2 compliance check (2026-11-21)

Checked against v4.2 §2.9 (VoI), §2.13 (audit trail), §2.14 (AIO output), §9 (verification).

| Requirement | Status | Evidence / gap |
|---|---|---|
| Decision contract (§2.2) | Present | §1 |
| Research plan and stop record (§2.8) | Present | §2 |
| Module activation register (§2.6–2.7) | Present | §3 |
| Evidence/claim ledger with source and date (§2.13) | Partial | §4 cites sources; web sources lack access dates; the Al Jazeera date conflict (2025 vs 2026 URL) is recorded in PROJECT_UNDERSTANDING.md |
| Decision and cancellation log (§2.10) | Present | §5 |
| Open questions and residual risk register (§2.13) | Present | §6 |
| VoI for each pending decision (§2.9) | **Missing** | Added below |
| Independent verification before acceptance (§9) | **Not done** | No verifier pass has been run on this audit trail or on the NEXT_STAGE_PLAN. Pending. |
| AIO completion statement (§2.14) | **Missing** | Added below |

### VoI for pending decisions (§2.9, qualitative)
- **S3 (hub default IRT):** decision value HIGH. Without it, IRT-only routes are dropped in the default path. Reversible in code. Action: investigate and approve with the regression-first condition.
- **S4 (default-on gates):** decision value MEDIUM. A stateful design is needed first; default-on now would be fail-open for quarantine. Action: keep opt-in until the design is approved.
- **D5 (step alignment):** decision value MEDIUM. Affects which realistic prices are accepted. Action: two written options, then a choice.
- **Merge to `main` (I4):** decision value LOW for research, HIGH for CI credibility. Action: after S3 and D5, by PR.
- **Recorder run (S1):** decision value HIGH. Only source of measured latency, persistence, and cadence. Action: user runs it.

### AIO completion statement (§2.14)
- Researched: public Nobitex docs; one 60-snapshot recording; cross-rate and granularity analysis; replay on 4 indices; regulatory context from one secondary source.
- Not researched: official fee schedule, official symbol constraints, Nobitex ToS on automated access (reviewed in docs/research/NOBITEX_PROTOCOL.md §6; interpretation only, not legal advice), Iranian legal status for automated arbitrage (legal review is for the user), live latency.
- Stopped because: the remaining items need external data or user approval. Stop type: BLOCKED-UNVERIFIED for fee and constraints; PAUSED-RESOURCE-LIMITED for live latency (sandbox blocked).
- Cancelled or deferred: chaining (trigger: S2 shows 4-leg value); live mode (cancelled for v1).
- Residual risk: §6. Reopen triggers: a recording from S1, an official fee/constraints source, a Nobitex ToS change, or an approval.
- Next decision: approve or reject S3, D5 design, and I4 merge; deliver S1 recording.

## 9. Independent verification result (2026-11-21)

A fresh reviewer checked the three NEXUS documents against the repository (read-only). Corrections applied in this commit:
- Test count 273 → 274 (a regression test was added for the four-leg limit).
- Latency claim corrected: latency changes profit on 32 of 80 replayed routes; example PUMP→USDT→JUP: 92.48 at 0 ms, 88.46 at 5 s, 92.48 at 10 s. One route (PROVE>USDT>KAITO) is infeasible at 5 s. The non-monotonic pattern is an OPEN question.
- Recording size: 28.8 MB (27.5 MiB), not 27.5 MB.
- Nobitex ToS: `docs/research/NOBITEX_PROTOCOL.md` §6 records it; earlier "not found" was wrong.
- docs/v2 missing paths: 9 cited code paths (7 under `src/arbitrage`, 2 under `tests`).
- Reviewer's claim that RDNT is not named in `tests/test_data_quality.py` is not correct: the test asserts `QUARANTINED_CROSS_RATE:RDNT` by name. No change.

Open question added: why does the PUMP route return to 92.48 at 10 s? Needs a per-leg trace before any interpretation.
- D-27 (R-2, 2026-11-21): freshness on the hunter path. `hunt_opportunities` and `run_paper_hunt` pass `now_ms` and `max_book_age_ms` (HUNT_MAX_BOOK_AGE_MS = 30 s, matches the liveness default; choice UNVERIFIED). The USDTIRT reference of the cross-rate guard must be present, VALID and fresh, else every route is rejected (MARKET_UNTRUSTED or STALE_ORDERBOOK:USDTIRT). Found by review: the reference was read for routes that do not contain it, with no freshness check. Tests: 337 passed.
- D-28 (R-3, 2026-11-21): price-jump hold and denomination exclusion. A valid mid move above 5% between observations holds the market for 3 observations (PRICE_JUMP_HOLD). Symbols with 1K_ or 1M_ prefixes are excluded until their scale is verified (DENOMINATION_UNVERIFIED in the gate; policy rejection in discovery). Measured on the recording (RECORDED): largest move 2.8%; zero moves above 5%, so the hold has no evidence on this file; 1K_/1M_ markets are present. Tests: 344 passed.
- D-29 (R-5, 2026-11-21): `apply_plan` atomicity defect found by a new test: balances were checked up front but committed route by route, so a bad route midway left earlier routes applied. Fixed: every route is validated before any commit. Paper-only regression guard added (no non-GET method, no key or signing pattern, no environment secret read, no order or withdrawal endpoint, one allowed host). Plan_best checked against brute force on 40 seeded instances. Tests: 407 passed.
- D-30 (R-1 and R-4, 2026-11-21): risk controls mandatory in the paper runner (refused without RunControls unless ungated=True); losing candidates beyond the cycle-loss ratio are denied with CYCLE_LOSS_LIMIT (previously unreachable). Bug fixes from review: ledger invariants and validated load; atomic save; sizing grid clamped to bounds; missing book reported as INVALID_ROUTE; backwards clock is not liveness; history capped; REST budget on by default; 429 without backOff waits 1 s; transport and parse errors are REST errors; audit log fsync. Each fix has a regression test.
- D-30 correction (2026-11-21, after independent review): D-30 overstated control coverage. `RunControls` is required only by `run_paper_session`. The hunt session (`run_hunt_session`, D-22) records and places no trades, so it has no kill switch or loss limits, and the paper ledger (`apply_plan`, E3) is not wired to any runner. Before the ledger is wired into a trading path, controls must be wired into that path too. Also: `realized_today` and `consecutive_failures` are caller-supplied constants in `run_paper_session`; nothing updates them during a session.
- D-31 (follow-up to review, 2026-11-21): recorder `_fetch` counts a truncated body (IncompleteRead) as a transport failure and waits at least 1 s on a 429 without backOff (same helpers as the REST client). Ledger `load` rejects a balance that does not equal start plus realized PnL; `save` fsyncs before the atomic replace. Cross-rate tolerance: the spread-derived band is capped at 5% (`MAX_SPREAD_BAND`), so the tolerance is at most 10% with the default 5% guard. Before the cap, 20% spreads widened it to about 35%. Effect: a wide-spread book whose mid is more than 10% off is now rejected (one test changed accordingly). Tests: 411 passed.
- Known limits, recorded and not fixed: the price-jump hold compares each mid with the previous observation, so slow drift (for example 30 steps of +1%) is not held; the denomination exclusion checks the `1K_`/`1M_` prefixes only (other scale conventions UNVERIFIED); `hunt_opportunities` defaults `now_ms=None`, which skips the age check for direct callers (`run_paper_hunt` passes it).
- D-32 (final replay, 2026-11-21): `analysis/hunt_record_2026-11-21_final.jsonl` is the 60-snapshot replay with the final code (R-1 to R-6 and follow-ups). Compared with the D-21 baseline (`hunt_record_2026-11-21.jsonl`): 60 of 60 snapshots have identical route ids; best unit-free returns unchanged (IRT 1.245%, USDT 1.212%); no route uses a 1K_/1M_ market; RDNT 0 routes. Two differences, both expected: (1) the denomination gate removes 10 multiplier markets, so cycle enumeration drops from about 107,184 to about 103,500 per snapshot (for example 108,112 -> 103,512 on snapshot 2 with the same market list); (2) the Decimal sizing grid changes amounts at the 1e-15 level (max relative net-profit difference 7e-10) and removes the float overshoot in `capacity`. The jump hold never fired on this recording. Baseline file is kept unchanged.

