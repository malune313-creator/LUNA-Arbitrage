# NEXUS review of the LUNA project, 2026-11-29

Status: recommendation only. NEXUS does not approve, authorise, or change anything. The decision owner decides. Paper only. No keys, no orders, no withdrawals. No profit claim is made in this document.

Basis: `docs/nexus/SESSION_LOG_2026-11-29.md`, `docs/nexus/STATUS.md`, `docs/nexus/OPEN_ITEMS_2026-11-28.md`, and the Render observations recorded there.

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
