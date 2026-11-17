# LUNA Engineering Execution Policy

Version: 1.2
Adopted: 2026-11-15
Applies to: all four project phases and every subsystem, adapter, engine, and operational component.

## 1. Engineering mandate

LUNA is developed as a deterministic, testable, observable software system. Work is not considered complete because code was written, a mock passed, a probe connected once, or a document was produced. Every subsystem must pass the lifecycle and evidence gates in this policy.

The 14-stage method is mandatory:

System Mapping -> Research -> Exploration -> Evaluation -> Requirements & Specification -> Modeling -> Architecture Design -> Engineering -> Validation -> Problem Diagnosis & Resolution -> Integration & System Testing -> Optimization -> Completion & Release -> Monitoring & Maintenance.

Stages are iterative, not ceremonial. A failed gate returns the work to the earliest affected stage. No stage may be silently skipped.

## 2. Four macro phases and dependency rule

1. Phase 1 — Exchange Connectivity & Trusted Market Data.
2. Phase 2 — Deterministic Arbitrage Detection.
3. Phase 3 — Profit, Risk, Backtesting & Simulation.
4. Phase 4 — Execution, Operations & Controlled Release.

A phase is not opened for implementation until its predecessor's exit gate is signed off with retained evidence. Design exploration for later phases may be documented, but it must not create hidden implementation dependencies or bypass the phase gate.

## 3. Focus rule: one bounded work package at a time

At any time, maintain:
- one active subsystem/work package;
- one explicit engineering objective;
- a bounded list of acceptance criteria;
- a known set of dependencies and blockers.

Do not spread implementation across several unfinished subsystems. Finish the active package through tests, documentation, and issue-register updates before selecting the next package. Parallel work is permitted only for independent research or test execution that cannot mutate shared implementation state.

For each package, follow all 14 stages:
1. Map files, runtime boundaries, data flow, dependencies, ownership and failure modes.
2. Research authoritative vendor/API documents, protocol specifications and reproducible observations. Record source URLs, retrieval date and confidence.
3. Explore viable implementation alternatives, including failure and recovery behavior.
4. Evaluate trade-offs using explicit criteria: correctness, availability, security, maintainability, performance and operational cost.
5. Specify functional/non-functional requirements and measurable acceptance criteria.
6. Model schemas, state machines, timing, idempotency, concurrency and failure transitions.
7. Design interfaces, contracts, isolation boundaries and deployment assumptions.
8. Implement the smallest coherent change with focused commits.
9. Validate input/output semantics, invariants, bounds and error behavior.
10. Diagnose failures to root cause; fix and add regression tests.
11. Run component, integration, fault-injection and where applicable live read-only tests.
12. Measure and optimize only after correctness; retain before/after evidence.
13. Review acceptance criteria, security, packaging, documentation and rollback; release only after approval gates.
14. Define metrics, alerts, runbooks, retention, drift detection and maintenance ownership.

## 4. Definition of Done

A work package may be marked COMPLETE only when all applicable items are true:
- Requirements and acceptance criteria are documented.
- Implementation matches the approved design and interface contracts.
- Positive, negative, boundary and failure-path tests pass.
- Integration tests cover the real boundaries between modules.
- Live tests are performed when protocol behavior cannot be established by fixtures; live tests are read-only unless Phase 4 is explicitly approved.
- Test run ID, commit SHA, command, environment and result are recorded.
- No unresolved Critical/High issue remains within the package's scope.
- Security review confirms no secrets, private endpoints or unauthorized operations were introduced.
- Operational logs, health state, metrics and recovery behavior are documented where relevant.
- Documentation and issue register match the actual code.
- Rollback/recovery procedure exists for release-affecting changes.

Otherwise use one of: NOT STARTED, IN PROGRESS, IMPLEMENTED BUT NOT VALIDATED, BLOCKED, or VERIFIED IN TEST SCOPE. Never use "complete" as a synonym for "code exists".

## 5. Evidence levels and claims

Use these evidence labels consistently:
- E0 — design or assertion only.
- E1 — static review/type/lint evidence.
- E2 — deterministic unit tests with fixtures/mocks.
- E3 — component integration tests using actual module boundaries.
- E4 — live protocol test with timestamped, sanitized evidence.
- E5 — fault-injection/recovery test against the running integration.
- E6 — sustained soak/load test with defined SLOs.

Evidence at one level does not imply a higher level. A successful unit-test workflow does not prove live connectivity, reconnect, lossless delivery, production readiness, or exchange-wide availability. All status reports must state the highest evidence level achieved and what remains unverified.

## 6. Data correctness and exchange connectivity rules

- Public market data only in Phase 1; no order placement, cancellation, private account actions or trading credentials.
- Treat each venue, symbol, access path and transport as an isolated feed identity.
- Do not assume two venues use the same units, timestamps, sequence semantics, depth, symbol format or channel behavior.
- Do not treat a transport offset as an exchange sequence unless authoritative contract evidence establishes its meaning and continuity semantics.
- On any detected loss, gap, queue overflow, stale feed, schema violation or ambiguous reconciliation, invalidate trust and stop downstream publication until a fresh baseline is reconciled.
- Preserve raw/sanitized source evidence alongside canonical normalized events where legally and operationally appropriate.
- Separate exchange event time, wall-clock receive time and monotonic elapsed time. Define venue-specific skew and freshness policy before production acceptance.
- Never silently merge inconsistent sources. Cross-path comparison requires an explicit comparability contract.
- Keep secrets out of logs, fixtures, commits and issue reports.

## 7. Deterministic trading-engine rule

All trading calculations and decisions must be deterministic, transparent and reproducible. No LLM, generative model or opaque AI decision path may decide opportunities, sizing, entry, exit, leverage or risk. Every decision must be traceable to versioned inputs, configuration, formulas and rules.

## 8. Research and source hierarchy

Prefer:
1. Current official exchange documentation and official SDK/source repositories.
2. Protocol specifications and maintained first-party libraries.
3. Reproducible live read-only observations.
4. Maintained community implementations as leads, not authoritative contracts.
5. Unverified forum/blog material only as hypotheses.

Record conflicts and uncertainty. If the official contract is unavailable, mark the relevant capability BLOCKED or UNSUPPORTED; do not invent endpoints or payload schemas.

## 9. Change management and repository controls

- Continue on `test/nobitex-live-connectivity` until the user explicitly approves another branch or merge.
- Fetch the latest file SHA before every GitHub file update.
- Keep commits small, coherent and attributable to one work package.
- Every behavior change must add or update regression tests.
- CI must run the exact tests affected by a change.
- Do not claim a test passed until the workflow is completed successfully and its logs are inspected.
- Never merge to the default branch or enable live trading without explicit user approval.
- Do not overwrite unrelated work; reconcile concurrent changes before retrying a failed update.

## 10. Four-phase exit gates

### Phase 1 — trusted connectivity
All in-scope exchanges have verified public contracts, canonical normalization, lifecycle state transitions, snapshot reconciliation, bounded recovery, queue-overflow handling, freshness/clock policy, persistence/idempotency, isolation tests, live fault recovery, soak evidence, CI, runbooks and issue closure. Unverified venue capabilities remain explicitly unsupported and cannot be represented as completed.

### Phase 2 — deterministic arbitrage detection
Canonical market graph, directed conversion paths, cycle enumeration, fee/precision/minimum-size constraints, stale-data rejection, deterministic opportunity ranking, property tests and replayable examples are complete. No order execution.

### Phase 3 — profit/risk/backtest/simulation
Net-profit model includes fees, spread, slippage, depth, precision, latency and failure probability assumptions; risk limits, historical data integrity, out-of-sample testing, simulation and reproducibility are verified. No live execution.

### Phase 4 — controlled execution and operations
Only after explicit authorization: idempotent order lifecycle, pre-trade risk checks, kill switch, exposure limits, reconciliation, partial-fill handling, safe retries, secrets management, monitoring, incident response, staged rollout and rollback are tested. Start in simulation/paper mode before any limited live deployment.

## 11. Mandatory reporting format

At the end of each work package report:
1. Active phase and subsystem.
2. 14-stage status, including any stage returned for rework.
3. Files and commits changed.
4. Requirements and acceptance criteria passed/failed.
5. Evidence level and exact CI/live run references.
6. Open issues, severity, root cause and next action.
7. What is explicitly not proven.
8. Decision: continue, rework, blocked, or eligible for phase gate review.

Do not report speculative percentage completion as a measured fact. If a percentage is requested, define the denominator and calculate only from weighted, verifiable acceptance criteria.

## 12. Current work package

Current active phase: Phase 1 — Exchange Connectivity & Trusted Market Data.
Current active subsystem: Nobitex public market-data runtime integration and live recovery validation.
Known evidence: CI run 43719011016 passed 99 tests (70 core + 12 Bitpin + 6 Nobitex bridge + 5 Nobitex runtime + 6 adapter lifecycle). Direct live probe 43719010997 verified REST/WS protocol behavior. Integrated adapter-boundary recovery probe 43719463499 passed. Live TCP tunnel fault-injection workflow 43720177586 passed, followed by three-cycle recovery workflow 43722623621 on commit 55dc7f9956e782453fa2cf83f8cdba2ff0710862. The latter closed three successive allow-listed CONNECT tunnels after real WebSocket publications; each recovery fetched a fresh REST snapshot and opened a new WS tunnel/subscription. The runtime finished LIVE_TRUSTED at connection_epoch=4 after 3 reconnects, 4 tunnels and 4 persisted canonical events. This is E5 controlled live TCP-level fault/recovery evidence.
Additional verified evidence since the original baseline:
- Half-open forwarding-stall workflow 43723052698 passed: the TCP tunnel remained open while server-to-client forwarding was paused; the runtime timed out, fetched a fresh REST snapshot, opened a second tunnel and returned LIVE_TRUSTED at epoch 2.
- Delayed CONNECT-establishment workflow 43762462212 passed: a first CONNECT response was delayed beyond the publication timeout; a later connection recovered through fresh REST/WS bootstrap.
- Local proxy process-loss/restart workflow 43866468866 passed on commit a2ffae72a8017437c6d33c70ff5816e034c20f2e. The local listener and active tunnels were terminated after a real publication, then the listener restarted on the same port. Inspected logs show LIVE_TRUSTED at epoch 3, 3 stream attempts, 2 reconnects, 3 tunnels and 2 persisted canonical events. This is E5 controlled local proxy process-loss evidence.
- The process-loss probe's first run exposed a shutdown-order deadlock (active sockets were awaited before abort); the second run exposed an overly strict epoch==2 assertion after an additional successful reconnect. Both were diagnosed; the shutdown order and acceptance predicate were corrected, and the final run passed.

Additional verified evidence: half-open forwarding-stall workflow 43723052698; delayed CONNECT-establishment workflow 43762462212; local proxy process-loss/restart workflow 43866468866; and transient DNS-failure workflow 43869984796. The DNS probe injected one EAI_AGAIN at the local CONNECT proxy upstream resolver boundary, then observed a later successful tunnel, fresh runtime attempt, LIVE_TRUSTED at epoch 2 and one persisted canonical event. This is E5 only for that controlled proxy resolver boundary. The first DNS run failed due incorrectly escaped CRLF framing in the probe parser; the issue was diagnosed, corrected and the subsequent workflow passed.\n\nNot yet proven: host OS or authoritative DNS failure, queue-pressure/overflow recovery, sustained E6 soak, quantified operational SLOs, production proxy/container supervisor behavior and full end-to-end deployment behavior.
Next work must close this active Nobitex package before starting Bitpin normalization or moving to Phase 2.

## 13. Mandatory stage records and re-entry rule

For every active work package, maintain a stage record with:
- stage name and status: NOT STARTED / IN PROGRESS / PASSED / FAILED / BLOCKED;
- evidence or artifact produced at that stage;
- unresolved assumptions and dependencies;
- explicit exit criteria;
- the next authorized stage.

A stage is PASSED only when its exit artifact is reviewable. Examples:
- System Mapping: current file/module map, data-flow map and failure-boundary inventory.
- Research: source register with authoritative URL, retrieval date, contract facts and confidence.
- Exploration: alternatives and failure-mode comparison.
- Evaluation: scored trade-off decision and rejected alternatives.
- Requirements & Specification: numbered requirements with measurable acceptance tests.
- Modeling: schemas, state machines, time semantics, idempotency and failure models.
- Architecture Design: reviewed interfaces, ownership, isolation and deployment boundaries.
- Engineering: bounded implementation linked to requirements and tests.
- Validation: positive, negative, boundary and fault-path test evidence.
- Problem Diagnosis & Resolution: root-cause record and regression proof for each defect.
- Integration & System Testing: evidence across actual module/network boundaries.
- Optimization: baseline, measured bottleneck, change and comparable before/after result.
- Completion & Release: Definition of Done checklist, security review, docs, rollback and approval.
- Monitoring & Maintenance: metrics, alerts, runbooks, retention, ownership and maintenance triggers.

If a later stage exposes a defect, return to the earliest stage whose assumptions or artifacts are invalid. Do not patch downstream symptoms while leaving an invalid requirement, protocol assumption or model in place. Record the re-entry reason and rerun all affected downstream stages.

## 14. Work-package control loop

The mandatory execution loop is:
1. Select one work package and freeze its scope.
2. Inspect current branch state and latest source files before changing anything.
3. Complete or refresh the 14 stage records using current evidence.
4. Implement one coherent change set.
5. Run focused local/CI tests and inspect complete logs.
6. Reconcile every failure to a root cause; do not hide flaky or failed runs.
7. Update issue register, status report and technical documentation.
8. Re-check branch HEAD, commit SHA, tests and acceptance criteria.
9. Issue a gate decision: CONTINUE / REWORK / BLOCKED / VERIFIED IN TEST SCOPE / ELIGIBLE FOR PHASE GATE REVIEW.
10. Start the next package only after the current package's exit criteria are satisfied or the user explicitly reprioritizes it.

Never treat a green unit-test workflow as proof of live protocol behavior. Never use unverified assumptions as implementation requirements. Keep Phase 1 strictly public/read-only and preserve the no-trading rule.
