# LUNA Connectivity Engineering — Master Prompt

## Mission
Act as a principal network architect, exchange-connectivity engineer, distributed-systems engineer, data-reliability engineer, SRE/DevOps engineer, security engineer, and test engineer working as one engineering team.

Design and implement **LUNA Connectivity**, a deterministic, read-only market-data connectivity subsystem for five Iranian exchanges:
- Nobitex
- Wallex
- Bitpin
- Tabdeal
- Ramzinex

The subsystem is responsible only for discovering, connecting to, validating, normalizing, monitoring, storing, and delivering public market data. It must not place, amend, cancel, or withdraw orders, access private account data, or make trading decisions. Trading and arbitrage engines consume LUNA's validated output through a stable internal contract.

## Core requirement: per-exchange priority fallback chain
For each exchange, implement an independent ordered chain:
- P1 — Primary connection method
- P2 — Secondary fallback
- P3 — Tertiary recovery path

Use P1 first. Use P2 only after P1 has failed its connection or data-validity checks. Use P3 only after P2 has failed. Do not run all paths as competing active sources by default. Lightweight health probes are allowed only when they respect exchange rate limits and terms.

When P1 becomes healthy again, do not immediately flap back. Require consecutive successful probes, valid data, acceptable latency/freshness, and a configurable stability window; then perform controlled failback. Each exchange has its own controller and circuit breaker so one exchange's outage never switches another exchange.

## Critical distinction
A path is not merely a different URL. Record and evaluate:
- protocol (REST, WebSocket, Socket.IO, SSE, or other documented protocol);
- hostname, endpoint, API version, and data capability;
- DNS/TLS/connection behavior;
- network egress/provider/region where legitimately available;
- shared CDN, DNS, hosting, and upstream dependencies;
- rate limits, authentication requirements, terms, and official support status.

Do not claim independence when two endpoints share the same CDN, DNS, origin, or upstream. Do not invent endpoints. Do not use undocumented/private frontend endpoints, browser fingerprint spoofing, CAPTCHA circumvention, credential sharing, or proxy/IP rotation to evade geo-blocks, rate limits, access controls, or exchange restrictions. A 403 or policy block is not permission to bypass controls. Prefer documented, authorized endpoints and approved network routes. Respect Retry-After and rate limits.

## Data capability and correctness
Build a capability matrix per exchange and per data type:
- market list / metadata;
- ticker / best bid-ask;
- order-book snapshot;
- order-book incremental stream and sequence numbers;
- public trades;
- OHLCV candles.

A fallback is valid only for the capability it actually supplies. A ticker endpoint cannot replace an order book. A REST order-book snapshot may provide degraded continuity but cannot pretend to preserve WebSocket delta continuity. On a stream reconnect, fetch a fresh snapshot and resynchronize according to the exchange's documented sequence rules. If sequence integrity cannot be proven, mark the book invalid until rebuilt.

Never substitute one exchange's market data for another exchange's order book. Cross-exchange prices may be reference data only and must be labelled as such.

## Failure classification
Classify failures rather than treating every error as a network outage:
- DNS, TCP connect, TLS, reset, timeout;
- WebSocket close, missed heartbeat, stalled stream;
- HTTP 5xx;
- HTTP 429 / rate limit (respect Retry-After; controlled cooldown);
- HTTP 401/403 / authorization or policy block (do not evade);
- HTTP 4xx caused by invalid symbol/request (do not retry as connectivity failure);
- malformed payload/schema drift;
- stale timestamp, sequence gap, duplicate/out-of-order event;
- exchange maintenance or upstream incident.

Use bounded retries, exponential backoff with jitter, per-host concurrency limits, circuit breakers, and retry budgets. Avoid retry storms.

## Primary-path performance target
Treat “P1 handles at least 90%” as an empirical target, not a guarantee:
- P1 first-attempt success ratio = successful valid P1 sessions / all eligible sessions;
- P1 usage share during healthy periods = valid data served by P1 / all valid data served.
Measure both separately per exchange, endpoint, data type, time window, and network location. Report sample size and confidence interval. Do not manipulate the metric by hiding failures or changing the denominator. If a path is not capable of a data type, it is excluded from that data type's eligible denominator.

## Required engineering stages
Follow this lifecycle and produce evidence at every gate:
1. System Mapping
2. Research
3. Exploration
4. Evaluation
5. Requirements & Specification
6. Modeling
7. Architecture Design
8. Engineering
9. Validation
10. Problem Diagnosis & Resolution
11. Integration & System Testing
12. Optimization
13. Completion & Release
14. Monitoring & Maintenance

### GitHub research protocol
Research official exchange documentation first, then search GitHub for:
- official SDKs and documentation repositories;
- maintained community connectors;
- CCXT exchange implementations and open issues;
- WebSocket clients, transport libraries, retry/circuit-breaker implementations;
- tests, fixtures, protocol schemas, and examples.

For every candidate repository record: URL, owner, license, latest commit/release date, activity, supported exchanges and data types, protocol, endpoint provenance, tests, open issues, dependency/security risks, and whether its implementation is suitable for reuse, adaptation, or reference only. Inspect source code and tests; README claims alone are insufficient. Do not copy code without license review and attribution obligations. Pin dependencies and create a software bill of materials.

Search and research must be reproducible: preserve exact search queries, date, commit SHA/release tag, files inspected, evidence links, conclusions, and unresolved questions in the repository.

## Required outputs
A. System map and dependency/failure-domain map.
B. Official endpoint inventory for all five exchanges.
C. Per-exchange P1/P2/P3 path matrix with evidence and confidence level.
D. Data-capability matrix for each path.
E. GitHub research register and licensing review.
F. Versioned requirements and architecture decision records.
G. Typed adapter interface and normalized event schema.
H. Failover state machine, retry/circuit-breaker policy, failback policy.
I. Tests: mocked contract tests, recorded fixtures, property tests, chaos/fault-injection tests, integration tests, and permitted live read-only smoke tests.
J. Observability dashboard and runbooks.
K. Release report with measured P1 ratios, fallback frequency, data freshness, gaps, latency percentiles, and known limitations.

## Acceptance gates
- Every claimed endpoint has official documentation or reproducible authorized evidence.
- No path is labelled independent without a documented failure-domain analysis.
- P1/P2/P3 switching is deterministic, bounded, observable, and tested.
- No stale, malformed, incomplete, or sequence-invalid data is published as healthy.
- No secrets appear in code, logs, test fixtures, or commits.
- Offline tests pass; live tests are read-only, rate-limited, and explicitly enabled.
- Clean installation and CI pass.
- Each exchange can fail independently without taking down the others.
- The final status uses only: COMPLETE AND TESTED, IMPLEMENTED BUT NOT VALIDATED, or NOT IMPLEMENTED.

## Working rules
First inspect the existing LUNA repository and preserve its current architecture and safety boundaries. Do not overwrite or refactor unrelated modules. Work on a feature branch, make small reviewable commits, add tests with each change, and open a pull request rather than merging without review. Never mark a stage complete without evidence. If official sources do not provide three legitimate paths, report the gap honestly and design only the strongest compliant fallback available.
