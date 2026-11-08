# LUNA Connectivity — GitHub Research & Delivery Plan

## Scope change
This work adds a reusable five-exchange, public-market-data connectivity subsystem to LUNA. It does not authorize cross-exchange trade execution or live order placement. The existing Nobitex spot research/paper engine remains isolated from this connectivity expansion until a separately reviewed integration contract is approved.

## Target exchanges
Nobitex, Wallex, Bitpin, Tabdeal, Ramzinex.

## Current repository baseline observed
- Repository: malune313-creator/LUNA-Arbitrage (private), default branch: main.
- README describes a deterministic Nobitex-only spot research/paper system and says cross-exchange arbitrage is outside current scope.
- README's summary mentions Increment 1.6 / 152 tests; docs/PROJECT_MASTER_PLAN.md describes Increment 1.7 / 155 offline tests and says the local source package is not yet synchronized to GitHub. Reconcile this documentation discrepancy before claiming a repository release.
- The master plan marks end-to-end integration, release, and operational monitoring as incomplete.
- Connectivity expansion is therefore a new, separately versioned workstream, not a claim that the existing engine already supports five exchanges.

## Preliminary public GitHub research leads
These are research candidates, not approved dependencies or proof of path independence:
1. https://github.com/sepehr071/iran-crypto-mcp — read-only public market data adapters for Nobitex, Wallex, Bitpin, Ramzinex, Tabdeal and additional Iranian venues. Inspect exchanges.py, http.py, tests, endpoint provenance, proxy behavior, license and recent commits.
2. https://github.com/ARaminco/gisoo-trader — Iranian exchange adapter patterns and normalized connector structure. Inspect docs/exchanges.md, adapter code, tests, license and status claims.
3. https://github.com/nobitex/docs-api — official Nobitex API documentation repository.
4. https://github.com/bitpin-dev/bitpin-sdk — official Bitpin SDK; inspect REST/WebSocket coverage, supported methods, release activity, license and tests.
5. https://github.com/ccxt/ccxt — evaluate exchange implementation and unified market-data interface coverage; do not assume support or endpoint freshness without source inspection.
6. https://github.com/ccxt/ccxt — evaluate rate-limit and retry design only as a reference; LUNA must own its failover policy and data-integrity checks.

## Important preliminary finding
An inspected public implementation has a shared HTTP layer and multiple exchange endpoint constants. It also contains a proxy list that rotates after some network/403 conditions. LUNA must not copy proxy/IP rotation or browser-fingerprint behavior to evade exchange access controls. Inspect only for lessons about bounded concurrency, response caps, timeouts, error classification, caching, and test transport injection. A 403/policy block must be treated as an access-policy state, not automatically bypassed.

## Research workflow
### R1 — Official sources
For each exchange, collect official API documentation, changelog, SDK repositories, status page, terms, rate limits, WebSocket protocol, symbol/market metadata, public endpoint availability, and maintenance notices. Record exact URLs and access date.

### R2 — GitHub discovery
Use repository search and code search for exchange names plus: api, websocket, socket.io, centrifugo, orderbook, depth, trades, ticker, candles, sdk, reconnect, heartbeat, sequence, rate limit, retry, circuit breaker. Search official organizations first, then community repositories.

### R3 — Candidate review
Inspect source and tests. Score each candidate:
- official provenance and endpoint legitimacy: 25%
- functional coverage for required data types: 20%
- test quality and reproducibility: 15%
- maintenance and release activity: 10%
- protocol correctness / reconnect-resync behavior: 15%
- license compatibility and security posture: 15%

Do not use the score as a substitute for hard gates: incompatible license, unauthorized endpoint use, untested protocol claims, or unsafe security behavior disqualifies reuse.

### R4 — Endpoint and path inventory
For each exchange and data type, record:
- primary host/path/protocol;
- documented alternative host/path/protocol, if any;
- whether alternate path is same origin/CDN/upstream;
- whether data semantics match;
- freshness and rate limits;
- authentication requirements;
- allowed network regions and terms;
- fallback degradation (e.g. REST snapshot instead of streaming deltas);
- evidence URL, date and confidence.

### R5 — Controlled experiments
From the intended deployment locations, perform only permitted read-only tests:
- DNS resolution and TTL observation;
- TCP/TLS connect latency;
- HTTPS response and status distribution;
- WebSocket connect, heartbeat and reconnect;
- data freshness and payload validity;
- rate-limit behavior under conservative request rates;
- failover and failback under simulated local faults.
Do not stress public endpoints or probe hidden paths. Use mocks/fixtures for fault injection; live tests must be explicitly enabled and rate-limited.

## Proposed architecture
- Exchange Registry: one immutable config per exchange.
- Exchange Adapter: exchange-specific protocol and schema handling.
- Path Catalog: P1/P2/P3 definitions and capability metadata.
- Path Controller: priority selection, health, circuit breaker, retry budget, cooldown, controlled failback.
- Network Transport: DNS/TLS/HTTP/WebSocket configuration, connection pooling and approved egress selection.
- Data Quality Gate: timestamp freshness, schema validation, sequence integrity, duplicate/out-of-order detection.
- Normalizer: Decimal-safe canonical event schema, native units retained with explicit quote-unit metadata.
- Event Bus: bounded queues and backpressure; never silently drop book deltas.
- Archive: raw evidence plus normalized events with schema version and source path.
- Observability: per-exchange/path metrics, structured logs, alerts and audit trail.

## Required per-exchange deliverable
A path matrix with P1/P2/P3 for each data type. A single exchange-wide chain is insufficient where ticker, order book, trades and candles have different endpoint capabilities.

## Initial path-selection policy
- P1 is the best documented, measured path for a given exchange + data type.
- P2 is used only after P1 is unhealthy or data-invalid, and only if it can provide the required data semantics or explicitly marks degraded service.
- P3 is the final compliant recovery option.
- Do not switch on ordinary 4xx symbol errors.
- Handle 429 with Retry-After and a rate-limit cooldown; use another documented route only if the exchange permits it.
- Treat 401/403 as auth/policy failures; no access-control evasion.
- On WebSocket order-book reconnect, rebuild from a fresh snapshot and documented sequence rules before declaring the book healthy.
- Failback only after a configurable run of successful probes and a stability period.

## Metrics and target
Measure separately:
- P1 first-attempt valid-session success ratio;
- P1 traffic share during healthy operation;
- P2/P3 activation frequency and duration;
- time to detect, switch and recover;
- data freshness and gap duration;
- latency p50/p95/p99;
- order-book sequence gaps and resync count;
- per-path error/status distribution.

The user's “90% P1” objective is an empirical acceptance target over a defined observation period, not a guaranteed uptime claim. Publish denominators, sample size, time range and data-type scope.

## Delivery phases and exit evidence
1. System Mapping — current LUNA map, scope boundary, dependencies, failure domains.
2. Research — official docs and GitHub evidence register.
3. Exploration — candidate protocols, endpoints, transport and library alternatives.
4. Evaluation — scoring, license/security review, feasibility and measured baseline.
5. Requirements & Specification — FR/NFR, SLOs, failure taxonomy and acceptance tests.
6. Modeling — state machine, event schemas, timestamps, sequence and data-quality rules.
7. Architecture Design — per-exchange path catalog and module boundaries.
8. Engineering — adapters, controller, transport, quality gate, metrics and archive.
9. Validation — contract, unit, property and mocked fault-injection tests.
10. Problem Diagnosis & Resolution — root-cause register and regression tests.
11. Integration & System Testing — five-exchange read-only pipeline and independent-failure tests.
12. Optimization — measured latency, CPU, memory, queue and reconnect tuning.
13. Completion & Release — versioned paper/read-only release, CI, SBOM, runbooks and rollback.
14. Monitoring & Maintenance — dashboards, alerts, endpoint-change watch and scheduled compatibility tests.

## Immediate next actions
1. Reconcile README and master-plan test/increment counts.
2. Review existing source tree and avoid replacing the current Nobitex implementation.
3. Inspect all candidate GitHub repositories and licenses in detail.
4. Verify official documentation for all five exchanges.
5. Build an evidence-backed path/capability matrix before coding adapters.
6. Add contract tests and failover state-machine tests before live integration.
