# LUNA MDI — Market Data Acquisition Models & Technology Evaluation

Date: 2026-11-08  
Branch: feature/luna-multi-exchange-connectivity  
Status: Research synthesis and proposed design; not implementation evidence.

## 1. Executive conclusion

The recommended direction is a **hybrid, event-driven, fault-isolated acquisition architecture**:

- Per exchange and per data capability, use a strict priority chain (P1 → P2 → P3) with controlled failover and failback.
- Use WebSocket/Socket.IO for low-latency continuous updates where officially supported.
- Use REST for initial snapshots, metadata, reconciliation and degraded polling where the semantics permit it.
- Use a separate internal event/data plane so exchange adapters do not call analytical engines directly.
- Preserve raw events and provenance; validate sequence/freshness before publishing canonical data.
- Use Python initially because the existing LUNA codebase is Python. Add Rust selectively for measured hot paths (parsing, book updates, event queues) rather than rewriting the entire project.
- Keep independent process supervision and, if justified by measured risk, a separately hosted standby deployment. Do not assume a second URL is an independent failure domain.

This design is a resilience target, not a guarantee of uninterrupted service. Provider-side outages, shared upstream failures, network partitions and policy blocks can affect every path.

## 2. What established systems do

### 2.1 Hummingbot
Hummingbot documents exchange connectors that acquire real-time and historical market data through WebSocket and/or REST. Its order-book architecture separates the exchange-facing data source from the order-book tracker. The data source collects, parses and queues messages; the tracker applies snapshots and diffs while maintaining timestamp/nonce state. Its documentation recommends periodic snapshots as a safeguard when local book continuity may have been lost.

References:
- https://hummingbot.org/connectors/
- https://hummingbot.org/connectors/connectors/architecture/
- https://hummingbot.org/docs/

Useful patterns for LUNA:
- adapter per venue;
- data-source/tracker separation;
- explicit sequence/timestamp handling;
- snapshot reconciliation;
- normalized internal connector contracts.

Do not assume Hummingbot's complete trading connector is appropriate for LUNA's read-only MDI scope.

### 2.2 NautilusTrader
NautilusTrader documents a Rust-native core with Python used as a control plane for strategy logic, configuration and orchestration. Its architecture uses event-driven messaging, publish/subscribe, ports-and-adapters and asynchronous network adapters. It separates data clients, a data engine, cache/message bus and other runtime components.

References:
- https://nautilustrader.io/docs/latest/concepts/architecture/
- https://nautilustrader.io/docs/latest/concepts/overview/
- https://nautilustrader.io/docs/latest/developer_guide/adapters/

Useful patterns for LUNA:
- Rust for performance-sensitive core components;
- Python for configuration/orchestration/research;
- event-driven internal distribution;
- adapter boundary around exchange-specific protocols;
- explicit lifecycle, channels and fault containment.

### 2.3 Freqtrade
Freqtrade documents WebSocket consumption through CCXT Pro and REST fallback when WebSocket is unavailable or disabled. Its documentation also notes that rollout/coverage is limited by stream type and supported exchange, which is an important reminder that a fallback must be assessed per capability, not assumed universal.

References:
- https://www.freqtrade.io/en/2025.3/configuration/

Useful pattern:
- WS primary and REST fallback can improve continuity for suitable data types.
- The fallback does not automatically preserve full order-book delta continuity or equivalent freshness.

### 2.4 Exchange protocol lesson
Binance's public WebSocket documentation is a useful general example of why feed handling must be protocol-aware: it documents planned connection lifetimes, ping/pong behavior, connection limits and a precise snapshot-plus-diff order-book reconstruction procedure. It explicitly instructs clients to discard and rebuild a local book after a detected sequence gap.

Reference:
- https://github.com/binance/binance-spot-api-docs/blob/master/web-socket-streams.md

This is a protocol example, not an endpoint recommendation for the five Iranian exchanges. LUNA must implement each exchange's own documented sequence rules.

## 3. Data acquisition methods

| Method | Primary purpose | Strength | Limitation |
|---|---|---|---|
| WebSocket / Socket.IO stream | Live trades, quotes and book deltas | Low-latency push updates | Disconnects, sequence gaps, heartbeat and subscription lifecycle |
| REST snapshot | Initial/recovery order-book snapshot | Rebuilds a known point-in-time state | Not a continuous delta stream; request limits and latency |
| REST polling | Metadata, ticker, candles, degraded updates | Simple and broadly available | Polling delay, rate limits, possible stale observations |
| Historical archive/replay | Research, recovery analysis and deterministic replay | Reproducible testing and diagnostics | Not a live replacement |
| Internal event bus | Distribute validated events to consumers | Decouples adapters from engines | Requires bounded queues, backpressure and consumer recovery |

LUNA should not treat all methods as interchangeable. Each adapter must publish a capability matrix: ticker, best bid/ask, order-book snapshot, incremental order-book stream, trades, candles and market metadata.

## 4. Four acquisition topology models

### Model A — Sequential per-exchange fallback (baseline)

    Exchange Adapter
       |
       v
    P1: Primary WS
       | healthy + valid
       +----------------------> Data Quality Gate
       |
       | failure / stale / invalid
       v
    P2: REST snapshot or documented alternate stream
       | valid for required capability
       +----------------------> Data Quality Gate
       |
       | failure
       v
    P3: documented tertiary route (if verified)
       |
       v
    Data Quality Gate

Properties:
- Exactly one selected active path per exchange/capability by default.
- P2 is activated only after P1 failure; P3 only after P2 failure.
- Probe inactive paths conservatively if allowed by provider policy.
- Controlled failback to P1 after consecutive successful probes and a stability window.
- Lowest operational complexity and network cost.

Best use: first production milestone and all exchanges where only a small number of documented paths exist.

Limitation: if P1 and P2 share DNS/CDN/origin/upstream, a common-mode outage can break both.

### Model B — Active primary + warm standby (recommended baseline enhancement)

    P1 Active Stream --------------------+
       |                                  |
       v                                  v
    Sequence / Freshness Gate        P2 Warm Health Probe
       |                                  |
       +----------> Validated Bus <-------+
                         |
                 P1 failure detected
                         |
                 activate P2 and rebuild
                 snapshot/stream state

Properties:
- P1 carries normal production data.
- P2 is not a competing source by default; it is kept warm with permitted lightweight probes or a standby session if allowed and affordable.
- On P1 failure, promote P2, obtain a fresh snapshot where required, resynchronize, then publish only after integrity checks.
- Avoids waiting for a cold DNS/TCP/TLS/WebSocket handshake where a permitted warm session is feasible.

Best use: critical feeds where provider limits and connection budgets permit warm standby.

Limitation: warm sessions may consume connection quotas, rate limits and resources. It does not eliminate shared upstream or venue-side failures.

### Model C — Dual-feed shadow validation / active-active observation

    P1 Stream ---------> P1 Validator ----+
                                          |
                                          +--> Deterministic Selector --> MDI
                                          |
    P2 Stream ---------> P2 Validator ----+
               |
        Compare freshness, sequence,
        event coverage and price/book divergence

Properties:
- Two feeds may be observed simultaneously.
- One feed remains the authoritative selected source for a given exchange/capability; the second is a shadow/validation source unless a defined arbitration policy is met.
- Useful for measuring path divergence, detecting silent stalls and evaluating whether a purported alternative is truly useful.
- Can shorten detection of silent corruption or staleness.

Best use: limited, high-value markets and controlled reliability experiments.

Limitation: more API load, cost, complexity and possible rate-limit risk. Do not merge two order-book delta streams unless the exchange explicitly defines how to reconcile them. Never let arrival order alone determine truth.

### Model D — Multi-process / multi-region hot standby

    Primary Region / Node                  Standby Region / Node
    +----------------------+               +----------------------+
    | Exchange adapters   |               | Exchange adapters    |
    | P1/P2 controllers    |               | P1/P2 controllers     |
    | Quality + event bus  |               | Quality + event bus   |
    +----------+-----------+               +----------+-----------+
               |                                       |
               +-------- Health / Lease / Epoch -------+
                               |
                       Consumer Gateway

Properties:
- Separate process and deployment failure domains.
- Supervisor restarts crashed workers; standby can assume service after a lease/health decision.
- Requires split-brain prevention, epoch/fencing tokens, replay/rebuild rules and explicit source ownership.
- Regions and egress routes must be permitted by exchange terms and applicable policy.

Best use: later production hardening after single-node behavior is measured.

Limitation: much more operational complexity. Two regions do not guarantee independent paths if they share provider-side DNS, CDN, origin or upstream.

## 5. Recommended LUNA combination

Adopt a staged hybrid:

- **Phase 1:** Model A for all five exchanges, with per-exchange/per-capability isolation, strict P1→P2→P3 selection, data-quality gating and internal event distribution.
- **Phase 2:** Model B for critical order-book/trade feeds where connection limits and exchange terms permit a warm standby.
- **Phase 3:** Model C for selected markets to measure path divergence and silent feed failure; do not duplicate all streams blindly.
- **Phase 4:** Model D only when measured availability objectives, operational capacity and deployment budget justify it.

This balances reliability, speed, implementation risk and exchange rate limits.

## 6. Programming language decision

### Current repository reality
The GitHub README and master plan describe the current LUNA implementation as Python-based, with public REST/WebSocket adapters, Decimal order-book normalization, reconnect/resynchronization, a feed hub and historical JSONL archive. The README reports 152 offline tests for its reviewed local Increment 1.6 baseline, while the master plan reports 155 offline tests for local Increment 1.7. The discrepancy and local-vs-GitHub source synchronization must be reconciled before implementation claims or release.

### Recommended two-language strategy: Python + Rust

**Python — control plane and existing LUNA integration**
- configuration and exchange registry;
- lifecycle orchestration and policy;
- analytical and quantitative engines;
- historical research, reporting and tests;
- initial adapter implementation where existing code is already proven.

**Rust — measured hot paths**
- high-throughput event parsing/normalization;
- order-book update engine;
- bounded low-latency queues and fan-out;
- CPU-intensive validation or aggregation if benchmarks justify it.

Use a narrow, versioned boundary (for example PyO3 bindings or a local IPC contract) between Rust components and Python orchestration. Do not introduce Rust merely for prestige: first benchmark end-to-end latency, queue wait, CPU, allocations, event throughput and recovery time. Network and exchange latency may dominate language overhead.

### Alternatives
- Python only: fastest delivery and simplest maintenance, suitable until a measured bottleneck appears.
- Rust only: strong performance and memory-safety potential, but higher initial development and integration cost for the existing Python project.
- Go: a credible alternative for standalone network services and operational simplicity, but adding Go plus Python plus Rust would create unnecessary language/toolchain complexity at this stage.

Decision: keep Python as the project language now; add Rust as the second language only for isolated components with measured performance benefit. Do not add Go in the initial design.

## 7. Performance design

Measure end-to-end stages separately:
1. socket receive to raw message timestamp;
2. parse/validation duration;
3. sequence/book update duration;
4. queue wait and fan-out delay;
5. consumer receive time;
6. source event-time to local receive-time lag.

Use:
- async I/O for network-bound adapters;
- one bounded queue per exchange or feed partition;
- isolated workers so one slow exchange cannot block another;
- efficient typed parsing and minimal copying on hot paths;
- Decimal-safe financial values at canonical boundaries;
- batching only where it does not violate ordering/latency requirements;
- backpressure and explicit overload state;
- no unbounded task creation or unbounded queues;
- separate control-plane operations from market-data hot path;
- monotonic clock for local durations and wall-clock timestamps for cross-system context.

Do not optimize only for average latency. Record p50, p95, p99, p99.9, maximum, event loss, stale duration and recovery time under load.

## 8. Failure handling and integrity requirements

- DNS/TCP/TLS failure: bounded retry with jitter and path transition policy.
- WebSocket disconnect or missed heartbeat: invalidate stream continuity, reconnect and resubscribe.
- Sequence gap: invalidate the local order book, fetch a fresh snapshot and resynchronize using official venue rules.
- Stale stream without disconnect: detect by event age and heartbeat/data-progress watchdogs.
- HTTP 429: honor Retry-After and cooldown; never rotate IPs to evade limits.
- HTTP 401/403 or regional/policy block: mark POLICY_BLOCKED; do not bypass.
- Invalid symbol or malformed request: configuration/protocol error, not a generic network retry.
- Schema drift: quarantine invalid event, alert and preserve raw evidence.
- Slow consumer: apply bounded backpressure; do not silently drop critical book deltas.
- Process crash: supervisor restart; rebuild state from a fresh snapshot and valid stream.
- Common-mode outage: report unavailable rather than fabricate or cross-substitute another exchange's order book.

## 9. Internal data flow contract

Every event should carry:
- exchange and native symbol;
- canonical market and quote-unit identity;
- event type and schema version;
- path ID, P1/P2/P3 priority, protocol and endpoint ID;
- source timestamp (if supplied), local receive timestamp and monotonic receive marker;
- sequence/update ID where supplied;
- raw payload reference or archive offset;
- validation state, freshness and degradation reason;
- adapter/configuration version.

Consumers should subscribe to typed, validated events rather than reading exchange sockets or adapter internals.

## 10. Metrics and acceptance criteria

Minimum per-exchange/per-capability metrics:
- P1 first-attempt valid-session success ratio;
- P1 usage share during healthy periods;
- P1/P2/P3 transition count and duration;
- time to detect failure and time to restore valid data;
- stale-data duration and sequence-gap count;
- snapshot rebuild success ratio and duration;
- p50/p95/p99/p99.9 processing and queue latency;
- queue depth, backpressure and explicit event loss;
- cross-path divergence and common dependency classification.

The 90% P1 objective is measured, not guaranteed. Report numerator, denominator, sample count, time window and confidence interval.

Acceptance tests:
1. Kill P1 while P2 is healthy: only that exchange/capability transitions.
2. Kill P1 and P2: P3 is tried only if documented, eligible and capability-compatible.
3. Restore P1: controlled failback occurs only after stable probes.
4. Drop one delta: book becomes invalid and is rebuilt; no stale book is served as valid.
5. Stall stream without disconnect: watchdog detects no progress.
6. Saturate one exchange queue: other exchange workers remain responsive.
7. Crash/restart an adapter: subscriptions are restored and book rebuilt safely.
8. Replay identical fixtures/configuration: normalized outputs and fusion calculations are deterministic.
9. Return 429/403: cooldown/policy behavior occurs without evasion.
10. Simulate shared DNS/CDN/origin outage: system reports common-mode failure instead of falsely claiming route independence.

## 11. LUNA repository observations and next work

Repository: malune313-creator/LUNA-Arbitrage  
Current feature branch: feature/luna-multi-exchange-connectivity

README on main describes a Python, single-exchange Nobitex Spot research/paper system with public REST/WebSocket adapters, order-book normalization, reconnect/resynchronization, a feed hub and JSONL archive. It reports 152 offline tests in the reviewed Increment 1.6 summary. The master plan reports 155 offline tests for local Increment 1.7 and notes the local package is not synchronized to GitHub. This must be reconciled.

The connectivity branch currently contains design/research documentation; no five-exchange production implementation is claimed.

Next technical steps:
1. Inspect and map actual source files and dependency versions once the full source package is available in GitHub.
2. Reconcile source synchronization and test-count discrepancy.
3. Define MDI adapter interfaces around existing proven Nobitex feed code rather than replacing it.
4. Implement path controller and tests with mocked transports.
5. Implement a single-exchange vertical slice first, then add the remaining exchange adapters.
6. Benchmark before introducing Rust.
7. Only then evaluate warm standby, shadow feed and multi-region deployment.

No live-trading connection, order execution or trading decision is part of this workstream.
