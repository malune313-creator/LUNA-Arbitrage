# LUNA V2 — 14-Stage Delivery Status

> SUPERSEDED for the current MVP. Status is in `docs/nexus/STATUS.md`. This record covers the rebuild-v2 branch as of 2026-11-08.

**Date:** 2026-11-08  
**Branch:** rebuild-v2  
**Rule:** No stage is complete without documented evidence and its exit criteria.

| # | Stage | Status | Current evidence / exit gate |
|---:|---|---|---|
| 1 | System Mapping | IMPLEMENTED BUT NOT VALIDATED | SYSTEM_MAPPING.md committed; operator review and traceability pending |
| 2 | Research | IMPLEMENTED BUT NOT VALIDATED | RESEARCH_REGISTER.md records official REST/WS documentation; live contracts, fees and constraints unverified |
| 3 | Exploration | IMPLEMENTED BUT NOT VALIDATED | EXPLORATION_DECISIONS.md records provisional choices; benchmark and protocol evidence pending |
| 4 | Evaluation | IMPLEMENTED BUT NOT VALIDATED | EVALUATION.md identifies feasibility, risks and no-go gates; evidence-based reassessment pending |
| 5 | Requirements & Specification | IMPLEMENTED BUT NOT VALIDATED | REQUIREMENTS_SPECIFICATION.md contains draft testable requirements; operator approval and parameter values pending |
| 6 | Modeling | IMPLEMENTED BUT NOT VALIDATED | MATHEMATICAL_MODEL.md plus CURRENCY_AND_CYCLE_CONTRACT.md define conversion, IRR reporting contract and 3–5 leg cycle rules; runtime IRR normalization and fee semantics pending |
| 7 | Architecture Design | IMPLEMENTED BUT NOT VALIDATED | ARCHITECTURE.md defines modular boundaries; prototype/failure-injection validation pending |
| 8 | Engineering | IMPLEMENTED BUT NOT VALIDATED | Initial package, Decimal order-book model, depth conversion primitives, deterministic 3–5 leg cycle finder, fee-aware cycle pricing, snapshot-scoped opportunity identity, market graph and strict normalized market registry; market registry implementation/test/docs CI passed (runs 42428724277, 42428727176, 42428729680). Constraint-aware admission, slippage controls, public REST adapter, request-budget guard and SQLite paper reservations implemented. Atomic multi-asset reservation batches implemented and validated; implementation, tests and documentation CI runs 42429479032, 42429481555 and 42429484001 passed. Deterministic paper risk gate and transactional integration with multi-asset reservations passed CI; corrected full suite passed on run 42429742465. Durable paper cycle lifecycle implementation, tests and docs passed CI (runs 42430026681, 42430029780 and 42430033058). Atomic paper settlement implementation, tests and docs passed CI (runs 42430088930, 42430098047 and 42430105799). Realized-P&L classification is committed and awaiting CI (runs 42430131883, 42430134018 and 42430136902). |
| 9 | Validation | NOT IMPLEMENTED | Requires local/CI test results, contract tests, static checks and independent review |
| 10 | Problem Diagnosis & Resolution | NOT IMPLEMENTED | Requires defect register, root-cause analysis and regression evidence |
| 11 | Integration & System Testing | NOT IMPLEMENTED | Requires end-to-end public feed → synchronized books → scan → risk → paper execution → archive/replay tests |
| 12 | Optimization | NOT IMPLEMENTED | Requires representative workload benchmarks and measured bottlenecks |
| 13 | Completion & Release | NOT IMPLEMENTED | Requires release gates, clean install, tagged paper-only release, release notes and rollback |
| 14 | Monitoring & Maintenance | NOT IMPLEMENTED | Requires health metrics, alerts, retention, recovery, maintenance and incident runbooks |

## Current implementation slice
- Freshness-gated cycle pricing wrapper passed implementation, test and documentation CI (runs 42427337694, 42427339715, 42427342123).
- Spread and visible base-depth liquidity screen passed implementation and test CI (runs 42427372017, 42427373788); documentation CI run 42427376445 passed.
- Combined cycle admission pipeline (freshness → liquidity → depth-aware pricing) passed implementation and test CI (runs 42427390751 and 42427394494).
- Constraint-aware admission requires explicit market rules and checks gross base quantity step, minimum base quantity and quote notional; implementation CI passed (run 42427565197). The first fixture failure was diagnosed as an exactly divisible test quantity and corrected in commit 0654e8daf9fee0e18fe9323d06e315032551d799; corrected test CI passed (run 42427606947).
- Visible-book slippage estimator calculates VWAP deviation from midpoint in BPS; implementation CI passed (run 42427633655), Decimal expectation tests passed (run 42427642367), and the corrected end-to-end admission regression passed (run 42427705136).
- Read-only Nobitex REST v3 order-book client and parser tests passed CI (runs 42427976815 and 42427980103); documentation passed (run 42427982390). The client supports an injectable sliding-window request budget; implementation and budget tests passed CI (runs 42427999602, 42428001509, 42428008077).
- SQLite-backed paper portfolio uses Decimal text storage, BEGIN IMMEDIATE, idempotent single-asset reservations, deterministic connection cleanup and persistence across reopen; CI runs 42428046231, 42428048460, 42428060413, 42428070259 passed. Strict normalized market registry implementation, tests and docs passed CI (runs 42428724277, 42428727176, 42428729680). Atomic multi-asset reservation batches validate all assets in one transaction, reject duplicate/reused IDs and roll back every asset if any balance is insufficient; implementation/test/docs CI runs 42429479032, 42429481555 and 42429484001 passed. A deterministic paper risk gate now checks per-cycle capital, aggregate reserved capital, active-cycle count and explicit per-asset limits; missing policy or missing asset caps return HOLD. Risk implementation and transactional integration passed CI on run 42429742465. Durable cycle lifecycle passed CI (runs 42430026681, 42430029780, 42430033058). Atomic signed-delta paper settlement passed CI (runs 42430088930, 42430098047, 42430105799). Realized-P&L classification passed CI (runs 42430131883, 42430134018, 42430136902).
- Deterministic order-book freshness and cross-book exchange-timestamp skew gate; explicit thresholds and injected clock; tests passed CI (implementation run 42426939845, test run 42426942293, documentation run 42426944401).
- Python package metadata and test configuration.
- Decimal-based immutable order-book model and public payload parser.
- Depth-aware buy-base and sell-base conversion primitives.
- Unit tests for conversion, depth exhaustion and invalid books.
- GitHub Actions test workflow for the rebuild-v2 branch.

## Important validation note
The order-book/conversion baseline has previously passed CI on commit dac11f3f0bac370d026074d7c2b2a3627330a829. Cycle discovery and its tests passed CI (runs 42426494808 and 42426496258). The initial cycle-pricing implementation and tests passed CI (runs 42426573423 and 42426576422). Opportunity identity and re-entry tests passed CI (runs 42426602116 and 42426604251). Market graph builder implementation, tests and documentation passed CI (runs 42426622363, 42426624543, 42426626525). Decimal market precision/minimum-order implementation, tests and documentation are committed; Implementation run 42426727746 passed. Test run 42426730349 exposed a test-fixture defect: the supposed quantity-minimum case actually violated minimum notional first (30 passed, 1 failed). The fixture was corrected in commit 9b2eef2b6949c19af7b5d9001566b1bc01e17029; corrected tests and status documentation passed CI (runs 42426800833 and 42426806902). Fee support is intentionally limited to proportional fees deducted from each leg's output asset. Explicit market quantity-step/minimum checks are now wired into the strict paper-admission path; price_tick remains intentionally unused for market-order book consumption pending side-aware limit-order semantics. Visible-book slippage is implemented and being integrated. Verified Nobitex fee semantics, latency/partial-fill risk, settlement/P&L accounting and stateful paper execution are not yet implemented. Multi-asset atomic paper reservation batches passed CI. The deterministic risk gate and transactional portfolio integration are CI-validated (run 42429742465). The durable cycle lifecycle and atomic paper settlement are CI-validated. Realized-P&L classification remains under CI validation. REST adapter has not been tested against the live exchange from the deployment network. Do not treat a commit as a passing test.

## Next execution order
1. Complete CI validation of the deterministic risk gate and correct any regression.
2. Add portfolio-backed exposure snapshots and integrate risk admission with atomic reservation so the sequence is race-safe.
3. Implement verified Nobitex market metadata discovery; unknown fee/precision values remain ineligible.
4. Implement WebSocket adapter only after protocol framing and snapshot/resync behavior are evidenced by official docs and contract tests.
5. Build durable paper cycle state machine for partial fills, rejects, cancels, residual exposure, settlement and recovery.
6. Add historical order-book recording/replay, backtesting, integration tests, measured optimization, dashboard, monitoring and paper-only release gates.
