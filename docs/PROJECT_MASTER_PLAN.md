# LUNA — Master Delivery Plan and 14-Stage Governance

> Plan and governance rules. Test counts and stage states in this file are historical; the current status is `docs/nexus/STATUS.md`.

## Product boundary

LUNA is a deterministic, event-driven, single-exchange spot-arbitrage research and paper-trading system for Nobitex. The current release scope is read-only with respect to the exchange: it consumes public market data and simulates orders locally, but must not place, amend, cancel, or withdraw real funds. Cross-exchange arbitrage and live execution are out of scope until separately specified and approved.

All financial calculations use Decimal. Unknown fees, market identity, precision, minimums, liquidity, or account configuration must remain unknown and block execution readiness; the system must never silently guess them. No generative AI or LLM may participate in trade decisions.

## Mandatory 14-stage lifecycle

| # | Stage | Required evidence / exit gate | Current assessment |
|---:|---|---|---|
| 1 | System Mapping | Scope, actors, boundaries, data flows, failure paths | IMPLEMENTED BUT NOT VALIDATED — core scope documented; consolidated operational map remains |
| 2 | Research | Official exchange endpoints, fee sources, limits, protocol evidence | IMPLEMENTED BUT NOT VALIDATED — research captured; live compatibility and periodic fee refresh remain |
| 3 | Exploration | Alternatives and trade-offs for feeds, graph, execution, storage | IMPLEMENTED BUT NOT VALIDATED — core design selected; alternatives log incomplete |
| 4 | Evaluation | Risk/feasibility and acceptance criteria | IMPLEMENTED BUT NOT VALIDATED — increment gates exist; whole-system evaluation pending |
| 5 | Requirements & Specification | Versioned functional/non-functional requirements | IMPLEMENTED BUT NOT VALIDATED — increments 1.0–1.7 specified; end-to-end release spec pending |
| 6 | Modeling | Asset graph, conversion math, portfolio and replay models | IMPLEMENTED BUT NOT VALIDATED — core models implemented; production data calibration pending |
| 7 | Architecture Design | Module boundaries, lifecycle, fault isolation, security | IMPLEMENTED BUT NOT VALIDATED — modular runtime present; fault-isolation validation pending |
| 8 | Engineering | Implemented code, config, docs, reproducible build | IMPLEMENTED BUT NOT VALIDATED — paper pipeline source in GitHub; integration checks pending |
| 9 | Validation | Unit, integration, packaging, static and live-contract tests | IMPLEMENTED BUT NOT VALIDATED — see NEXUS review; live exchange and soak tests outstanding |
| 10 | Problem Diagnosis & Resolution | Defect log, root cause, regression test | IMPLEMENTED BUT NOT VALIDATED — known defects fixed; consolidated issue register pending |
| 11 | Integration & System Testing | End-to-end feed → scan → risk → paper → archive/replay | NOT IMPLEMENTED — no complete runtime integration acceptance test |
| 12 | Optimization | Measured bottlenecks, reproducible benchmarks | IMPLEMENTED BUT NOT VALIDATED — microbenchmarks exist; realistic load/soak baseline pending |
| 13 | Completion & Release | Versioned release, clean install, release notes, rollback | NOT IMPLEMENTED — no release candidate or tagged release |
| 14 | Monitoring & Maintenance | Health, metrics, logs, alerts, retention, update process | NOT IMPLEMENTED — basic runtime health snapshot exists; operational metrics, alerts, retention and maintenance policy pending |

Statuses are deliberately conservative. Completion of an individual increment does not make the whole product production-ready.

## Implemented increments

- 0.1–0.4: REST order-book ingestion, Decimal snapshots, freshness validation, WebSocket protocol/lifecycle, reconnect/resynchronization, market registry and feed hub.
- 0.5–0.8: directed asset graph, deterministic cycle finder, public market metadata, explicit symbol mapping, precision/minimum constraints, catalog and benchmark utilities.
- 0.9: versioned public fee schedule and received-asset fee calculation; account tier must be explicit.
- 1.0: depth-aware executable conversion with fees and market constraints.
- 1.1: three-leg paper-cycle orchestration and residual inventory tracking.
- 1.2–1.3: profitability validation, candidate ranking/allocation and opportunity scanner.
- 1.4: per-asset portfolio risk admission and conflict prevention.
- 1.5: deterministic historical replay framework using archived order-book snapshots.
- 1.6: read-only historical market-data collector and schema-versioned JSONL archive.
- 1.7: explicit runtime configuration, public catalogue refresh, configured-market fail-closed validation, collector lifecycle supervision, health snapshot, and graceful shutdown.

## Next increments and acceptance work

The [NEXUS engine migration](v2/ARCHITECTURE.md#13-nexus-design-and-migration-on-the-current-luna-pipeline) maps these increments to existing LUNA modules and defines the staged order and acceptance evidence. The list below identifies capability goals and release work.

1. **1.8 End-to-end paper pipeline:** synchronized snapshot set → graph/cycle scan → profitability → portfolio risk → paper execution → durable decision/event record. Fail closed on stale, skewed, incomplete or conflicting data.
2. **1.9 Observability:** structured logs, counters, feed health, scan latency, decision reasons, archive health, graceful degradation and bounded resource use.
3. **2.0 Dashboard/API:** read-only FastAPI endpoints and dashboard only after runtime/event contracts stabilize. No endpoint may trigger real exchange orders.
4. **2.1 Historical evidence:** collect a sufficiently long real public order-book archive, quantify coverage/data gaps/skew, replay with conservative taker assumptions, and report net results including fees, depth, slippage and residual inventory.
5. **2.2 Release hardening:** verify the integrated source, clean-install packaging, CI, dependency/security review, configuration validation, backup/retention, runbooks, recovery drills and tagged paper-only release.

## Release gates

- Exact reviewed source and tests are synchronized to GitHub.
- Clean install on supported Python versions and green CI.
- Reproducible end-to-end tests for success, stale data, skew, partial fills, rejected legs, insufficient depth, minimum-size failure, feed disconnect and restart.
- No exchange write/private-account capability in the release path.
- No secrets in source, logs, fixtures or archives.
- Explicit fee tier/configuration and current fee-source review date.
- Real archive coverage and backtest limitations disclosed; no profitability claim based only on synthetic data.
- Operational health reporting, graceful shutdown, retention and recovery instructions.
- Every module status classified only as COMPLETE AND TESTED, IMPLEMENTED BUT NOT VALIDATED, or NOT IMPLEMENTED.

## Current validation baseline
- Historical local Increment 1.7 package: 155 offline tests passed. See the [NEXUS review](nexus/NEXUS_REVIEW_2026-11-29.md) for paper pipeline evidence.
- Tests use fixtures, mocked HTTP/WebSocket transports and fake streams. Live endpoint compatibility, long-duration feed stability and empirical strategy profitability are not established.


