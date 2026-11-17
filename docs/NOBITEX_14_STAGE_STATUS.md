# LUNA — Nobitex Public Connectivity: 14-Stage Active Status

- Review date: 2026-11-17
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
| 9 | Validation | PARTIAL — LIVE FAULT MATRIX PASS | Deterministic CI: 129 passed on run 44104230294. All five controlled live fault scenarios now pass through the explicit fixed proxy: connect delay, local transient DNS injection, half-open stream, proxy process loss and three consecutive TCP cuts. Full current-branch deterministic suite and sustained soak remain pending |
| 10 | Problem Diagnosis & Resolution | IN PROGRESS | Probe route bypass was corrected; four scenarios pass. TCP recovery still stops with OrderBookValidationError before completing all three cuts. A cause-chain diagnostic was added to the TCP probe; rerun pending |
| 11 | Integration & System Testing | PARTIAL | Shared fixed route is exercised by all five live fault probes; current core and full live-probe suites pass. Anti-entropy/quiet-market soak and sustained integration remain open |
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

The selector now validates each low-turnover candidate against the real REST order-book endpoint and requires both bid and ask sides before selecting a symbol. The third run (44132937676) is the current validation attempt. Until that run completes successfully, NOB-ENG-009 remains open.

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
| NOB-ENG-008 | High | Anti-entropy implementation exists but current CI/soak evidence is pending | Pass mismatch tests and run quiet-market live soak |
| NOB-ENG-009 | High | Ten-minute publication-suppressed soak has not passed. BTCIRT failed closed on REST/WS book mismatch; GRVTIRT was rejected before bootstrap because bids were empty | Select the lowest-turnover open IRT market only after validating a two-sided REST order book; rerun and record at least eight successful anti-entropy checks over ten minutes |
| NOB-ENG-010 | Medium | UTC and monotonic receive clocks now persist in event payload; validation pending | Pass ingestion/pipeline tests and controlled clock-skew test |
| NOB-ENG-011 | Medium | Version-pinned dependency file added: centrifuge-python 0.7.0, protobuf 7.36.2, websockets 17.4; hash-locked requirements and clean package install remain open | Add hashes/platform-aware lock and clean install/package test |
| NOB-ENG-013 | Medium | Runtime configuration is spread across constructor defaults | Implement immutable config schema and startup validation |
| NOB-ENG-014 | Medium | No clean install/package manifest or complete deployment runbook | Create reproducible package, dependency lock, runbook and rollback procedure |
| NOB-ENG-015 | Medium | No durable incident sink/metrics/alerts | Add structured incidents and operational metrics after core route/anti-entropy validation |

## 5. Work sequencing

The active engineering sequence is:
1. Complete NOB-ENG-009: validated low-turnover publication-suppressed 10-minute soak.
2. NOB-ENG-008: anti-entropy snapshot consistency and mismatch regression tests.
3. NOB-ENG-010: time provenance/clock-skew tests.
4. NOB-ENG-011 through NOB-ENG-014: hash-locked dependencies, clean packaging and immutable configuration.
5. Full integration/longer soak evidence, then proceed to Optimization.

Do not add a Feed Hub, multi-exchange adapters or trading functionality unless the active scope is explicitly changed.

## 6. Release gate

The current workstream is **not production-ready**. Release requires all high-priority issues closed, full integration tests, a 10-minute quiet-market live soak, longer E6 soak against approved SLOs, pinned dependencies, clean install, observability, operational runbooks and explicit release approval.
