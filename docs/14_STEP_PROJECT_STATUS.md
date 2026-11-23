# LUNA — 14-Step Project Status

> SUPERSEDED. Dated record from 2026-11-08. Current status: `docs/nexus/STATUS.md`.

Review date: 2026-11-08

## Product boundary

LUNA is a deterministic, event-driven, single-exchange Nobitex Spot triangular and multi-asset arbitrage research and paper-trading system. Current scope is public market data, historical replay, and local paper simulation only. Live order placement, cancellation, withdrawals, private-account trading, and cross-exchange arbitrage are out of scope. All monetary calculations use Decimal; unknown fees, precision, minimums, liquidity, or account configuration must block readiness rather than be guessed. No generative AI or LLM participates in trading decisions.

## Current verified baseline

- Local reviewed package: `LUNA_engineering_increment_1_6_reviewed.zip` (66 cleaned files).
- Offline test suite on `mvp/paper-pipeline` (verified 2026-11-21): **275 passed, 1 strict xfail** (D5, pending design approval). The earlier 152-test result belongs to increment 1.6 and is kept as history only.
- Compile check: `PYTHONPATH=src python -m compileall -q src tests` passed.
- Tests use deterministic fixtures/mocked HTTP, WebSocket, and stream transports.
- Live Nobitex endpoint compatibility, long-duration feed stability, real archive coverage, and empirical strategy profitability are not established.

## Repository synchronization finding

The GitHub repository `malune313-creator/LUNA-Arbitrage` currently contains project documentation and metadata, but the reviewed ZIP's `src/luna`, `tests`, and `pyproject.toml` source package have not yet been synchronized to the repository. Therefore the local test results are not GitHub CI results. `main` still lacks the source package (issue I4).

## Mandatory 14-stage lifecycle

| # | Stage | Status | Remaining exit evidence |
|---:|---|---|---|
| 1 | System Mapping | Implemented, not validated | Consolidated operational map of runtime actors, data flow, and failure paths |
| 2 | Research | Implemented, not validated | Live compatibility review and periodic fee-source refresh |
| 3 | Exploration | Implemented, not validated | Complete alternatives/trade-off record |
| 4 | Evaluation | Implemented, not validated | Whole-system feasibility and acceptance evaluation |
| 5 | Requirements & Specification | Implemented, not validated | End-to-end release requirements and non-functional acceptance criteria |
| 6 | Modeling | Implemented, not validated | Calibration against production-quality public market data |
| 7 | Architecture Design | Implemented, not validated | Runtime/deployment design and fault-isolation validation |
| 8 | Engineering | Implemented locally through 1.6 | Synchronize exact reviewed source, tests, and packaging metadata to GitHub |
| 9 | Validation | Implemented, not validated | Live read-only contract tests, soak tests, clean GitHub CI |
| 10 | Problem Diagnosis & Resolution | Implemented, not validated | Consolidated issue register and regression evidence |
| 11 | Integration & System Testing | Not implemented | End-to-end feed → scan → profitability → risk → paper execution → archive/replay acceptance test |
| 12 | Optimization | Implemented, not validated | Representative workload profiling and reproducible load/soak baseline |
| 13 | Completion & Release | Not implemented | Clean install, CI, release notes, tagged paper-only release, rollback instructions |
| 14 | Monitoring & Maintenance | Not implemented | Feed health, metrics, alerts, retention, graceful degradation, recovery and update policy |

A completed increment does not mean the whole product is production-ready. Stage status must not be promoted without the listed evidence.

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

## Next implementation sequence

1. **Increment 1.7 — Runtime orchestration:** explicit configuration, safe startup/shutdown, public metadata/catalog refresh, feed supervision, collector lifecycle, and health reporting. Default mode remains read-only/paper-only.
2. **Increment 1.8 — End-to-end paper pipeline:** synchronized snapshot set → graph/cycle scan → profitability → portfolio risk → paper execution → durable decision/event record. Fail closed on stale, skewed, incomplete, or conflicting data.
3. **Increment 1.9 — Observability:** structured logs, counters, feed health, scan latency, decision reasons, archive health, graceful degradation, and bounded resource use.
4. **Increment 2.0 — Dashboard/API:** read-only FastAPI endpoints and dashboard after runtime/event contracts stabilize. No endpoint may trigger real orders.
5. **Increment 2.1 — Historical evidence:** collect a sufficiently long real public order-book archive, quantify coverage/data gaps/skew, replay with conservative taker assumptions, and report net results including fees, depth, slippage, and residual inventory.
6. **Increment 2.2 — Release hardening:** packaging, CI, dependency/security review, configuration validation, backup/retention, runbooks, recovery drills, and tagged paper-only release.

## Release gates

- Exact reviewed source and tests are synchronized to GitHub.
- Clean install on supported Python versions and green CI.
- Reproducible end-to-end tests cover success, stale data, timestamp skew, partial fills, rejected legs, insufficient depth, minimum-size failure, feed disconnect, and restart.
- No exchange write/private-account capability in the release path.
- No secrets in source, logs, fixtures, or archives.
- Explicit fee tier/configuration and current fee-source review date.
- Real archive coverage and backtest limitations are disclosed; no profitability claim is based only on synthetic data.
- Operational health reporting, graceful shutdown, retention, and recovery instructions exist.
