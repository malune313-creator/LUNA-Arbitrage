# LUNA — next-stage plan under NEXUS v4.2 (2026-11-21)

> SUPERSEDED IN PART (2026-11-28). Placeholder constraints and the 0.1% fee in this record were replaced. Current rules: `docs/nexus/RULES_CONSOLIDATED_2026-11-28.md`; current status: `docs/nexus/STATUS.md`. Kept as a dated record.

Scope: paper-only, Nobitex public data, IRT and USDT hubs. No profit claim until the gates in §3 pass.
Method: NEXUS v4.2 governance (G2 project) on the v4.1 methodology. Records: `docs/nexus/AUDIT_TRAIL_2026-11-21.md`.

## 1. Decision for this stage
Decide whether the paper pipeline has enough evidence to justify an executability review. The current answer is not yet: fee, constraints and latency are unverified, and the recording is one file.

## 2. Ordered steps

| # | Step | Who | Exit criterion | Status |
|---|---|---|---|---|
| S1 | Long recording (3–6 h, `python -m luna.recorder --out-dir ./recordings --interval 5`) | User (own machine; sandbox network is blocked) | Files delivered; replay runs over the full window | Needs user action |
| S2 | Replay over the full window with fee grid (0, 0.1%, 0.2%, 0.35%) and latency grid | Assistant | Per-index verdicts; persistence report; no route accepted without REPLAYED evidence | Blocked by S1 |
| S3 | Decide default hub (I6): recommendation **IRT** | DONE 2026-11-21 (D-04) | Regression test passes; config documented | Awaiting approval. Verified 2026-11-21: with `DEFAULT_HUBS = {IRR, USDT}`, a real `BTCIRT` market is rejected by `apply_market_policy` (only USDT-quoted routes survive). Fix changes `DEFAULT_HUBS` and migrates IRR-based fixtures in 28 test files; it is a contract change, so it waits for approval. |
| S4 | Enable quarantine and liveness gates by default in the paper path (recommendation: yes; fail-closed) | User approves | Tests for default path pass; opt-out explicit | DONE 2026-11-21 (D-17): `MarketFeedGate`, default required, explicit `ungated=True` opt-out. Former design conflict: design conflict found. (1) Liveness with one snapshot only re-checks what `run_paper_session` already checks (book freshness). (2) Cross-rate quarantine needs several consecutive observations; with one snapshot it quarantines nothing, which is fail-open. A faithful default needs a stateful feed object fed over time; that is a design change and needs a new approval.  Verified: `run_paper_session` does not call `filter_for_discovery`; wiring it in changes paper behavior. |
| S5 | D5 step alignment (floor legs to step in pricing) | User approves design | Strict xfail removed after tests | DONE 2026-11-21 (D-16). |
| S6 | Merge reviewed branch into `main` by PR (fixes I4) | User approves | CI green on `main` | Awaiting approval after S3–S5 |
| S7 | Fee and symbol constraints | User (account or official confirmation) | Verified values replace UNVERIFIED placeholders | Blocked on external input. Partial: observed grids measured from the recording (`analysis/observed_granularity.csv`); they are upper bounds, not official values. |
| S8 | Chaining beyond 4 legs | Deferred | Only if S2 shows 4-leg value | Deferred by trigger |

## 3. Gates before any profit wording
- Fee and constraints verified (S7). Until then, results are break-even grids only.
- A full-window replay with REPLAYED evidence (S2), reporting fee, depth, slippage and unwind loss.
- Persistence across the window, including censored runs.
- Independent review of the report (NEXUS verifier role) before any claim leaves the project.

## 4. Stop rules
- If S2 accepts no route after fee and latency, stop and report. Do not add chaining or new features to rescue the result.
- If S1 shows the hub or cross-rate behavior differs materially from the first file, reopen the affected decisions (S3, S4).
- Any step that changes behavior waits for explicit approval. Documentation and tests that do not change behavior may proceed.

## 5. What I will do next without waiting
Nothing that changes behavior. If you send the recording from S1, I will run S2 and report the results with their evidence tiers.
