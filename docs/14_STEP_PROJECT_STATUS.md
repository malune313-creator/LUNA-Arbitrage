<!-- HISTORICAL STATUS: superseded for active work by docs/NOBITEX_14_STAGE_STATUS.md. This file describes an older multi-venue workstream. -->

# LUNA — Connectivity Workstream: 14-Stage Status

Review date: 2026-11-17
Approved scope: independent Public and Authenticated read-only data paths for Nobitex, Bitpin, and Ramzinex only; authenticated market-data capability must be verified per venue.

## Current verified baseline
- Dedicated branch: `test/nobitex-live-connectivity`.
- Nobitex: adapter and integrity tests exist; one historical GitHub Actions run recorded a short BTCIRT REST/WS sample. This does not establish long-duration stability or reconnect recovery.
- Bitpin: public REST adapter and Centrifugo transport exist; payloads are intentionally raw pending verified live schemas. Live WS/recovery/reconciliation are not established.
- Ramzinex: read-only probe exists for community-sourced endpoint candidates. Official contract and live schema are not established; no WebSocket support is assumed.
- Shared canonical models, validation, ingestion, SQLite event storage, and stream-integrity scaffolding exist in this branch.
- The reviewed local 155-test Increment 1.7 result from the separate single-Nobitex package is not evidence that this three-venue branch passes 155 tests. Do not transfer that result across codebases or scopes.
- Current GitHub branch files are not yet demonstrated to form one clean, reproducibly installable, end-to-end package.
- 2026-11-14 increment: order-book ingestion now accepts an optional validated connection_epoch, records it in the canonical stored payload, and scopes sequence-based idempotency keys by epoch when supplied. Regression tests were added for same-sequence reuse across reconnect epochs and invalid epoch values. These tests have not yet been executed in a confirmed CI/local run; adapters have not yet been wired to pass their active epoch.

## 14-stage status

| # | Stage | Status | Evidence still required |
|---:|---|---|---|
| 1 | System Mapping | Implemented, not validated | Consolidated three-venue data-flow, trust-boundary and failure-state map |
| 2 | Research | In progress | Current official/live contract evidence for all three venues; Ramzinex authoritative source unresolved |
| 3 | Exploration | Partially implemented | Alternatives and trade-off record for transports, reconnect, queues and persistence |
| 4 | Evaluation | Not validated | Per-venue risk matrix, SLOs and measurable acceptance criteria |
| 5 | Requirements & Specification | In progress | Versioned canonical schema, adapter contract and failure semantics |
| 6 | Modeling | Partially implemented | Explicit connection/subscription/reconciliation state machines |
| 7 | Architecture Design | Partially implemented | Fault-isolation and end-to-end deployment validation |
| 8 | Engineering | Partially implemented | Unified adapters, normalizers, recovery, integration and source packaging |
| 9 | Validation | Partial offline evidence | Live contracts, semantic checks, fault injection, soak and CI evidence |
| 10 | Problem Diagnosis & Resolution | In progress | Central issue register, root causes and regression evidence |
| 11 | Integration & System Testing | Not complete | Three-venue normalized delivery, archive/replay and failure-isolation tests |
| 12 | Optimization | Not validated | Measured throughput, latency, memory and queue-pressure benchmarks |
| 13 | Completion & Release | Not implemented | Clean install, green CI, release candidate, runbooks and rollback |
| 14 | Monitoring & Maintenance | Basic scaffolding | Metrics, alerts, protocol drift detection, retention and recovery drills |

## Known engineering risks
1. Reconnect can restore transport without restoring a correct local order-book state.
2. Native offsets/sequences are venue/channel scoped and cannot be compared across exchanges.
3. A quiet market can produce no WS publications without the connection being dead; heartbeat and data freshness are separate signals.
4. Raw Bitpin payloads are not yet safe for canonical downstream consumption.
5. Ramzinex endpoint candidates are community-sourced; schema assumptions must remain blocked until verified.
6. Per-instance rate pacing does not coordinate multiple processes or hosts.
7. Queue overflow must mark feed integrity lost and trigger resynchronization; never silently discard data.
8. A receive timestamp must not be mistaken for exchange event time.
9. Sequence-based idempotency requires connection-epoch provenance; the ingestion boundary now supports it, but adapters must supply it.

## Immediate next engineering increments
1. Pass the active connection epoch from each WS adapter into ingestion and add adapter-level regression coverage.
2. Complete the canonical event and feed-state contracts.
3. Add venue-specific snapshot/stream reconciliation; do not assume all venues expose sequence IDs.
4. Add a bounded dispatcher with explicit overflow/degraded behavior and per-venue isolation.
5. Add structured incident records and fault-injection tests.
6. Verify Bitpin live schema and Ramzinex authoritative contract before normalization.
7. Run integrated CI and live read-only probes, retaining timestamped evidence.

## Status policy
Only mark a component COMPLETE AND TESTED when its exact source, tests, and required live evidence are present. Otherwise use IMPLEMENTED BUT NOT VALIDATED or NOT IMPLEMENTED. A handshake, probe, or mocked test alone is not production readiness.



## Phase 1 engineering increment — strict sequence-gap policy (2026-11-14)

- Updated `StreamIntegrityMonitor` to reject sequence gaps by default and preserve the last accepted timestamp/sequence when a gap is observed.
- Added an explicit report-only opt-in for venues whose authoritative sequence contract is known to be sparse; this must not be enabled by guesswork.
- Added regression tests for default rejection, unchanged monitor state, explicit sparse-sequence mode, and policy type validation.
- Updated CON-005 to IN PROGRESS. Adapter trust-gate wiring and snapshot-reconciliation trigger remain outstanding.
- Test execution is not claimed in this increment; code and test changes require CI evidence before acceptance.


## Phase 1 engineering increment — canonical trust-gated feed pipeline (2026-11-14)

### Implemented in this increment
- Added `core_market_data/feed_pipeline.py` to enforce the lifecycle → snapshot validation → stream integrity → epoch-scoped ingestion boundary.
- The pipeline refuses WebSocket persistence until a validated REST snapshot is installed while the lifecycle is SYNCING.
- It validates venue/symbol identity, order-book structure, snapshot timestamp ordering, freshness/sequence integrity, and passes the active `connection_epoch` into ingestion.
- An unexplained sequence gap, duplicate, invalid update, or storage idempotency conflict prevents acceptance and degrades the feed.
- Resynchronization clears continuity state and requires a new snapshot before LIVE_TRUSTED can be re-entered.
- Tightened duplicate detection: a repeated sequence is a duplicate even if its timestamp advances.
- Added deterministic pipeline tests for trust gating, epoch persistence, gaps, duplicate sequence, old updates, wrong venue, and resync.

### Remaining limits
- The pipeline is a shared core boundary; existing live Nobitex/Bitpin adapter loops are not yet wired through it.
- Runtime reconnect/resubscribe and automatic REST snapshot retrieval remain adapter/runtime responsibilities.
- Ramzinex still lacks a verified schema contract.
- Tests have been added but have not yet been executed in this environment. CI evidence is required before acceptance.


## CI verification evidence — 2026-11-14

- GitHub Actions workflow: **Core Market Data Unit Tests**
- Run: https://github.com/malune313-creator/LUNA-Arbitrage/actions/runs/43604783607
- Result: **SUCCESS**
- Core market-data unittest discovery: **70 tests passed**
- Bitpin adapter unittest discovery: **12 tests passed**
- Total executed in this workflow: **82 tests passed, 0 failures**.
- The workflow installed `centrifuge-python`, ran the deterministic test commands, and completed successfully.
- This verifies unit-level behavior only. It does not yet prove live adapter-to-pipeline wiring, automatic reconnect/resubscribe, venue-level snapshot reconciliation, long-duration stability, or Ramzinex schema correctness.


## Nobitex trust bridge — CI verified (2026-11-14)

- Added `tools/nobitex_feed_bridge.py` to translate validated full-book REST/WebSocket updates into the canonical `OrderBook` model and `FeedPipeline`.
- Bootstrap requires a REST snapshot and the first WebSocket full-book publication. It rejects a WebSocket timestamp older than the REST snapshot; same-timestamp books must be identical; a newer full-book publication is passed through the trust pipeline.
- Centrifugo offset is preserved by the transport model but is not misrepresented as a contiguous exchange sequence. No gap inference is made from it.
- Transport loss degrades the feed, clears continuity state, and a subsequent connection attempt advances the connection epoch and requires a new REST/WS bootstrap.
- Added six bridge tests, including reconnect/epoch advancement and rejection until a fresh snapshot is reconciled.
- CI run: https://github.com/malune313-creator/LUNA-Arbitrage/actions/runs/43605005708 — SUCCESS. Test output: 70 core tests + 12 Bitpin tests + 6 Nobitex bridge tests = 88 passing tests, zero failures.
- Scope limit: this validates the bridge logic with deterministic fixtures. It does not yet prove that the production Nobitex socket loop automatically invokes this bridge, nor does it prove unattended reconnect/resubscribe or a long-duration live soak.



## Nobitex bounded runtime — CI verified (2026-11-15)

- Added `tools/nobitex_feed_runtime.py`: read-only runtime that obtains a fresh REST snapshot, consumes the first WebSocket full-book publication, and drives `NobitexFeedBridge` / `FeedPipeline`.
- Added bounded exponential reconnect backoff and publication timeout. The reconnect budget is configurable; when exhausted the runtime stops and raises an explicit error rather than retrying forever invisibly.
- Each reconnect attempt obtains a new REST snapshot and must pass first-publication reconciliation before any subsequent publication is accepted.
- Cancellation invalidates trust and propagates; no credentials, private channels, account access, or order execution are used.
- Added three deterministic async runtime tests for reconnect + fresh snapshot, exhausted budget, and invalid configuration.
- CI run: https://github.com/malune313-creator/LUNA-Arbitrage/actions/runs/43675043226 — SUCCESS. Test output: 70 core + 12 Bitpin + 6 Nobitex bridge + 3 Nobitex runtime = 91 tests passed, 0 failures.
- Remaining evidence: live adapter-to-runtime run, actual socket interruption/recovery, repeated reconnect behavior under sustained operation, and long-duration soak. The runtime's reconnect logic is fixture-tested; it is not yet declared production-ready.


## Engineering execution policy adopted (2026-11-15)

The mandatory project-wide execution standard is now documented in `docs/ENGINEERING_EXECUTION_POLICY.md`. It governs all four macro phases and every subsystem.

Key enforcement points:
- One active subsystem/work package at a time; complete its 14-stage lifecycle before switching focus.
- Definition of Done requires requirements, implementation, negative/failure tests, integration evidence, issue closure, documentation and operational readiness as applicable.
- Evidence levels E0-E6 distinguish design, unit, integration, live, fault-injection and soak evidence. Lower-level tests must not be represented as production proof.
- Phase gates prohibit implementation progression when predecessor acceptance criteria remain unmet.
- Phase 1 remains active; the current work package is Nobitex runtime live-recovery validation. Fixture-based CI success (91 tests) is not live recovery or soak evidence.
- No trading/order operations in Phase 1; no merge to the default branch without explicit approval; trading decisions remain deterministic and reproducible.



## Nobitex lifecycle and retry-policy increment — CI verified (2026-11-15)

### Engineering changes
- The Nobitex runtime now starts a connection epoch before the WebSocket async generator begins network activity. Failures during connection setup therefore move the feed out of CONNECTING into DEGRADED rather than leaving it incorrectly at STOPPED.
- The adapter reports connected, subscribing, and subscribed lifecycle callbacks only after the corresponding connect() / subscribe() operations return successfully. The runtime refuses to bootstrap a snapshot until the feed has reached SYNCING.
- The bridge no longer writes directly to the pipeline's private _snapshot_timestamp_ms; snapshot invalidation and integrity reset now go through the public FeedPipeline.invalidate_snapshot() method.
- Retry classification now retries transport/timeout failures and HTTP 408, 429, and 5xx responses. Permanent validation/configuration failures stop immediately instead of consuming the reconnect budget.
- Added regression coverage for lifecycle callback integration and permanent schema-error handling.
- CI trigger paths now include tools/nobitex_adapter.py.

### Verification
- Workflow: Core Market Data Unit Tests
- Run: https://github.com/malune313-creator/LUNA-Arbitrage/actions/runs/43717795016
- Result: SUCCESS
- Executed: 70 core + 12 Bitpin + 6 Nobitex bridge + 4 Nobitex runtime = 92 tests passed, zero failures.
- Highest verified level for this increment: E2 (deterministic unit tests with fake adapter/fixtures).

### Remaining limitations
- The callback sequence is verified through the runtime contract and fixtures; no live Nobitex socket handshake or live resubscription has been demonstrated in this increment.
- No injected live disconnect, multi-cycle recovery test, E5 fault-injection evidence, E6 soak evidence, or end-to-end production deployment proof exists.
- The runtime currently treats a connection that has internally auto-reconnected as an outer-runtime recovery concern only when the stream surfaces a failure; live SDK reconnect behavior and its effect on the bridge lifecycle still require protocol-level verification.
- CON-001 and CON-005 remain IN PROGRESS. This increment does not complete the Nobitex work package or Phase 1.


## Status correction — latest CI evidence (2026-11-15)

The 91-test result above is the historical result for the earlier runtime increment. The subsequent lifecycle/retry-policy increment is verified by CI run https://github.com/malune313-creator/LUNA-Arbitrage/actions/runs/43717795016 with 70 core + 12 Bitpin + 6 Nobitex bridge + 4 Nobitex runtime tests = 92 passed, 0 failures. Evidence remains E2 only; no live protocol, fault-injection or soak claim is made.


## Centrifuge reconnect visibility and subscription acknowledgement (2026-11-15)

### System mapping and research
- Inspected the adapter-to-runtime path and the Centrifuge Python SDK event contract.
- The SDK's `Subscription.subscribe()` initiates subscription; successful server acknowledgement is delivered asynchronously through `SubscriptionEventHandler.on_subscribed`. Therefore returning from `subscribe()` alone is not proof that the server accepted the channel.
- The SDK automatically transitions the client to reconnecting and subscriptions to resubscribing after transport loss. Without observing those callbacks, the outer runtime could retain a trusted feed state while the SDK reconnects internally.

### Engineering changes
- `tools/nobitex_adapter.py` now observes client `on_connecting`, `on_connected`, and `on_disconnected` callbacks. Initial connection is distinguished from a later internal reconnect; later reconnect/disconnect events are surfaced to the outer runtime as retryable connection failures.
- Subscription handlers now observe `on_subscribing`, `on_subscribed`, and `on_unsubscribed`. An automatic resubscribe or terminal unsubscribe after an established subscription is surfaced to the outer runtime, forcing transport teardown and a fresh REST snapshot on the next outer attempt.
- The adapter now waits on an explicit event set by `on_subscribed` before reporting the feed as subscribed. It no longer treats completion of `subscription.subscribe()` as server acknowledgement.
- Added six deterministic lifecycle-handler regression tests and wired them into CI.

### Verification
- CI: https://github.com/malune313-creator/LUNA-Arbitrage/actions/runs/43718533621 — SUCCESS on commit `de09a6c704472ea3f382df3df72e514248c9ad7c`.
- Logs inspected: 70 core + 12 Bitpin + 6 Nobitex bridge + 4 Nobitex runtime + 6 Centrifuge lifecycle = **98 tests passed, zero failures**. Evidence E2 for this change.
- Separate live public probe: https://github.com/malune313-creator/LUNA-Arbitrage/actions/runs/43718465367 — SUCCESS on commit `87176f77ac4680e82960df94fa92d5ebbd971a47`. Sanitized logs confirm public REST order book validation, WebSocket connection, server-confirmed subscription, REST/WS timestamp non-regression and 10 consecutive validated publications without timestamp or offset regression. This is limited E4 evidence for the direct adapter/probe path, not the full `NobitexFeedRuntime` trust-bridge recovery path.

### Remaining limitations and gate
- No live disconnect has yet been injected into `NobitexFeedRuntime`; no live automatic reconnect/resubscribe followed by outer-runtime fresh-snapshot recovery has been demonstrated.
- The 10-publication probe is a short protocol smoke/continuity check, not a sustained E6 soak.
- No E5 recovery/fault-injection evidence or production deployment proof exists.
- CON-001 and CON-005 remain IN PROGRESS. The active Nobitex package and Phase 1 are not complete.


## Runtime recovery regression for SDK-managed reconnect events (2026-11-15)

### Scope and engineering
- Added a focused runtime regression where the stream surfaces the Centrifuge SDK's internal reconnect event after a trusted first publication.
- The test verifies the outer runtime tears down the current attempt, performs a second REST snapshot request, creates a new connection epoch, and only then re-enters the snapshot/bootstrap path.
- Hardened adapter queue shutdown by awaiting cancellation of the losing queue waiter task, avoiding abandoned pending tasks during stream teardown.

### Validation
- CI: https://github.com/malune313-creator/LUNA-Arbitrage/actions/runs/43719011016 — SUCCESS on commit `0cbf234f502a59cba385c234f436095828bdf772`.
- Logs inspected: 70 core + 12 Bitpin + 6 Nobitex bridge + 5 Nobitex runtime + 6 Centrifuge lifecycle = **99 tests passed, zero failures**.
- Evidence: E2 for runtime recovery orchestration using deterministic fakes. It does not upgrade the live runtime path to E4/E5.

### Remaining gate
- Live REST + WebSocket adapter probe has passed separately, but no live socket interruption has yet been injected through the complete `NobitexFeedRuntime` + `NobitexFeedBridge` + `FeedPipeline` path.
- CON-001 remains IN PROGRESS. Next task is a bounded, read-only live runtime probe with controlled interruption/reconnect evidence, then repeated recovery and sustained soak. Phase 1 remains open.


## Live Nobitex runtime recovery probe — integrated path (2026-11-15)

### Engineering artifact
- Added `tools/nobitex_runtime_live_recovery_probe.py` and `.github/workflows/nobitex-runtime-recovery.yml`.
- The probe uses the real public Nobitex REST adapter, Centrifuge WebSocket adapter, `NobitexFeedRuntime`, `NobitexFeedBridge`, `FeedPipeline` and SQLite event store.
- It injects one bounded `ConnectionError` at the adapter-stream boundary immediately after a real first-attempt WebSocket publication. The runtime must tear down the first attempt, fetch a fresh REST snapshot, open a second WebSocket subscription, reconcile a new first publication and re-enter `LIVE_TRUSTED` at connection epoch 2.
- The workflow uses only public read-only endpoints, no credentials and no order/account operations.

### Verification
- Workflow: https://github.com/malune313-creator/LUNA-Arbitrage/actions/runs/43719463499 — **SUCCESS**.
- Commit: `1e51953f34738814ef1f755379f1b250096515a2`.
- Inspected job logs show:
  - first live stream attempt established;
  - controlled stream-boundary `ConnectionError` injected after a real publication;
  - second live stream attempt established;
  - runtime returned to `LIVE_TRUSTED` with `connection_epoch=2`;
  - `reconnects_used=1` and 2 canonical market-data events persisted;
  - probe exit code 0.
- Evidence: integrated live E4 with a controlled adapter-boundary interruption and observed re-bootstrap through the actual runtime/bridge/pipeline path.

### Scope limitation — do not overclaim
- The injected fault is at the adapter async-stream boundary; it does **not** forcibly reset the underlying TCP/WebSocket socket or prove Centrifuge SDK callback behavior during a real network interruption.
- This is not yet E5 network-level fault injection, multi-cycle recovery, E6 soak, production readiness or full Phase 1 completion.
- CON-001 remains IN PROGRESS. Next: controlled socket/proxy-level fault injection or repeatable live disconnect, then multi-cycle recovery and sustained soak with defined SLOs.


## Live Nobitex TCP tunnel fault injection and recovery (2026-11-15)

### System mapping, research and design
- Reviewed the current adapter/runtime/bridge/pipeline chain and the Centrifuge Python 0.7.0 transport configuration.
- The SDK supports an explicit/environment-configured WebSocket proxy; the probe uses `WSS_PROXY` and a local HTTP CONNECT tunnel. TLS remains end-to-end between the SDK and `ws.nobitex.ir`; no TLS interception or certificate bypass is used.
- The proxy allow-lists only `ws.nobitex.ir:443` and closes the established TCP tunnel exactly once after the runtime has consumed a real first WebSocket publication.

### Engineering and live validation
- Added `tools/nobitex_runtime_tcp_recovery_probe.py` and `.github/workflows/nobitex-tcp-recovery.yml`.
- The live probe verified:
  1. first real TCP CONNECT tunnel to the Nobitex WebSocket endpoint;
  2. controlled closure of that active TCP tunnel;
  3. outer runtime recovery and a second WebSocket tunnel;
  4. fresh REST snapshot and fresh subscription/bootstrap;
  5. trust re-entry at `LIVE_TRUSTED` with `connection_epoch=2`;
  6. one reconnect consumed and two canonical persisted events.
- Workflow: https://github.com/malune313-creator/LUNA-Arbitrage/actions/runs/43720177586 — **SUCCESS**.
- Commit: `7b65e162b0f2698996df85b7fc02de49cf81c060`.
- Inspected logs show `REAL_TCP_TUNNEL_CUT`, second tunnel establishment, `LIVE_RUNTIME_TCP_RECOVERED_TRUSTED`, and exit code 0.
- Evidence: **E5 — controlled TCP-level fault injection and recovery in the running live integration**. Fault scope is a local CONNECT tunnel close; it does not represent every ISP, NAT, DNS, routing or remote exchange failure mode.

### Remaining gate
- One controlled fault/recovery cycle is proven. Multi-cycle randomized/repeated faults, different failure modes (half-open, DNS/connect timeout, proxy loss), queue pressure, and E6 sustained soak with explicit SLOs remain open.
- No production readiness claim. CON-001 and CON-005 remain IN PROGRESS; Phase 1 remains open.


## Repeated live Nobitex TCP recovery — three consecutive fault cycles (2026-11-15)

### Engineering change
- Extended the bounded public read-only TCP fault probe from a one-shot tunnel cut to three consecutive, individually identified tunnel cuts.
- The proxy tracks each CONNECT tunnel independently and closes only the intended active tunnel after the runtime has consumed a real first publication for that attempt.
- Each cycle requires the runtime to abandon the failed stream, fetch a fresh REST snapshot, establish a new WebSocket tunnel/subscription, reconcile a real publication, and advance the connection epoch before trust is restored.

### Verification
- Commit: `55dc7f9956e782453fa2cf83f8cdba2ff0710862`.
- Workflow: https://github.com/malune313-creator/LUNA-Arbitrage/actions/runs/43722623621 — SUCCESS.
- Inspected logs show:
  - TCP tunnel 1 cut, then stream attempt 2 and tunnel 2;
  - TCP tunnel 2 cut, then stream attempt 3 and tunnel 3;
  - TCP tunnel 3 cut, then stream attempt 4 and tunnel 4;
  - final `LIVE_TRUSTED`, `connection_epoch=4`, `stream_attempts=4`, `reconnects_used=3`, `tcp_cuts=3`, and `persisted_events=4`;
  - probe result `success=true`, exit code 0.
- Evidence: **E5 — three consecutive controlled TCP-level fault/recovery cycles through the live runtime/bridge/pipeline integration**.

### Scope limitation
- This validates three sequential local CONNECT tunnel closures against the Nobitex public WebSocket endpoint. It does not yet cover half-open connections, DNS failures, connection-establishment timeouts, proxy process loss, ISP/NAT/routing failures, queue pressure, long-duration soak or production SLOs.
- CON-001 and CON-005 remain IN PROGRESS. Phase 1 and the Nobitex work package remain open.


## Live Nobitex half-open data-path recovery (2026-11-15)

### Fault model
- Added a separate public read-only probe that leaves the TCP CONNECT tunnel open but pauses server-to-client byte forwarding after the runtime has consumed a real first WebSocket publication.
- The runtime's bounded publication timeout must expire, tear down the stalled stream, fetch a fresh REST snapshot, open a new WebSocket tunnel/subscription and reconcile before returning to LIVE_TRUSTED.
- The proxy does not intercept TLS or alter exchange payloads; it only withholds forwarding after the first publication.

### Verification
- Workflow: https://github.com/malune313-creator/LUNA-Arbitrage/actions/runs/43723052698 — SUCCESS.
- Commit: 36028d3f2ad9659992aa969626d906b4d49af2c4.
- Inspected logs confirm `HALF_OPEN_DATA_PATH_CREATED` with `tcp_socket_left_open=true`, then a second stream attempt and second TCP tunnel.
- Runtime returned to `LIVE_TRUSTED` at `connection_epoch=2`, with one reconnect, one half-open tunnel and two persisted canonical events; probe exit code 0.
- Evidence: **E5 — controlled half-open data-path stall and timeout-driven recovery through the live runtime/bridge/pipeline integration**.

### Scope limitation
- This is a controlled server-to-client forwarding stall in a local CONNECT proxy. It is not proof of all real-world half-open TCP, NAT, firewall, kernel or ISP behavior.
- DNS failure, connection-establishment timeout, proxy process loss, queue pressure and E6 soak/SLO remain unverified. CON-001 and CON-005 remain IN PROGRESS.


## Live Nobitex connection-establishment timeout recovery (2026-11-15)

### Fault model
- Added a bounded public read-only probe with an allow-listed local HTTP CONNECT proxy. The first CONNECT request is delayed beyond the runtime publication timeout; TLS remains end-to-end and is not intercepted.
- The runtime must cancel the stalled first attempt, perform a fresh REST snapshot request, create a second WebSocket connection/subscription, reconcile and return to LIVE_TRUSTED.

### Verification
- Workflow: https://github.com/malune313-creator/LUNA-Arbitrage/actions/runs/43762462212 — SUCCESS.
- Commit: `534b5f68892109ab0bda2e0c4b8a17de3c79c876`.
- Inspected logs confirm one delayed first CONNECT request, a second stream attempt, two established CONNECT tunnels, one reconnect, connection_epoch=2, LIVE_TRUSTED and one persisted canonical event; probe success=true, exit code 0.
- Evidence: **E5 — controlled live connection-establishment delay and timeout-driven recovery through the runtime/bridge/pipeline path**.

### Scope limitation
- The test proves a delayed CONNECT establishment path, not authoritative DNS failure, all socket connect timeout variants, or every proxy/ISP/NAT failure mode.
- A first execution failed only because the probe incorrectly expected two persisted events; runtime had successfully recovered and persisted one canonical event. The assertion was corrected to match the actual bootstrap contract, and the subsequent workflow passed.
- Proxy process loss, queue-pressure recovery, sustained E6 soak and quantified SLOs remain open. CON-001 and CON-005 remain IN PROGRESS; Phase 1 is not complete.


## Live Nobitex proxy process-loss recovery — 2026-11-16

### Work package and fault model
- Active package remains Phase 1 / Nobitex public market-data runtime recovery.
- Added `tools/nobitex_runtime_proxy_process_loss_probe.py` and `.github/workflows/nobitex-proxy-process-loss-recovery.yml`.
- The probe uses an allow-listed local HTTP CONNECT proxy for `ws.nobitex.ir:443`; it terminates the local listener and aborts active client/upstream TCP sockets after the runtime consumes a real WebSocket publication, then restarts the listener on the same port.
- TLS remains end-to-end. The test uses public read-only REST/WS market data only; no credentials, private account routes, order operations or trading are involved.

### Diagnosis and validation history
- First run failed because shutdown awaited server closure before aborting active sockets; the active handler prevented the close wait from completing. Corrected the shutdown order and retained the failed run as diagnostic evidence.
- Second run recovered the feed but the probe's assertion incorrectly required exactly epoch 2. Runtime performed an additional reconnect and reached a trusted epoch 3. Acceptance was corrected to require a reconciled trusted epoch of at least 2, rather than rejecting a valid extra recovery cycle.
- Final workflow: https://github.com/malune313-creator/LUNA-Arbitrage/actions/runs/43866468866 — **SUCCESS**.
- Final commit: `a2ffae72a8017437c6d33c70ff5816e034c20f2e`.
- Inspected job logs confirm: process loss injected; listener stopped; listener restarted on the same port; subsequent TCP tunnels established; runtime ended `LIVE_TRUSTED` at `connection_epoch=3`, with 3 stream attempts, 2 reconnects, 3 tunnels and 2 persisted canonical events; probe exit code 0.
- Evidence: **E5 — controlled local proxy process-loss fault injection and live runtime/bridge/pipeline recovery**.

### Scope limitation and remaining gate
- This is a controlled local proxy process-loss/restart simulation, not proof of every production proxy supervisor, container/host crash, DNS resolver failure, ISP/NAT or remote exchange outage.
- Authoritative DNS failure, queue-pressure recovery, sustained E6 soak, quantified recovery SLOs and full deployment behavior remain unverified.
- CON-001 and CON-005 remain IN PROGRESS. The Nobitex work package and Phase 1 remain open.


## Live Nobitex transient DNS-failure recovery — 2026-11-17

### Fault model and scope
- Added `tools/nobitex_runtime_dns_recovery_probe.py` and `.github/workflows/nobitex-dns-recovery.yml`.
- The public read-only probe injects one transient `socket.gaierror(EAI_AGAIN)` at the local HTTP CONNECT proxy's upstream name-resolution boundary for `ws.nobitex.ir:443`. TLS remains end-to-end; the proxy does not intercept exchange payloads.
- After the one injected resolver error, the proxy uses normal upstream resolution. The actual Nobitex runtime must retry, obtain a fresh REST snapshot, establish a new WS tunnel/subscription, reconcile a real publication and return to `LIVE_TRUSTED`.

### Diagnosis and verification
- First run failed before testing recovery because the probe's CONNECT parser used incorrectly escaped CRLF byte literals. The proxy waited for the wrong delimiter and the runtime exhausted retries. The source was corrected to parse `b"\\r\\n\\r\\n"`; the injected failure now returns an explicit HTTP 502 CONNECT response.
- Workflow: https://github.com/malune313-creator/LUNA-Arbitrage/actions/runs/43869984796 — **SUCCESS**.
- Commit: `744b49bd01e11a096402a680637cedf4e4eec21d`.
- Inspected job logs show one injected `EAI_AGAIN` for `ws.nobitex.ir`, a subsequent successful CONNECT tunnel, a second runtime stream attempt and tunnel, then `LIVE_TRUSTED` at `connection_epoch=2`, one reconnect, one persisted canonical event, `success=true` and exit code 0.
- Evidence: **E5 — controlled transient DNS-resolution failure at the local proxy upstream resolver boundary, followed by live runtime/bridge/pipeline recovery**.

### Scope limitation and remaining gate
- This is not an authoritative DNS-server outage, host operating-system resolver failure, DNS cache poisoning/expiry test, or proof of all DNS/network failure modes. The injected exception occurs at the probe's local proxy resolver boundary.
- Queue-pressure/overflow recovery, sustained E6 soak, quantified operational SLOs and production proxy/container supervision remain unverified. CON-001 and CON-005 remain IN PROGRESS; Phase 1 and the Nobitex work package are not complete.
