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
| 9 | Validation | BLOCKED / PARTIAL | Deterministic CI: 129 passed; one controlled stream-boundary recovery passed. Five subsequent live fault probes failed and are not accepted as recovery evidence; their proxy instrumentation was bypassed by the adapter's explicit direct route |
| 10 | Problem Diagnosis & Resolution | IN PROGRESS | All five latest fault probes failed. Root cause found in probe setup: scripts set WSS_PROXY, but NobitexAdapter explicitly passes route.centrifuge_proxy and defaults to direct when route is omitted. REST proxy allow-listing and the separate OrderBookValidationError remain to be resolved |
| 11 | Integration & System Testing | BLOCKED / PARTIAL | Shared route, anti-entropy and staged bootstrap are integrated in code; the latest fault-probe harness is invalid until it passes an explicit fixed-proxy route and supports both REST and WSS targets |
| 12 | Optimization | NOT STARTED | Requires measured throughput, latency, queue, memory and recovery benchmarks |
| 13 | Completion & Release | NOT STARTED | Requires pinned dependencies, clean install, green CI, runbooks, release candidate and rollback |
| 14 | Monitoring & Maintenance | NOT STARTED | Requires production metrics, alerts, incident persistence, protocol drift checks and recovery drills |


## 2A. Latest live fault-probe review (2026-11-17)

The five latest fault-probe runs failed and are not evidence of successful network recovery:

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
| NOB-ENG-007 | High | Route implementation exists, but latest five live fault probes bypassed their local proxy because the adapter was left in direct mode | Correct probe route injection, support REST + WSS proxy targets, add proxy preflight, and rerun all fault scenarios |
| NOB-ENG-008 | High | Anti-entropy implementation exists but current CI/soak evidence is pending | Pass mismatch tests and run quiet-market live soak |
| NOB-ENG-009 | High | No 10-minute live quiet-market soak | Run controlled no-publication observation and prove connection remains trusted |
| NOB-ENG-010 | Medium | UTC and monotonic receive clocks now persist in event payload; validation pending | Pass ingestion/pipeline tests and controlled clock-skew test |
| NOB-ENG-011 | Medium | Direct SDK pin added; transitive dependency set not locked | Add full lockfile and clean install test |
| NOB-ENG-013 | Medium | Runtime configuration is spread across constructor defaults | Implement immutable config schema and startup validation |
| NOB-ENG-014 | Medium | No clean install/package manifest or complete deployment runbook | Create reproducible package, dependency lock, runbook and rollback procedure |
| NOB-ENG-015 | Medium | No durable incident sink/metrics/alerts | Add structured incidents and operational metrics after core route/anti-entropy validation |

## 5. Work sequencing

The active engineering sequence is:
1. NOB-ENG-007: explicit shared REST/WS network route.
2. NOB-ENG-008: anti-entropy snapshot consistency.
3. NOB-ENG-009 and NOB-ENG-010: quiet-market soak and time provenance/clock-skew tests.
4. NOB-ENG-011 through NOB-ENG-014: reproducible packaging and configuration.
5. Re-run deterministic and live validation; then proceed to Optimization.

Do not add a Feed Hub, multi-exchange adapters or trading functionality unless the active scope is explicitly changed.

## 6. Release gate

The current workstream is **not production-ready**. Release requires all high-priority issues closed, full integration tests, a 10-minute quiet-market live soak, longer E6 soak against approved SLOs, pinned dependencies, clean install, observability, operational runbooks and explicit release approval.
