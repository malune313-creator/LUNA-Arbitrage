# LUNA V2 — External GitHub Engineering Research
**Document ID:** LUNA-EXT-RESEARCH-001  
**Version:** 1.0.0  
**Research date:** 2026-11-08  
**Branch:** rebuild-v2  
**Status:** REPOSITORY / SOURCE REVIEW COMPLETED — NO THIRD-PARTY CODE IMPORTED

## 1. Objective and scope

Review mature or directly relevant open-source repositories before extending LUNA. The goal is to reuse proven engineering ideas and avoid rebuilding standard components from scratch.

LUNA scope remains: Nobitex Spot, single-exchange triangular and configurable multi-asset cycles, deterministic calculations, Decimal financial arithmetic, and paper trading only. No cross-exchange strategy and no live order placement in this release.

This review inspected repository metadata, recursive source trees, README/methodology/security documentation, and selected implementation files. It did not clone or execute the third-party projects, run their test suites, independently reproduce their published results, or verify compatibility with Nobitex. Findings are source-review observations, not certification.

## 2. Repositories reviewed

### 2.1 Hrachia-B/triangular-arbitrage-research-system
URL: https://github.com/Hrachia-B/triangular-arbitrage-research-system  
License shown by GitHub metadata: MIT  
Primary fit: HIGH — closest match to LUNA's first paper-trading release.

Reviewed:
- README and docs/methodology.md
- docs/security.md
- tri_arb/models.py
- tri_arb/orderbook.py
- tri_arb/book_manager.py
- tri_arb/simulator.py
- tri_arb/scanner.py
- tests/test_depth_simulation.py
- tests/test_safety.py

Useful engineering patterns:
- Decimal-based market models and conversion simulator.
- Explicit SELL_BASE / BUY_BASE semantics: sells consume bids; buys consume asks.
- Multi-level order-book walking rather than best-price-only arithmetic.
- Explicit symbol filters: tick size, lot size, min/max quantity and notional.
- Per-leg fee deduction and residual/unspent input accounting.
- REST snapshot + buffered WebSocket updates, sequence bridging, stale-event rejection, gap detection and resynchronization.
- Separate raw signal, fee-adjusted, depth-tested, pessimistic and latency-rechecked stages.
- Research recorder and reproducible Markdown/CSV outputs.
- Safety tests that assert public clients reject non-allow-listed order endpoints and that no order API is present.
- A useful distinction between observer latency and actual matching-engine/order round-trip latency.

Research conclusions:
- Adopt the staged evidence pipeline and Decimal depth simulation as the principal design reference.
- Adapt its order-book synchronization state machine to Nobitex only after mapping Nobitex's actual stream semantics. Do not transplant Binance update-ID assumptions.
- Keep conservative quantity haircut and adverse-price stress as configurable scenario tests, not as claimed real fill probabilities.
- Its own published research reports that broad tested triangle configurations did not establish deployable profitability. This supports a strict STOP/NO-GO outcome when evidence is negative.

Limitations:
- It targets Binance and MEXC, not Nobitex.
- It is research/paper execution only and does not provide account inventory or live order execution.
- The repository's reported experiments cannot be independently reproduced from raw event streams because those raw streams are not published.
- Displayed depth and paper fills still do not prove queue position or real fill probability.

### 2.2 Pann13223029/crypto-triangular-arbitrage
URL: https://github.com/Pann13223029/crypto-triangular-arbitrage  
Primary fit: MEDIUM — useful module boundaries and simulation/state ideas.

Reviewed:
- Repository tree and README
- core/calculator.py
- core/scanner.py
- core/triangle.py
- exchange/simulator.py
- execution/risk_manager.py
- funding_arb/state.py

Useful patterns:
- Separation of graph discovery, scanner, calculator, exchange adapter, simulator, risk manager, recorder/replayer, and monitoring.
- Re-evaluate only triangles affected by an updated market symbol.
- Simulated exchange with virtual balances, order history, fee schedule, and injected live/public market data.
- Risk controls such as daily loss, consecutive losses, cooldown, maximum concurrent cycles and kill switch.
- Persisted state and ledger concepts for recovery and audit.

Do not copy blindly:
- Core profit calculation, simulated balances, and risk code use binary float rather than Decimal. This conflicts with LUNA's financial arithmetic requirement.
- The state persistence example uses JSON files and mutates dictionaries; LUNA should use typed records and transactional persistence for cycle state.
- The repository combines several strategies (including cross-exchange and funding arbitrage) that are outside LUNA's scope.
- Risk checks based on theoretical profit alone are insufficient; LUNA must gate on executable depth-adjusted net PnL and data health.

Research conclusion:
- Reuse the modular decomposition and affected-cycle indexing conceptually.
- Reimplement all monetary arithmetic and portfolio accounting with Decimal and explicit invariants.
- Borrow the state/ledger concept, not the exact persistence implementation.

### 2.3 timothim/arbitrage-engine
URL: https://github.com/timothim/arbitrage-engine  
Primary fit: MEDIUM — useful runtime orchestration and dashboard decomposition.

Reviewed:
- Repository tree and README
- src/arbitrage/strategy/calculator.py
- src/arbitrage/core/event_bus.py
- src/arbitrage/core/engine.py
- src/arbitrage/market/orderbook.py
- src/arbitrage/execution/risk.py
- src/arbitrage/execution/recovery.py
- src/arbitrage/simulation/engine.py

Useful patterns:
- Clear package boundaries for core, market, strategy, execution, exchange, simulation, dashboard and telemetry.
- Event bus with publish/subscribe and isolated handlers.
- O(1) symbol-to-BBO cache and callbacks.
- A central orchestrator coordinating startup/shutdown and component lifecycle.
- Separate simulation engine and mock/integration tests.
- Recovery is treated as a distinct concern rather than hidden in the scanner.

Do not copy blindly:
- The inspected calculator, order-book cache, risk state and recovery models use float. They are not suitable as LUNA financial calculation primitives.
- The recovery module includes real liquidation behavior and assumes live exchange execution. LUNA must not import or enable this behavior in its paper-only release.
- BBO-only caches are not enough for LUNA's depth-aware conversion engine.
- A complex event bus is not automatically necessary for the first modular monolith.

Research conclusion:
- Adopt lifecycle separation, telemetry boundaries and testable event-driven orchestration where justified.
- Keep full-depth Decimal books as the source of truth; BBO can be a derived fast-path view only.
- Defer live recovery and exchange order dispatch.

### 2.4 hummingbot/hummingbot
URL: https://github.com/hummingbot/hummingbot  
GitHub metadata: Apache-2.0; large, active open-source trading framework.  
Primary fit: HIGH for connector architecture concepts; LOW as a direct dependency for the initial LUNA build.

Reviewed:
- Repository metadata, README-level project scope and repository presence.
- Full internal implementation was not reviewed in this pass.

Potential research targets for a deeper second pass:
- Connector abstraction and exchange-specific adapters.
- Trading rules / market metadata normalization.
- Order lifecycle and event model.
- Paper trade / strategy test infrastructure.
- Rate limiting, throttling, and operational telemetry.

Decision:
- Use Hummingbot as a reference for connector contracts and exchange lifecycle patterns, not as a wholesale framework dependency. Its breadth and strategy runtime would add unnecessary complexity to the initial single-exchange paper engine.

### 2.5 ccxt/ccxt
URL: https://github.com/ccxt/ccxt  
GitHub metadata: MIT; unified API library for many exchanges.  
Primary fit: CONDITIONAL — useful for exchange coverage discovery, but not yet approved for the Nobitex adapter.

Reviewed:
- Repository metadata and project scope only in this pass.

Decision:
- Do not assume Nobitex is supported or that all required public order-book/WebSocket semantics are exposed correctly.
- Before adopting CCXT, verify the exact Nobitex exchange implementation, supported REST/WS methods, market metadata fields, rate-limit behavior, and precision semantics against official Nobitex documentation and contract tests.
- If any required feature is missing or ambiguous, implement a native Nobitex adapter behind LUNA's own interface.

## 3. Comparative evaluation

| Capability | Hrachia research system | Pann crypto-arbitrage | timothim engine | LUNA decision |
|---|---|---|---|---|
| Decimal monetary arithmetic | Yes in reviewed core | No in reviewed core | No in reviewed core | Mandatory |
| Full depth simulation | Strong | Present, but implementation must be reworked | Not established by reviewed calculator | Adopt Hrachia pattern |
| Snapshot/stream synchronization | Explicit sequence-aware design | Exchange-specific adapters | WebSocket cache; details require further review | Adapt to Nobitex protocol |
| Cycle discovery | Yes | Yes, affected-symbol index | Yes | Use graph + reverse index |
| Paper exchange / balances | Cycle simulator | Virtual exchange | Separate simulation engine | Combine depth simulator + ledger |
| Risk controls | Research gates | Detailed controls | Detailed controls | Rebuild in Decimal, executable-PnL based |
| Event-driven runtime | Async scanner | Async modules | Explicit event bus | Start simple; add event bus when needed |
| Recovery | Paper rejection/partial depth evidence | State persistence concepts | Live recovery module | Paper cycle-state reconciliation only |
| Reporting/telemetry | Research reports and metrics | SQLite/cache/metrics | Dedicated telemetry package | Adopt auditable event log and metrics |
| Direct Nobitex support | No | No | No | Native adapter research required |

## 4. LUNA architecture decisions resulting from research

1. Preserve the existing modular-monolith approach; do not split into microservices.
2. Keep Decimal at all financial boundaries and throughout calculations. Floats may be used only for non-financial telemetry or charts after explicit conversion.
3. Make full-depth order books canonical. A best-bid/ask cache may be derived, never substituted for depth-aware execution estimates.
4. Model each conversion leg with explicit input asset, output asset, market, side, consumed book side, fee asset/rule, rounding rule, and market constraints.
5. Use a staged pipeline: raw screen → data health → fee-adjusted → precision/filters → depth simulation → latency recheck → pessimistic stress → risk admission.
6. Distinguish theoretical edge, displayed-depth executable estimate, pessimistic paper result, and realized paper ledger PnL.
7. For WebSocket data, require a valid REST bootstrap and protocol-specific continuity rules. Any gap, disconnect, stale state, or uncertain synchronization invalidates the affected book until resynchronized.
8. Implement a virtual portfolio and append-only execution ledger. Paper orders must consume book depth and account for fees, partial fills, rejected legs, residual balances and incomplete cycles.
9. Add an affected-cycle index so one market update does not force a full graph scan.
10. Keep order placement, cancellation, balances, transfers and withdrawals absent from the initial adapter. Add tests that enforce this safety boundary.
11. Treat risk gates as fail-closed: unknown fee, unknown precision, stale book, insufficient depth, unsupported market status or unconfigured capital means reject/hold, not optimistic assumptions.
12. Record source provenance and effective timestamps for fee schedules and market constraints.

## 5. Research gaps before implementation

- Verify Nobitex REST and WebSocket contracts with controlled public-data contract tests.
- Establish whether WebSocket updates are full snapshots or deltas and whether sequence/version fields support continuity detection.
- Verify market metadata, precision, minimum quantity/notional, trading status and fee semantics from official sources. Unknown values must remain explicit unknowns.
- Determine whether all-market REST snapshots are complete and practical for startup.
- Measure actual data freshness, reconnect behavior, REST rate-limit handling and message format edge cases.
- Decide whether CCXT provides enough verified Nobitex functionality; do not select it on name recognition alone.
- Run independent synthetic test vectors for all conversion directions, fee assets, rounding, depth exhaustion and three-leg cycle conservation.

## 6. License and reuse policy

This research extracts engineering concepts and records source references. No third-party source code has been copied into LUNA. Before copying or adapting any code, review the exact repository license, file-level notices, dependency licenses, attribution obligations and compatibility with LUNA's distribution model. Repository metadata alone is not a substitute for reviewing the license text.

## 7. Outcome

**Research status: IMPLEMENTED BUT NOT VALIDATED.**

The strongest reference for LUNA's mathematical and paper-execution core is Hrachia-B's research system. Pann's repository contributes modular decomposition, virtual exchange and state/ledger ideas. timothim's repository contributes event-driven orchestration and telemetry boundaries. Hummingbot and CCXT remain reference sources for connector design, not dependencies selected for the current build.

No third-party project proves that Nobitex triangular arbitrage is profitable. LUNA must establish that independently with Nobitex data and conservative paper-execution evidence.

## 8. Next actions

1. Commit this research record to the LUNA V2 branch.
2. Convert the accepted patterns into explicit architecture and module contracts.
3. Complete Nobitex adapter protocol research and tests.
4. Implement market metadata, fee/precision constraints, graph discovery and depth-aware cycle simulation.
5. Build the paper portfolio, state machine, recorder/replay and risk admission.
6. Validate end-to-end before optimizing or discussing live execution.
