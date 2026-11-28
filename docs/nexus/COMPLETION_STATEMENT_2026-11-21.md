# NEXUS completion statement — LUNA paper pipeline (2026-11-21)

> SUPERSEDED IN PART (2026-11-28). Placeholder constraints and the 0.1% fee in this record were replaced. Current rules: `docs/nexus/RULES_CONSOLIDATED_2026-11-28.md`; current status: `docs/nexus/STATUS.md`. Kept as a dated record.

Governance: NEXUS v4.2, G2 project. Decision supported: whether LUNA has enough evidence to move to an executability review. **No profit claim is made.**
Branch: `mvp/paper-pipeline`. Test count and gate status: see `docs/nexus/STATUS.md`. PR #5 to `main` is open and not merged.

## 1. Done (verified in code and tests)
- Two-hub policy (IRT, USDT), max 4 legs; origin-anchored cycles (D-01, D-04, D-10).
- Price units: API IRT prices are rial, no conversion (D-12).
- Net profit ranked within one origin; origins merged by return (D-14).
- Enumeration restricted to configured origins; identical output (D-14).
- Per-origin capital grids (D-15).
- Constrained gate floors legs to quantity step; residuals never profit (D-16, D5).
- Paper feed gate: fail-closed warm-up, liveness, cross-rate quarantine; explicit opt-out (D-17, S4).
- Buy-side Decimal residue fixed; false INSUFFICIENT_DEPTH removed (D-18).
- Depth-sized entry (opt-in), true depth capacity, lossless top-of-book pre-filter (D-19).
- Minimum entry bound (100,000 toman = 1,000,000 rial for IRT) and one-per-origin planner (D-20).

## 2. Not done, with owner
| Item | Owner | Blocks |
|---|---|---|
| Recording 3–6 h (S1) | User | Any replay conclusion, any 24 h figure |
| Trading fee confirmed (S7) | User / Nobitex | Profit wording; 0.1% is a placeholder |
| Quantity step, minimum quantity, minimum notional confirmed (S7) | User / Nobitex | Real sizing and minimum entry |
| RDNT cross-rate outlier: recorded ≈ −46% (RECORDED); root cause not established | Assistant (read-only) | Figures of −48%, +55% and 8.9 M rial in an earlier draft are not reproduced and are withdrawn |
| Sizing objective: absolute profit vs ROI | User | Choice of route size |
| `plan_concurrent` wired into `run_paper_session` | Assistant, needs approval | End-to-end paper run with concurrency |
| Merge PR #5 into `main` (I4) | User | `main` is red today; CI state on PR not checked |
| Latency per leg (M-11), partial fills and queue (M-14), unwind | Assistant, needs live timing or user data | Executability |
| WebSocket feed (I3) | Deferred | Trigger: a recorded frame from the user |
| Chaining beyond 4 legs (S8) | Deferred | Trigger: a 4-leg replay that shows value |
| Terms of service for automated use | User (legal review) | Interpretation only; not legal advice |

## 3. Acceptance status
- Code acceptance: met for the items in section 1 (tests and audit records).
- Evidence acceptance: **not met**. One recording of 334 s; no replay over a full window; fee and constraints unverified.
- Profit claim: **not permitted**. Any figure per time window (for example 24 h) requires S1 data and a turnover model.

## 4. Residual risks (register)
- R-data: single short recording; cross-rate outliers (RDNT) may create false routes until quarantined.
- R-fee: fee assumption drives the sign of every result.
- R-depth-time: depth is one snapshot; opportunities may not persist for the time needed to fill all legs.
- R-concurrency: five disjoint routes in flight means fifteen orders; interference is only ruled out by market disjointness, not by latency measurement.
- R-capital: at 100,000,000 rial the planner deploys ~0.2% of capital on the last snapshot; capital is not the constraint, depth is.

## 5. Next action
1. User decides the sizing objective and approves the RDNT check (read-only).
2. User provides the S1 recording and, if possible, the official fee and constraints.
3. Assistant wires `plan_concurrent` into the paper session on approval, then replays the full window.
