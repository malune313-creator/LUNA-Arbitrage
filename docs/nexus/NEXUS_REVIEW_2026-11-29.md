# NEXUS review of the LUNA project, 2026-11-29

Status: recommendation only. NEXUS does not approve, authorise, or change anything. The decision owner decides. Paper only. No keys, no orders, no withdrawals. No profit claim is made in this document.

Basis: `docs/nexus/SESSION_LOG_2026-11-29.md`, `docs/nexus/STATUS.md`, `docs/nexus/OPEN_ITEMS_2026-11-28.md`, and the Render observations recorded there.


## Integrated design and current baseline

The [engine contracts and staged implementation plan](../v2/ARCHITECTURE.md#13-nexus-design-and-migration-on-the-current-luna-pipeline) apply the NEXUS redesign to the existing LUNA pipeline. [PR #9](https://github.com/malune313-creator/LUNA-Arbitrage/pull/9) integrated the reviewed pipeline into main. [CI](https://github.com/malune313-creator/LUNA-Arbitrage/actions/runs/46537197035) passed on Python 3.12 and 3.13 against the same contents. The earlier checkpoints below retain their original scope and date.

## Follow-up review, 2026-11-30

Review method: [NEXUS v4.2](../../skills/nexus-v4.2/SKILL.md). Scope: evidence review and a staged paper-mode startup plan. Deployment and runtime checks are pending. Sections 1–10 below preserve the 2026-11-29 record.

### Findings and evidence

- **Repository:** `mvp/paper-pipeline` was at [13529e7](https://github.com/malune313-creator/LUNA-Arbitrage/commit/13529e7) during this review. The funnel logger, replay runner and focused tests exist at that revision. The runner compares a verified-rules universe and a placeholder-constraints screening universe. The latter is suitable for diagnostics only. The existing tests cover labels, counts and JSONL output. Decision parity and per-cycle lifetime measurement still need evidence.
- **Validation:** [STATUS.md](STATUS.md) reports 642 tests passed on an earlier revision. This review did not rerun tests, and the GitHub workflow lookup returned no runs for `13529e7`. The current tip's test result and current Render health remain unverified. Feed observations below come from the historical session log.
- **Integration:** [PR #5](https://github.com/malune313-creator/LUNA-Arbitrage/pull/5) remains open. [PR #8](https://github.com/malune313-creator/LUNA-Arbitrage/pull/8) has a successful CI run on its own head and remains open. Its broader graph and metadata changes are separate from the current paper baseline.
- **Constraint:** Recorded rules evidence still leaves zero eligible markets on the primary path. Owner-confirmed mappings and public options are inputs to verification. They do not by themselves establish a complete, activated rules set. Synthetic simulation uses virtual capital and can validate the application flow. Profitability and readiness for real funds remain unverified.

### Execution checkpoint, 2026-11-30

- The direct Git connection failed at the Cloud proxy. The GitHub connector retrieved 195 selected files from `13529e7` using the changed-file inventory for PR #5. This inventory is not a full Git checkout.
- Python 3.12.14 is available. `pytest` is absent, the direct PyPI probe failed at the proxy, and the network-enabled retry was interrupted. Full tests and simulator startup were not run in that attempt. Render was not changed.
- Continue with file integrity, static checks and dependency verification in the isolated copy. Record each result before claiming readiness.

### File verification and offline execution

- Verified the contents of all 195 retrieved files against their Git blob IDs and reconstructed them in an isolated workspace. The inventory includes 62 source paths, 94 test paths and 11 tool paths. This verifies the selected files' integrity and is not an exhaustive semantic audit of the repository.
- Python 3.12.14 compiled `src`, `tests` and `tools`. All six checks in `tests/test_paper_only_guard.py` passed when called directly. The full pytest suite remains pending because the configured package source provided no pytest distribution.
- The offline simulator processed 30 generated snapshots in each of the baseline and gated modes. Both modes applied zero trades and preserved opening balances. This is a synthetic smoke check.
- The full-run tool's preflight, compile and rules checks passed with the existing owner rules file and returned zero executable markets. The runner now reports `tests_skipped` in JSON and `SKIPPED` in the summary when tests are bypassed. Both outputs were verified on a partial run. [Reporting fix](https://github.com/malune313-creator/LUNA-Arbitrage/commit/47139e944d4a8e4a8fb5ab9b933f23fb2c079581).
- Dashboard startup, advancing market snapshots, Render health and real-feed validation remain pending.

### NEXUS review of market-data gaps

| Gap | Evidence and action |
|---|---|
| Freshness at decision time | The previous gate checked the poll timestamp. WebSocket books arrive independently and a nearly expired leg could pass after processing. The paper gate now checks each route leg's local receive timestamp with the existing inclusive 5,000 ms limit. Rejections record the symbol, measured age and reason. [Code change](https://github.com/malune313-creator/LUNA-Arbitrage/commit/77ae67ad80bf4cc1a10b0c12c192b753c770725f). |
| Transport and processing latency | Local book age includes time since receipt. To characterize the feed, capture transport timing and receive-to-ready/decision timing with a monotonic clock. Use exchange timestamps for one-way estimates only after verifying their semantics and clock alignment. |
| Volume, depth and slippage | Captured bid/ask levels allow a snapshot-based depth estimate. Measure coverage and depth on a retained recording. Use timed replay to quantify book movement between legs. Actual fill rates remain unverified. |
| Tick, step and order minimums | Obtain dated market rules or operator-confirmed evidence and exercise the existing rules loader with that input. Markets with incomplete evidence remain gated. |
| Fee rate and deducted asset | Obtain dated evidence for the effective account tier, the rate unit and the deduction asset. PR #8 has parsing and provenance work on its own branch. Base-tier assumptions remain appropriate only for labeled analysis. |

Verification: compileall passed. Direct execution of the mixed-age WebSocket regression and both 5,000/5,001 ms boundary tests passed, as did six paper-only checks. The full pytest suite and real-feed verification remain pending. The changes are on the review branch.

### Follow-up code review

- The WebSocket feed now processes each newline-delimited message in a frame separately, replies to batched keepalives, and records the same receive timestamp for the frame's books.
- The market rules loader now excludes malformed document shapes, rows and verification values without losing subsequent valid rows. Verification and owner-activation requirements still apply.
- The public WebSocket recorder reports publication frame counts, records initial connection budget exhaustion and exits unsuccessfully with no publication frames. A successful exit indicates receipt of at least one publication. Duration and per-market coverage must be verified from the recording.
- Python compilation, focused rules and WebSocket assertions, a simulated recorder connection failure and all six Paper Only checks passed. The full pytest suite and real-feed verification remain pending. The offline review covered the relevant runtime and recorder paths and does not certify every repository file.

### Engine-by-engine review

| Engine | Review and checks |
|---|---|
| Feed and validation | Reviewed local timestamps, market-rule admission and book validity alongside the earlier WebSocket fixes. 35 direct checks passed. Current live feed coverage remains unverified. |
| Graph, cycles and selection | Reviewed origin-specific route identity, bounded simple cycles, unit-aware ranking and non-overlap. 31 direct checks passed. The wider graph work in PR #8 remains separate. |
| Depth, conversion and pricing | Reviewed bid/ask traversal, fee deduction, quantity-step flooring and residual exclusion. The conversion primitives now reject non-finite quantities before comparison. 33 direct checks passed. Actual account fee metadata remains unverified. |
| Execution evaluation and replay | Replay now uses local receive time and receive-ordered history so it cannot use a delayed book before arrival. Cross-origin replay ranking uses return ratios with stable route-ID ties. The delayed-book regression and 26 other direct checks passed. |
| Risk and admission controls | Reviewed reservation limits, paper controls, recurrence and slippage boundaries. 28 direct checks passed. Fixture-dependent risk controls checks were outside this run. |
| Portfolio, ledger and settlement | 42 direct checks passed, covering available balances, paper cycle transitions, accounting and settlement. Open finding: the separate SQLite settlement flow can leave a nonterminal cycle if interrupted between portfolio settlement and P&L recording. Safe recovery requires testing interruption and retries at all write boundaries. |

Verification: Python compilation and 196 selected assertions passed via a direct local runner. Parametrized tests and tests requiring unsupported fixtures were excluded. The full pytest run, live-feed validation, and deployment remain pending.

### Startup plan and acceptance checks

| Order | Work | Acceptance check |
|---|---|---|
| 1 | Verify the paper baseline at the pinned revision in an isolated workspace. Run the full suite, compile check and existing paper-only guard. | Record the commit and actual outputs. Investigate failures before using the build. |
| 2 | Start the isolated paper simulator with separate state. Check the process, read-only dashboard and data path. | Check `/healthz` and `/readyz` independently where supported, confirm the dashboard labels and check that snapshot timestamps advance. Record access or feed failures explicitly. |
| 3 | Before an operator-facing Render restart, confirm the dashboard token has been rotated and preserve any needed ledger or recordings. Check both services independently if a Render release is undertaken. | Record service and revision, health and readiness, timestamps, and whether state survived. Keep the primary service gated while its rules are incomplete. |
| 4 | Run the existing funnel against a retained public recording, then capture a week of data on stable storage. Extend per-cycle measurement only where the funnel cannot answer freshness or lifetime questions. | Record duration and gaps, recording hash, rule provenance and rejection counts. Compare both evidence modes with their labels intact. Use a parity check for any new logging. |

Review decision: proceed to isolated paper-mode verification when implementation starts. Real-data validation and primary paper execution remain gated by verified market rules and usable recordings. This review provides no evidence of positive net returns.

## 1. Goal and baseline

- Goal (project charter): a deterministic, risk-controlled, paper-only triangular-arbitrage research system for Nobitex spot markets. Real trading stays gated by independent review and owner approval.
- Baseline in use: `mvp/paper-pipeline`, commit `5fb3dc9` at the time of writing, 642 tests passing, full run passing.

## 2. Current position in the 14-stage lifecycle

Stage 8 (engineering) is partly complete. Stage 9 (validation against real market data) has not started: there is no verified rules file and no week of recorded data. Stage 11 (integration on the real feed) is partly observed: the feed runs and the data path is observed in logs. Stages 12 to 14 are not reached.

## 3. What is done (observed or tested)

- Public feed over WebSocket: about 150 to 170 fresh books per poll, USDTIRT reference valid (`OBSERVED`).
- Fail-closed rules gate: no market is executable while tick, step, min quantity are not verified (`OBSERVED`, `TESTED`).
- Freshness 5 s wired on both the hunt and decision time (owner-approved, `TESTED`).
- Cooldown default 0 and minimum-edge gate default 0 (owner decision, `TESTED`).
- Simulation (`luna-sim`): live public feed, labelled synthetic rules, virtual capital. Its badge now reads PAPER ONLY (`3fafba9`).
- Watchdog and heartbeat for the simulation (`f4ddfa9`, `TESTED`). No stall reported since the watchdog was deployed.

## 4. What is not done (blocking)

| Blocker | Owner or operator | Why it matters |
|---|---|---|
| Verified tick, step, min quantity per market | Owner / operator | No executable market; no paper trade on the mvp path |
| Slippage and recurrence values | Owner | Gates cannot be wired in the mvp path without them |
| Persistent storage for the paper ledger and recordings | Owner | `/tmp` is erased on each deploy; a one-week dataset is impossible without it |
| One week of recorded public data | Operator | No evidence base for freshness, lifetime or fee questions |
| Live Nobitex check from an operator network | Operator (`probe.py`) | Sandbox cannot reach Nobitex; no live verification exists yet |
| Rotation of the dashboard token | Owner | Token was pasted into the chat twice on 2026-11-29 |

## 5. Evidence on opportunity (what the data says now)

- No route with positive net profit in any snapshot reviewed on 2026-11-29. No paper trade has been applied.
- Rejection reasons seen: `STALE_ORDERBOOK`, `NEGATIVE_NET_PROFIT`, `CROSS_RATE_UNCONFIRMED`.
- Structural limits found today:
  - On the mvp path, the market universe is the set of markets with verified rules. With none, the universe is empty.
  - On the simulation, the universe is the ~7 markets in the synthetic rules list, although 120 to 190 books are fresh.
  - Fees of 0.25 % (IRT) and 0.13 % (USDT) per leg make a 3-leg cycle cost roughly 0.39 % to 0.75 %. A gross spread below that is rejected as negative. The gross spread distribution has not been measured.
- Freshness 5 s versus 8 s: not decidable from current data. Raising the window increases the risk of acting on a stale price. Do not change it without measured evidence.

## 6. Risks

1. **Unexplained silence and deploy timeout (14:04 and 16:05 to 16:58 UTC).** Cause not determined. Hypotheses only. The watchdog is the instrument for the next occurrence.
2. **Exposed token.** Must be rotated.
3. **Auto-deploy on push.** Every push to `mvp/paper-pipeline` redeploys both services and erases `/tmp`. Documentation pushes have the same effect. The paper ledger and any recordings are lost each time.
4. **Plan and availability.** `luna-arbitrage-mvp` is on the free plan and was silent. `luna-sim` moved to `1c-2g`. The workspace plan was seen only in a screenshot.
5. **Misreading simulation output as evidence.** The simulation uses synthetic rules. Its results are not market evidence and must be labelled as such in every report.
6. **Process risk on my side.** Earlier in this session I made statements that later needed correction (plan status, cause of silence, badge). They are recorded in the session log. Future statements must be tagged OBSERVED, TESTED, OWNER or HYPOTHESIS.

## 7. Drift check

- Scope: still within paper-only scope. No futures, margin, or live execution has been added. The futures intake is recorded as out of scope.
- Route: the project has moved from "make the rules executable" toward "make the simulation trade". This is acceptable as a paper goal, but it must not be presented as progress toward live readiness until the blockers in section 4 are cleared.
- Gates: no gate has been relaxed. Freshness, cooldown and minimum edge are unchanged in substance.

## 8. Recommendations (for the owner to decide)

Ordered by what unblocks the most:

1. **Rotate the simulation token** in Render, then use the new value only in the browser address bar.
2. **Decide persistent storage** (paid persistent disk for the worker or the simulation, or a laptop recorder). Without it, no dataset survives a deploy.
3. **Start a week of recording**, by the operator, on a stable host. Retention window: owner decides. Data stays out of the repository.
4. **Decide the slippage and recurrence values**, with the date and the reason. Until then the gates stay unwired on the mvp path.
5. **Decide the plan for `luna-arbitrage-mvp`** (keep free and accept sleep, pay for an always-on instance, or retire it for now).
6. **Decide `healthCheckPath = /healthz`** in Render. The endpoint already exists in code.
7. **Choose a deploy policy for documentation and test-only pushes** (for example, batch them, or pause pushes while the paper ledger is being measured).

Not recommended now:

- Changing the freshness window (5 s to 8 s) before the measurement recorder exists.
- Lowering the minimum edge to create activity. A threshold does not create opportunities.
- Wiring any gate on invented values.
- Presenting simulation or backtest numbers as profit.

## 9. Next action

Primary: owner completes items 1 and 2 above. The next engineering step after that is the per-cycle measurement recorder (fields: cycle id, book ages at fetch and at decision, gross and net, decision reason), with a read-only analysis script that answers the freshness and cycle-lifetime questions. That recorder changes logging only and must be tested to show no decision changes.

## 10. What NEXUS cannot do here

- It cannot approve paper or live trading.
- It cannot choose slippage or recurrence values.
- It cannot verify Nobitex rules from this sandbox.
- Real-money trading remains blocked until independent review by an accountable qualified person and owner approval are documented.

