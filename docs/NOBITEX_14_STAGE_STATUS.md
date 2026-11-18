# LUNA — Nobitex Public Connectivity: 14-Stage Active Status

- Review date: 2026-11-18
- Active branch: test/nobitex-live-connectivity
- Approved scope: Nobitex public market-data only, REST + WebSocket, one fixed route.
- Excluded: Bitpin, Ramzinex, authenticated/private routes, account operations and trading/write operations.

## 1. Stage status

| # | Stage | Current status | Evidence / exit condition |
|---:|---|---|---|
| 1 | System Mapping | COMPLETE | Source map, dependencies, missing modules and defects documented in NOBITEX_SYSTEM_MAPPING_AUDIT.md |
| 2 | Research | COMPLETE | Official Nobitex REST/WebSocket contract and Centrifuge SDK semantics recorded; server-side history recovery explicitly not assumed |
| 3 | Exploration | COMPLETE | Bootstrap, liveness, timestamp, recovery and queue alternatives documented |
| 4 | Evaluation | COMPLETE | Selected two-snapshot bootstrap, SDK heartbeat, anti-entropy candidate, one route and bounded queue |
| 5 | Requirements & Specification | COMPLETE — DRAFT v0.1 | Functional, non-functional and acceptance requirements recorded; timing values remain provisional |
| 6 | Modeling | COMPLETE — v0.1 | Bootstrap ordering, lifecycle, failure transitions, anti-entropy and task ownership modeled |
| 7 | Architecture Design | COMPLETE — PROPOSAL v0.1 | Module boundaries, interfaces, task ownership, network topology and observability designed |
| 8 | Engineering | IN PROGRESS | Increment 02 route, anti-entropy, bounded error signaling, dual receive clocks, strict live ordering and atomic bootstrap trust gate implemented |
| 9 | Validation | PARTIAL — FAULT MATRIX + ONE SUSTAINED LIVE SOAK PASS | Core CI baseline: 129 passed (run 44132408183). Expanded core CI run 44317097011 passed all 132 tests across its reported suites, including three new dedicated anti-entropy tests; full Nobitex live-probe suite: 138 passed (run 44132448728). All five controlled live fault scenarios pass (runs 44132421989, 44132430587, 44132441742, 44132457291, 44132475516). Sustained live-publication soak passed once in run 44313200221: 600.66s, 1,126 forwarded/persisted publications, 11/11 REST successes, 9 anti-entropy successes, one stream attempt, zero reconnects, final LIVE_TRUSTED. Publication-suppressed soak remains unproven (latest attempt 44133500616). |
| 10 | Problem Diagnosis & Resolution | IN PROGRESS | Earlier TCP and proxy-process recovery defects are resolved. The publication-suppressed soak preflight found no 120-second unchanged two-sided IRT book in its candidate set; preserve fail-closed behavior. A separate sustained live-publication path passed once; repeated runs and expanded anti-entropy mismatch/retry coverage remain required. |
| 11 | Integration & System Testing | PARTIAL | Shared fixed route is exercised by all five live fault probes; core and full live-probe suites pass. One ten-minute sustained live-publication integration soak passed; publication-suppressed/quiet-market validation and repeated sustained runs remain open. |
| 12 | Optimization | NOT STARTED | Requires measured throughput, latency, queue, memory and recovery benchmarks |
| 13 | Completion & Release | NOT STARTED | Requires pinned dependencies, clean install, green CI, runbooks, release candidate and rollback |
| 14 | Monitoring & Maintenance | NOT STARTED | Requires production metrics, alerts, incident persistence, protocol drift checks and recovery drills |


## 2A. Historical invalid live fault-probe runs (2026-11-17)

The following earlier fault-probe runs failed and are retained as historical evidence only; they are not the latest accepted results:

| Scenario | Run ID | Observed result |
|---|---:|---|
| Connection-establishment delay | 44104461799 | Runtime stopped with OrderBookValidationError before controlled recovery |
| Transient DNS failure | 44104471628 | injected_dns_failures=0; successful_tunnels=0 |
| Half-open stream | 44104479066 | half_open_tunnels=0; tcp_tunnels=0 |
| Proxy process loss | 44104495144 | process_losses=0; proxy_restarts=0; tcp_tunnels=0 |
| TCP cuts | 44104504107 | tcp_cuts=0; tcp_tunnels=0; runtime reached epoch 4 without controlled cuts |

Root-cause finding from source inspection:
- Each probe sets WSS_PROXY in the process environment.
- NobitexAdapter does not consume WSS_PROXY. It constructs the Centrifuge client with proxy=self.route.centrifuge_proxy.
- When route is omitted, NobitexAdapter explicitly creates NobitexNetworkRoute(mode="direct"), so the instrumented local proxy is bypassed.
- This explains the zero fault/tunnel counters and invalidates these five runs as evidence about runtime reconnect behavior.
- The connection-delay run also surfaced OrderBookValidationError; this is a separate unresolved symptom and must not be attributed to the proxy bypass without further evidence.

Required correction before rerunning:
1. Pass an explicit fixed-proxy NobitexNetworkRoute to each probe adapter.
2. Extend each controlled proxy allow-list to support both ws.nobitex.ir:443 and apiv2.nobitex.ir:443, because the adapter intentionally shares one route for REST bootstrap and WSS.
3. Inject faults only on the WebSocket target; REST bootstrap must remain available.
4. Add a preflight assertion proving the WebSocket CONNECT reached the local proxy before starting the recovery scenario.
5. Re-run the five probes and inspect per-scenario counters plus persisted connection epochs.


## 2B. Corrected fixed-proxy live fault evidence — initial four scenarios (2026-11-17)

The earlier five probe failures were invalidated because they configured WSS_PROXY while the adapter explicitly used its route object. The probes now pass an explicit fixed_proxy route to NobitexAdapter and the local allow-listed CONNECT proxy supports both apiv2.nobitex.ir:443 (REST) and ws.nobitex.ir:443 (WSS). Fault injection and tunnel counters are scoped to WSS so REST bootstrap traffic cannot satisfy a WebSocket fault assertion.

Successful runs:
| Scenario | Run ID | Evidence |
|---|---:|---|
| Connection-establishment delay | 44122489678 | One 12-second CONNECT delay injected; second stream attempt reached epoch 2 LIVE_TRUSTED; one reconnect; one canonical event |
| Transient resolver failure | 44122497412 | One EAI_AGAIN injected at the local proxy upstream-resolution boundary; second stream attempt reached epoch 2 LIVE_TRUSTED; one reconnect; two canonical events |
| Half-open stream | 44122508303 | Server-to-client forwarding paused while TCP remained open; runtime reconnected; epoch 2 LIVE_TRUSTED; two canonical events |
| Proxy process loss | 44122917576 | Active proxy process/tunnel loss injected; listener restarted after 0.2s; runtime reconnected; epoch 2 LIVE_TRUSTED; one reconnect; four canonical events |

Limitations:
- The DNS test injects a transient failure inside the local CONNECT proxy. It does not certify authoritative DNS failure or the runner host's own resolver.
- These are bounded, controlled live probes, not a sustained production soak or an availability SLO.
- The three-cut TCP probe run 44122927720 reached one real TCP cut, then stopped with non-retryable OrderBookValidationError before all planned cuts. This is not counted as a pass. The probe now waits for LIVE_TRUSTED before each cut and records the exception cause chain; a diagnostic rerun is pending (run 44123203232).

## 2C. Final TCP and proxy process-loss recovery evidence (2026-11-17)

The remaining two fault scenarios were corrected and rerun successfully:

| Scenario | Run ID | Evidence |
|---|---:|---|
| Three consecutive TCP cuts | 44131804997 | Three real WebSocket TCP tunnel cuts; four stream attempts; three reconnects; final epoch 4 LIVE_TRUSTED; six persisted canonical events from trusted epochs [1, 2, 3, 4] |
| Proxy process loss | 44131830211 | One active local proxy process/tunnel loss; listener restarted on the same port; one reconnect; epoch 2 LIVE_TRUSTED; two persisted canonical events |

Probe corrections:
- TCP cuts are scheduled in an independent task as soon as the first publication arrives, then executed only after the matching epoch reaches LIVE_TRUSTED. The probe no longer depends on a later market publication to inject a cut.
- The TCP persistence assertion now accepts events from every epoch that was explicitly LIVE_TRUSTED before its controlled cut, while rejecting events from failed bootstrap epochs. The prior assertion incorrectly required only the final epoch and rejected legitimate pre-cut events.
- The process-loss probe now awaits confirmation that the proxy listener restarted on its original fixed port before the injected failure is returned to the runtime for reconnect.

Accepted result: all five controlled live fault scenarios pass (connect establishment delay, local proxy DNS failure injection, half-open stream, proxy process loss, and three consecutive TCP cuts). This is bounded fault-injection evidence only; it does not establish a production SLO or sustained availability.


## 2D. Ten-minute publication-suppressed soak — diagnosis and current rerun

The first soak run (44132212661) established LIVE_TRUSTED, then failed closed at the first 60-second REST anti-entropy comparison with OrderBookValidationError. This is consistent with the active BTCIRT book changing while WebSocket publications were deliberately withheld; it is a safety response, not a successful soak.

The second attempt (44132819564) exposed a market-selection defect: public 24-hour statistics ranked GRVTIRT at zero IRT quote turnover, but its REST order book had an empty bids array. The runtime correctly rejected it before bootstrap with `OrderBookValidationError: bids must be a non-empty array`.

The selector now validates each low-turnover candidate against the real REST order-book endpoint and requires both bid and ask sides before selecting a symbol. The fourth run (44133500616) used a 120-second preflight across ten valid two-sided IRT candidates. Candidate books changed at different samples; the final remaining candidate METISIRT changed at sample 12. No candidate remained stable for the full 120 seconds, so the soak stopped before the ten-minute phase. This is a failed soak attempt and a valid fail-closed observation; NOB-ENG-009 remains open.

The test is explicitly named a publication-suppressed soak: the real WebSocket transport/SDK heartbeat remains active, but the probe locally consumes and suppresses every book publication. It does not claim that the exchange itself emitted no updates.

## 2. Engineering Increment 02

See docs/NOBITEX_ENGINEERING_INCREMENT_02.md. In addition to route and anti-entropy implementation, the trust gate now remains closed until buffered publications are reconciled and the reader-health pre-finalization check passes. Per-publication UTC/monotonic receive clocks are retained. Current-branch validation remains pending.

## 3. Engineering Increment 01

Implemented:
- Quiet-market-safe runtime: publication inactivity is no longer a transport timeout.
- Two-snapshot bootstrap: pre-subscription REST snapshot, confirmed subscription, post-subscription REST snapshot and buffered publications.
- Trusted REST baseline is persisted before LIVE_TRUSTED.
- Centrifugo offset is retained separately from canonical exchange sequence.
- Old lastUpdate age no longer invalidates an unchanged book; implausible future timestamps are rejected.
- Bounded reader queue; overflow and transport failure invalidate the attempt.

Evidence:
- CI run 44101009984, commit 9f71e97cf15f9412a0df8b9b77cf3e8e5c06ca44: 71 core + 12 Bitpin regression + 9 Nobitex bridge + 7 Nobitex runtime + 5 Nobitex adapter + 6 lifecycle = 110 passed.
- Live TCP run 44101180224, commit 85666ae2f3b22afa461a21baeddfed8a769ebf22: three controlled TCP tunnel cuts, four connection epochs, final epoch 4 LIVE_TRUSTED, only epoch 4 persisted.

See docs/NOBITEX_ENGINEERING_INCREMENT_01.md for source files, evidence levels and limitations.

## 4. Open engineering issues

| ID | Priority | Issue | Required next action |
|---|---|---|---|
| NOB-ENG-007 | Resolved | Shared fixed REST/WS route and all five controlled live fault probes pass | Retain regression coverage; no further action for this defect |
| NOB-ENG-008 | High | Anti-entropy implementation and deterministic mismatch/quiet-market runtime tests exist; sustained live-publication REST reconciliation passed once | Expand mismatch regression matrix and retain repeated live evidence |
| NOB-ENG-009 | High | Publication-suppressed ten-minute soak remains unproven: live IRT books changed during the stability preflight. Separate sustained live-publication soak passed in run 44313200221 | Keep quiet-market/suppressed validation distinct; do not weaken integrity checks; if retained, discover stable candidates across quote currencies without mixing turnover units |
| NOB-ENG-010 | Medium | UTC and monotonic receive clocks persist; deterministic future-skew and receive-clock tests exist; controlled wall-clock jump under live load remains open | Add explicit wall-clock-jump/monotonic-age regression and validate receive-time provenance under reconnect/queue pressure |
| NOB-ENG-011 | Medium | Version-pinned dependency file added: centrifuge-python 0.7.0, protobuf 7.36.2, websockets 17.4; hash-locked requirements and clean package install remain open | Add hashes/platform-aware lock and clean install/package test |
| NOB-ENG-013 | Medium | Runtime configuration is spread across constructor defaults | Implement immutable config schema and startup validation |
| NOB-ENG-014 | Medium | No clean install/package manifest or complete deployment runbook | Create reproducible package, dependency lock, runbook and rollback procedure |
| NOB-ENG-015 | Medium | No durable incident sink/metrics/alerts | Add structured incidents and operational metrics after core route/anti-entropy validation |

## 5. Work sequencing

The active engineering sequence is:
1. Continue NOB-ENG-009 diagnosis without weakening fail-closed semantics; evaluate whether publication-suppressed soak is operationally meaningful on a live exchange, and keep it distinct from a sustained live-publication soak.
2. NOB-ENG-008: anti-entropy snapshot consistency and mismatch regression tests.
3. NOB-ENG-010: time provenance/clock-skew tests.
4. NOB-ENG-011 through NOB-ENG-014: hash-locked dependencies, clean packaging and immutable configuration.
5. Full integration/longer soak evidence, then proceed to Optimization.

Do not add a Feed Hub, multi-exchange adapters or trading functionality unless the active scope is explicitly changed.

## 6. Release gate

The current workstream is **not production-ready**. Release requires all high-priority issues closed, full integration tests, a 10-minute quiet-market live soak, longer E6 soak against approved SLOs, pinned dependencies, clean install, observability, operational runbooks and explicit release approval.


## 2E. Latest soak result — run 44133500616 (2026-11-17)

The latest workflow completed with `failure`. The 120-second market-stability preflight validated ten two-sided IRT order books. Candidate books changed at samples 1–3; one candidate remained unchanged through sample 11, but METISIRT changed at sample 12. Zero candidates remained, and the script exited before starting the ten-minute publication-suppressed phase with `No valid low-turnover IRT market remained unchanged for 120 seconds`.

Interpretation: this does not demonstrate a transport failure or an anti-entropy implementation defect. It demonstrates that the selected live IRT market set did not provide a sufficiently stable book for a publication-suppressed test window. The test correctly refused to suppress updates against a changing book. NOB-ENG-009 remains OPEN. Do not label this run as a soak pass, and do not relax order-book equality, freshness, or trust-revocation rules to obtain a green workflow.

Next investigation: assess a separate ten-minute live-publication soak in which WS book updates are forwarded normally and REST anti-entropy is checked against the evolving local book. This validates sustained transport/feed operation, not quiet-market behavior. If retaining the publication-suppressed test, expand market discovery to other quote-currency groups only with turnover comparisons isolated per quote currency; do not compare raw RLS and USDT turnover values.


## 2F. Separate sustained live-publication soak added (2026-11-18)

A distinct workflow and probe have been added:
- `tools/nobitex_runtime_live_publication_soak.py`
- `.github/workflows/nobitex-live-publication-soak.yml`
- `tests/test_nobitex_live_publication_soak.py`

Test contract:
- Uses the fixed, liquid `BTCIRT` public market; it does not require a 120-second unchanged-book preflight.
- Performs the normal two-snapshot REST + WebSocket bootstrap.
- Forwards every validated WebSocket publication unchanged to the runtime; no publication suppression or mutation.
- Runs for ten minutes with 60-second REST anti-entropy checks and requires at least eight successful checks.
- Requires one WebSocket stream attempt, at least one forwarded publication, zero REST failures, a live runtime task, persisted canonical events, and uninterrupted `LIVE_TRUSTED` state.
- Remains public/read-only. No private API, account access, order placement or trading is introduced.

This is intentionally a separate test from the publication-suppressed diagnostic. A pass would support sustained live feed/REST reconciliation under the observed market activity; it would not prove quiet-market tolerance, a production SLO, or long-term availability. The original publication-suppressed workflow and its fail-closed behavior remain unchanged.

Deterministic wrapper regression tests cover unchanged forwarding of every update, accurate REST counters, and propagation of stream failures. The live workflow is triggered by the new branch commits; its result must be inspected before this work can be marked validated.

## 2G. Engineering sequence update

1. Await and inspect the new sustained live-publication soak workflow; diagnose any REST/WS reconciliation mismatch from the logs without weakening integrity checks.
2. Keep NOB-ENG-009 open until the publication-suppressed diagnostic is either supported by a valid stable market window or formally classified as unsuitable for a live-changing book. Do not substitute a sustained live-publication pass for quiet-market evidence.
3. Continue NOB-ENG-008 anti-entropy mismatch regression coverage, then NOB-ENG-010 clock-skew/receive-time validation.
4. Address NOB-ENG-011 through NOB-ENG-014: hash-locked dependencies, clean install/package, immutable runtime configuration, deployment and rollback runbooks.
5. Proceed to measured optimization, integration soak and release gates only after the preceding evidence is reviewed.


## 2H. First sustained live-publication workflow attempt — import-path failure (2026-11-18)

Workflow run `44313048999` failed in its deterministic wrapper-test step before the ten-minute network soak started. The traceback showed `tools/nobitex_adapter.py` importing the sibling module `nobitex_orderbook_integrity` as a top-level module, while the new workflow exposed only the repository root on `PYTHONPATH`. This is a test-runner import-path/configuration defect, not a Nobitex REST/WS failure and not evidence about live feed behavior.

Correction: the workflow now sets `PYTHONPATH=.:tools` for both the deterministic test and the live soak. The workflow must be rerun and its new result inspected; validation remains pending.


## 2I. Sustained live-publication soak passed (2026-11-18)

Workflow run `44313200221` completed successfully on commit `0177056bda14611a9257d9bfa7036a7a53bf3e96`.

Observed evidence from the job log:
- Runtime remained `LIVE_TRUSTED` for 600.66 seconds after bootstrap.
- One WebSocket stream attempt; no reconnect.
- 1,126 validated WebSocket full-book publications were forwarded and 1,126 canonical events were persisted.
- 11/11 REST calls succeeded; zero REST failures.
- Nine successful periodic anti-entropy checks (60-second interval).
- Runtime task remained alive at completion.
- The three deterministic wrapper regression tests passed before the live soak.

Interpretation: one successful ten-minute sustained live-publication integration run for BTCIRT, under the tested GitHub Actions network and market conditions. This is positive evidence for sustained REST/WS reconciliation and persistence, but not a production SLO, repeated-run reliability claim, quiet-market certification, or long-duration resilience result.

NOB-ENG-009 remains OPEN specifically for the separate publication-suppressed/quiet-market live diagnostic. The successful sustained live-publication soak does not close that requirement.

## 2J. Updated validation and next actions (2026-11-18)

- Sustained live-publication soak: `PASS` (one 10-minute run; metrics above).
- Wrapper deterministic regression: `PASS` (3 tests).
- Existing runtime regression includes anti-entropy divergence fail-closed, quiet-market persistence, queue overflow forcing a fresh connection epoch, reconnect budget exhaustion and reconnect recovery.
- Existing integrity regression includes future-dated timestamp rejection, timestamp regression, duplicates and sequence-gap policy.
- Remaining high-value validation: controlled wall-clock jump while monotonic receive-age remains stable; queue-pressure burst/overflow at adapter boundary; repeat the ten-minute soak to assess run-to-run stability; expand anti-entropy mismatch matrix.
- Publication-suppressed soak remains distinct and unresolved.
- No private API, account operations, order placement or trading was added. `main` remains untouched.
