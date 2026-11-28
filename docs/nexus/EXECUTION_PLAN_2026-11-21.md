# NEXUS execution plan — LUNA (2026-11-21)

> SUPERSEDED IN PART (2026-11-28). Placeholder constraints and the 0.1% fee in this record were replaced. Current rules: `docs/nexus/RULES_CONSOLIDATED_2026-11-28.md`; current status: `docs/nexus/STATUS.md`. Kept as a dated record.

Governance: NEXUS v4.2. Gate: G3 for anything that could touch real money or keys; G2 for paper work.
Decision supported: whether LUNA can move from paper research to a reviewed executability study.
**No profit claim. No live trading. No order, cancel or withdrawal code.** Paper only.

## 1. Evidence status (what is actually established)
- Data: one recording, 333.8 s, 60 snapshots. Nothing longer exists in the repo.
- Engine: discovery, depth sizing, cross-rate guard, gate, planner, hunt session, recorder — tested (309 passed, 0 xfail).
- Fee: 0.1% is a placeholder; public docs publish no schedule. UNVERIFIED.
- Symbol constraints (step, minimum, minimum notional): placeholder. UNVERIFIED.
- RDNT: cross-rate −46.1% in all 60 snapshots (persistent). Books: RDNTUSDT has one bid level and about 21% spread, so the mid-price is unreliable. **Hypothesis, not established.** The feed gate quarantines RDNT at the last snapshot.

## 2. Execution steps (ordered)
| # | Step | Owner | Gate | Exit criterion | Status |
|---|---|---|---|---|---|
| E1 | Spread/liquidity check on mid-price used by the cross-rate monitor | Assistant | G2 | Test: wide-spread book does not feed quarantine; RDNT case reproduced | Done (D-26) |
| E2 | Paper portfolio ledger: balances in rial and USDT, positions, realized and unrealized PnL, fees | Assistant | G2 | Tests: a paper fill reduces source and adds target; PnL reconciles | Done (D-24; unrealized PnL and positions not built) |
| E3 | Attach hunter to paper session with the portfolio ledger (paper only) | Assistant | G2 | End-to-end test on synthetic data | Done (D-25) |
| E4 | Recorder for long runs with compact storage (see §4) | Assistant + user runs it | G2 | Storage estimate met; replay reads it | To do |
| E5 | User records 3–6 h, then ≥30 days | User | — | Files delivered | Needs user action |
| E6 | Full-window replay with fee grid 0 / 0.1% / 0.2% / 0.35% | Assistant | G2 | Per-day evidence, persistence report, REPLAYED labels | Blocked by E5 |
| E7 | Fee and constraints verified from Nobitex or account data | User | G3 | Verified values replace placeholders | Needs user action |
| E8 | Dashboard (paper, data status, evidence) | Assistant | G2 | Shows real data only; see §3 | After E2, E6 |
| E9 | PR #5 to `main`: resolve three conflicts, then merge | User approves | G3 | CI green on `main` | Needs your decision |
| E10 | API key connection (read-only balances) | User + new approval | G3 | See §3.2 | **Not started** (conflicts with project rule: no keys) |
| E11 | Live trading | Out of scope | — | Not planned | Cancelled (D-08) |

## 3. Dashboard specification (built after E2 and E6)
### 3.1 Sections
1. **Data status:** recording start and end, days covered, snapshot count, gaps, percent of time each market is live.
2. **Opportunities:** per snapshot best routes per origin (from the hunt record), return, net, amount, persistence in snapshots.
3. **Paper portfolio:** balance per asset (rial and USDT), open positions, realized and unrealized PnL, fees paid, equity curve.
4. **Gates and rejections:** counts by reason (warm-up, quarantine, guard, depth, minimum), so the user sees what was blocked and why.
5. **Evidence labels:** every number tagged RECORDED, REPLAYED or UNVERIFIED (fee and constraints).

### 3.2 API key connection (conflict with a hard rule)
The project rule set at the start says: no API keys, no orders, no withdrawals. A dashboard that holds a key, even read-only, changes that boundary. I will **not** build it without your explicit decision. If you approve, the design would be: read-only key only, stored in environment variables, never logged, no order code path, balances shown with a clear "live account" label, and a separate G3 review.

### 3.3 Paper trading
Paper trading uses the same ledger as E2 and the same gates. It never calls an exchange order method.

## 4. Data volume (measured)
- The recording is 28.8 MB for 60 snapshots: about 480 KB per snapshot.
- At the recorder's 5 s interval: about 17,280 snapshots per day, about **8.3 GB per day** raw, about **249 GB per 30 days**. Raw JSON is not feasible for one month.
- Required: compact storage (store only top levels, compress, and write deltas when content changes). Target to be set after measuring a compressed sample. Until then, one month is not achievable with the current recorder.

## 5. Decisions needed from you
1. **API key:** keep the rule (no keys), or approve a read-only design under G3?
2. **PR #5:** approve merging `main` into the feature branch with conflict resolution, or keep PR open?
3. **Objective:** maximise absolute profit per snapshot (current) or return per unit of capital?
4. **USDT capital:** keep 36.82 USDT (equivalent to 100,000,000 rial), or set another amount?
5. **Storage:** approve a compact recording format (changes the recorder output), and whether you accept a month-long run on your machine.

## 6. Stop rules
- No profit wording before E6 passes with REPLAYED evidence and verified fee (E7).
- Any step that changes behaviour waits for approval, except tests and documentation.
- If E6 accepts no route after fee, stop and report; do not add features to rescue it.
