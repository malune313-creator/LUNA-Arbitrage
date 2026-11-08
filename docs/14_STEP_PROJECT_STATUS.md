# LUNA — 14-Step Project Status

Review date: 2026-11-08

## Product boundary

LUNA's original arbitrage engine remains a deterministic, event-driven, single-exchange Nobitex Spot triangular/multi-asset research and paper-trading system. The new luna-data-fabric package is a separate read-only data-ingestion foundation for five Iranian venues; it does not itself enable cross-exchange arbitrage. No live order placement, cancellation, withdrawals, private-account trading, or cross-exchange execution is included. Financial calculations use Decimal; unknown fees, precision, minimums, liquidity, or account configuration block readiness. No generative AI/LLM participates in trade decisions.

## GitHub-verified implementation in this branch

- New standalone Python package luna-data-fabric with Python 3.12+ packaging.
- Decimal-safe financial value parser and immutable order-book/health models.
- Order-book validation for identity, freshness, positive levels, side ordering, and crossed books.
- HTTPS GET-only endpoint policy with exact host/path allowlists.
- Deterministic failover route selector isolated by venue.
- Conservative five-venue route registry; unverified stream contracts remain disabled.
- Initial offline tests covering Decimal safety, book validation, endpoint policy, and venue-isolated failover.
- This is a foundation/scaffold, not five completed exchange adapters. Concrete HTTP/WS clients, payload parsers, sequence-aware books, rate-limit enforcement, persistence, and live tests remain outstanding.

## Original LUNA source synchronization

The GitHub repository still does not contain the original reviewed src/luna engine, its original tests, or its original project metadata. The separate src/luna_data_fabric package added in this branch does not replace that source. The previously reported local Increment 1.7 baseline of 155 offline tests is not reproducible from this GitHub checkout until the exact original package is synchronized.

## Mandatory 14-stage lifecycle

| # | Stage | Status | Remaining exit evidence |
|---:|---|---|---|
| 1 | System Mapping | Implemented, not validated | Consolidated operational map and failure-path validation |
| 2 | Research | Implemented, not validated | Live compatibility review and fee-source refresh |
| 3 | Exploration | Implemented, not validated | Complete alternatives/trade-off record |
| 4 | Evaluation | Implemented, not validated | Whole-system feasibility and acceptance evaluation |
| 5 | Requirements & Specification | Implemented, not validated | End-to-end release requirements |
| 6 | Modeling | Partially implemented | Calibration against real public market data |
| 7 | Architecture Design | Implemented, not validated | Deployment and fault-isolation validation |
| 8 | Engineering | Data-fabric foundation committed | Original LUNA source sync; concrete adapters and runtime |
| 9 | Validation | Initial tests authored; not executed in CI | Green GitHub CI, contract tests, live read-only smoke and soak tests |
| 10 | Problem Diagnosis & Resolution | In progress | Consolidated defect register and regression evidence |
| 11 | Integration & System Testing | Not implemented | End-to-end feed → scan → profitability → risk → paper → archive/replay |
| 12 | Optimization | Not validated | Representative workload profiling and reproducible benchmarks |
| 13 | Completion & Release | Not implemented | Clean install, green CI, release notes, tagged paper-only release |
| 14 | Monitoring & Maintenance | Basic design only | Metrics, alerts, retention, recovery and update policy |

## Original LUNA increments (locally reported, not synchronized here)

- 0.1–0.4: REST ingestion, Decimal snapshots, freshness, WebSocket lifecycle/reconnect, market registry/feed hub.
- 0.5–0.8: asset graph, cycle finder, metadata, symbol mapping, precision/minimum constraints.
- 0.9: versioned public fee schedule and received-asset fee calculation.
- 1.0: depth-aware executable conversion.
- 1.1: three-leg paper-cycle orchestration and residual inventory.
- 1.2–1.3: profitability validation, candidate ranking/allocation, opportunity scanner.
- 1.4: per-asset portfolio risk admission.
- 1.5: historical replay.
- 1.6: read-only market-data collector and JSONL archive.
- 1.7: runtime configuration, catalogue validation, collector supervision, health and graceful shutdown.

These increments are described in project records but their original source package has not yet been verified in this repository.

## Next implementation sequence

1. Synchronize the exact reviewed original LUNA source and tests.
2. Execute CI and resolve packaging/test failures.
3. Complete read-only adapters in this order: Nobitex, Bitpin, Ramzinex, Wallex, Tabdeal (after exact contract verification).
4. Add rate limiting, sequence-aware book state, persistent archive and health metrics.
5. Wire the data fabric to the single-venue paper pipeline only after contracts stabilize.
6. Run public read-only smoke/soak tests and gather historical evidence.
7. Release only a tested paper-only build.

## Release gates

- Exact reviewed source and tests are synchronized.
- Clean install and green CI.
- Tests cover stale/skewed data, sequence gaps, partial/rejected legs, insufficient depth, min-size failure, disconnect/restart.
- No exchange write/private-account capability.
- No secrets in source, logs, fixtures, or archives.
- Real archive coverage and backtest limitations disclosed.
- Health reporting, graceful shutdown, retention and recovery instructions exist.
