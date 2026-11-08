# LUNA — Master Delivery Plan and 14-Stage Governance

## Primary objective and product boundary

**Current priority: reliable, correct, multi-route public market-data acquisition for each exchange.** LUNA must obtain each venue's own market data through multiple documented and operationally independent routes where available. If one route is blocked, rate-limited, unavailable, delayed, or returns invalid data, the collector should move to another verified route for that same venue and market.

The immediate deliverable is a resilient read-only data-acquisition layer for Nobitex, Wallex, Bitpin, Tabdeal and Ramzinex. Arbitrage scanning, profitability decisions, portfolio/risk logic, dashboards and execution are secondary and must not distract from proving the correctness and continuity of the data layer. No live order placement, cancellation, amendment, withdrawal or private-account trading is in scope.

A fallback must never silently substitute another exchange's order book. A route is not considered independent merely because it has a different URL or hostname; shared upstream infrastructure must be identified where evidence is available. Unknown or unverified routes stay disabled until their contracts are established.

All financial values use Decimal. No generative AI or LLM participates in data validation or trading decisions.

## Data acquisition invariants

1. **Venue isolation:** every route, health state, retry policy and fallback decision is scoped to one venue.
2. **Market identity:** fallback data must match the exact venue, market/pair, quote/base assets and market type.
3. **Verified routes only:** enable a route only after its host, path, protocol, payload schema and access behavior are documented and tested.
4. **Independent redundancy:** prefer distinct documented transports and infrastructure; explicitly mark shared-host/shared-upstream dependencies.
5. **Fail closed:** stale, malformed, partial, crossed, unsorted, wrong-market, timestamp-invalid or sequence-inconsistent books are rejected.
6. **Controlled failover:** classify failures, honor Retry-After and documented limits, use bounded backoff/circuit breakers, and do not evade restrictions by rotating IPs/domains.
7. **Recovery:** probe a recovered primary route safely and switch back only after fresh, valid data and reconciliation.
8. **Traceability:** persist venue, route ID, endpoint, receive time, source timestamp, status, validation outcome and failover/recovery events.
9. **No false continuity:** if all routes for a venue fail, mark that venue unavailable; never manufacture continuity with another venue's data.

## Mandatory 14-stage lifecycle

| # | Stage | Required evidence / exit gate | Current assessment |
|---:|---|---|---|
| 1 | System Mapping | Scope, actors, data flows, route topology and failure paths | IMPLEMENTED BUT NOT VALIDATED |
| 2 | Research | Official route contracts, limits, host independence and protocol evidence | IMPLEMENTED BUT NOT VALIDATED — live compatibility pending |
| 3 | Exploration | Primary/secondary route alternatives and dependency analysis | IN PROGRESS |
| 4 | Evaluation | Route reliability, correctness, coverage and failure-mode acceptance criteria | IN PROGRESS |
| 5 | Requirements & Specification | Versioned per-venue route and data-quality requirements | PARTIALLY IMPLEMENTED |
| 6 | Modeling | Canonical book, source timestamps, route health, freshness and sequence models | PARTIALLY IMPLEMENTED |
| 7 | Architecture Design | Per-venue isolation, route manager, transport and recovery design | IMPLEMENTED BUT NOT VALIDATED |
| 8 | Engineering | Transport, parsers, rate limits, route switching and persistence | PARTIALLY IMPLEMENTED — foundation only |
| 9 | Validation | Fixtures, contract tests, CI, read-only smoke and soak evidence | CI GREEN for current scaffold; venue contracts not yet validated |
| 10 | Problem Diagnosis & Resolution | Failure taxonomy, defect register and regression evidence | IN PROGRESS |
| 11 | Integration & System Testing | Multi-route outage, failover, recovery and data continuity tests | NOT IMPLEMENTED |
| 12 | Optimization | Measured latency, freshness, availability and resource benchmarks | NOT VALIDATED |
| 13 | Completion & Release | Versioned, reproducible read-only data collector release | NOT IMPLEMENTED |
| 14 | Monitoring & Maintenance | Route health, source quality, alerts, retention and recovery drills | NOT IMPLEMENTED |

A completed increment does not make the whole product production-ready. Promote status only with listed evidence.

## Current data-fabric foundation

- Python 3.12+ standalone package and packaging metadata.
- Decimal-safe parser and immutable order-book/health models.
- Order-book identity, freshness, positivity, sorting and crossed-book validation.
- HTTPS GET-only endpoint policy with exact host/path allowlists.
- Deterministic failover selection constrained to one venue.
- Initial five-venue route registry; unverified WebSocket contracts disabled.
- GitHub Actions CI passed on Python 3.12 and 3.13 for the current scaffold.
- No concrete HTTP/WebSocket clients, venue payload parsers, sequence-aware book builder, rate limiter, archive, dashboard, live smoke or soak tests yet.

## Original LUNA source package status

The original reviewed src/luna, original test suite and original project metadata are not present in this GitHub repository. The locally reported Increment 1.7 result (155 offline tests) is not a GitHub-verified result. Synchronize the exact reviewed package before claiming reproducibility or integrating the new fabric with its internal models.

## Next increments — reordered around the new priority

1. **Data route inventory:** per venue, document every candidate public route, protocol, host, path, payload, rate limit, timestamp semantics and upstream dependency; classify as verified, candidate or disabled.
2. **Transport foundation:** strict GET-only HTTP transport, WebSocket lifecycle abstraction, timeouts, bounded retries, Retry-After handling, backoff and per-route health.
3. **Venue adapters:** implement and fixture-test Nobitex, Bitpin and Ramzinex documented public routes; implement Wallex only after exact Socket.IO/REST contract verification; keep Tabdeal disabled until exact Spot order-book route and schema are verified.
4. **Same-venue failover and recovery:** route state machine, circuit breaker, snapshot resync, source reconciliation, safe primary recovery and event audit.
5. **Data correctness and persistence:** canonical schemas, Rial/Toman unit metadata, timestamp/sequence checks, durable raw and normalized archive.
6. **Multi-route outage testing:** simulate blocked host, timeout, 429, 5xx, malformed payload, stale book, sequence gap, primary recovery and all-routes-down.
7. **Operational observability:** per-route uptime, freshness, latency, error class, switch count, recovery count and alerts.
8. **Only after data-layer acceptance:** connect to the existing single-venue paper pipeline and consider any broader research functionality.

## Release gates

- Each enabled route has documented official/public contract evidence and fixture tests.
- Failover is proven to remain within the same venue and exact market.
- Shared infrastructure dependencies are recorded; no false claim of independent redundancy.
- All-routes-down state is explicit and safe.
- Clean install and green CI on supported Python versions.
- Tests cover stale/skewed data, sequence gaps, disconnect/restart, 429/Retry-After, malformed responses, failover and recovery.
- No exchange write/private-account capability or secrets.
- Health metrics, structured logs, retention and recovery runbooks exist.
