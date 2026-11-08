# LUNA — Master Delivery Plan and 14-Stage Governance

## Product boundary

The original LUNA arbitrage engine is a deterministic, single-exchange Nobitex Spot research and paper-trading system. The new luna-data-fabric package is a separate public read-only data-ingestion foundation for Nobitex, Wallex, Bitpin, Tabdeal and Ramzinex. It does not automatically authorize cross-exchange arbitrage or execution. Live order placement, cancellation, amendment, withdrawal and private-account trading remain out of scope.

All financial values use Decimal. Unknown fees, market identity, precision, minimums, liquidity or account configuration block readiness. No generative AI or LLM participates in trading decisions.

## Mandatory 14-stage lifecycle

| # | Stage | Required evidence / exit gate | Current assessment |
|---:|---|---|---|
| 1 | System Mapping | Scope, actors, boundaries, data flows, failure paths | IMPLEMENTED BUT NOT VALIDATED — operational map exists; fault-path tests remain |
| 2 | Research | Official endpoints, fee sources, limits, protocol evidence | IMPLEMENTED BUT NOT VALIDATED — candidate route research captured; live compatibility pending |
| 3 | Exploration | Alternatives and trade-offs | IMPLEMENTED BUT NOT VALIDATED — initial choices recorded; alternatives log incomplete |
| 4 | Evaluation | Risk/feasibility and acceptance criteria | IMPLEMENTED BUT NOT VALIDATED — whole-system evaluation pending |
| 5 | Requirements & Specification | Versioned functional/non-functional requirements | IMPLEMENTED BUT NOT VALIDATED — fabric and original engine requirements exist; release spec pending |
| 6 | Modeling | Market identity, order book, asset graph, conversion and risk models | PARTIALLY IMPLEMENTED — Decimal book model exists; real-data calibration pending |
| 7 | Architecture Design | Module boundaries, lifecycle, fault isolation, security | IMPLEMENTED BUT NOT VALIDATED — data-fabric boundaries and GET-only policy scaffold exist |
| 8 | Engineering | Implemented code, config, docs, reproducible build | PARTIALLY IMPLEMENTED — standalone data-fabric foundation committed; original LUNA source and concrete venue adapters absent from GitHub |
| 9 | Validation | Unit, integration, packaging, static and live-contract tests | NOT VALIDATED — initial tests authored; CI execution and live contract/soak evidence pending |
| 10 | Problem Diagnosis & Resolution | Defect log, root cause, regression test | IN PROGRESS — GitHub blockers/issues created; defect register and regression work pending |
| 11 | Integration & System Testing | End-to-end feed → scan → risk → paper → archive/replay | NOT IMPLEMENTED |
| 12 | Optimization | Measured bottlenecks, reproducible benchmarks | NOT VALIDATED — representative workload and soak benchmarks pending |
| 13 | Completion & Release | Versioned release, clean install, release notes, rollback | NOT IMPLEMENTED |
| 14 | Monitoring & Maintenance | Health, metrics, logs, alerts, retention, update process | NOT IMPLEMENTED — health model scaffold only |

A completed increment does not make the whole product production-ready. Promote status only with listed evidence.

## Current data-fabric foundation

- Python 3.12+ standalone package and packaging metadata.
- Decimal-safe parser and immutable order-book/health models.
- Order-book identity, freshness, positivity, sorting and crossed-book validation.
- HTTPS GET-only endpoint policy with exact host/path allowlists.
- Deterministic failover selection constrained to one venue.
- Initial five-venue route registry; unverified WebSocket contracts disabled.
- Initial offline tests authored but not yet executed by GitHub Actions.
- No concrete HTTP/WebSocket clients, venue payload parsers, sequence-aware local book builder, rate limiter, archive, dashboard or live tests yet.

## Original LUNA source package status

The original reviewed src/luna, original test suite and original project metadata are not present in this GitHub repository. The locally reported Increment 1.7 result (155 offline tests) is not a GitHub-verified result. Synchronize the exact reviewed package before claiming reproducibility or integrating the new fabric with its internal models.

## Next increments — ordered

1. **1.8 — Source synchronization and CI baseline:** exact original source, tests and metadata; clean install; green Python CI.
2. **1.9 — Venue adapter contracts:** implement public read-only adapters in order Nobitex, Bitpin, Ramzinex, Wallex, Tabdeal; keep unverified channels disabled.
3. **1.10 — Resilient collection:** rate limits, circuit breakers, snapshot/delta reconciliation, freshness/sequence gates and archive.
4. **1.11 — Paper pipeline integration:** synchronized snapshots → scan → profitability → portfolio risk → paper execution → durable events.
5. **1.12 — Observability:** structured logs, metrics, feed health, latency, stale rate, reconnect count, archive health and alerts.
6. **2.0 — Read-only dashboard/API:** only after runtime contracts stabilize; no order-triggering endpoints.
7. **2.1 — Historical evidence:** real public order-book archive, coverage/skew analysis and conservative fee/depth/slippage replay.
8. **2.2 — Release hardening:** security review, clean install, CI, backups, retention, runbooks, recovery drills and tagged paper-only release.

## Release gates

- Exact reviewed original source and new data-fabric source synchronized.
- Clean install and green CI on supported Python versions.
- Tests cover stale/skewed data, sequence gaps, partial/rejected legs, insufficient depth, minimum-size failures, disconnect and restart.
- No exchange write/private-account capability.
- No secrets in source, logs, fixtures or archives.
- Explicit fee tier and source review date.
- Real archive coverage and backtest limitations disclosed.
- Health reporting, graceful shutdown, retention and recovery instructions exist.
