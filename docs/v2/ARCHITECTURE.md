# LUNA V2 — Software Architecture
**Document ID:** LUNA-ARCH-001  
**Version:** 0.1.0  
**Status:** PROPOSED ARCHITECTURE  
**Date:** 2026-11-08  
**Branch:** rebuild-v2

## 1. Architecture goals
- Deterministic and explainable financial calculations.
- Resilient public market-data ingestion and synchronization.
- Strict separation between exchange I/O, market state, strategy, risk, paper execution and persistence.
- Fail-closed behavior when data or configuration is uncertain.
- Simple deployment and reproducible testing.
- No live exchange write capability in the initial product.

## 2. Selected baseline
- Language: Python 3.12 or newer, pinned and tested in CI.
- Runtime style: modular monolith with asyncio-based network I/O.
- Financial arithmetic: Decimal only.
- HTTP: HTTPX or equivalent maintained async HTTP client.
- WebSocket: maintained compatible client behind a Nobitex protocol adapter.
- Configuration: typed settings with explicit validation and no guessed financial defaults.
- Persistence: versioned JSONL event archive; SQLite for transactional run/portfolio/decision state when needed.
- Tests: pytest, async test support, deterministic fixtures, mocked HTTP/WebSocket transports.
- API/UI: deferred until event and runtime contracts stabilize; read-only only.

Dependencies must be pinned within reviewed version ranges. Any dependency choice must pass security, licensing, maintenance and Python compatibility review.

## 3. Layered architecture

~~~text
Presentation / Operator CLI (read-only controls)
                 |
Application Runtime / Lifecycle Supervisor
                 |
Event Contracts / Run Context / Configuration
                 |
+----------------+----------------+----------------+
| Market Data    | Market Model   | Strategy       |
| REST / WS      | Books / Assets | Graph / Cycles |
| Nobitex Adapter| Registry       | Scanner        |
+----------------+----------------+----------------+
                 |
       Calculation & Validation
 Fees / Depth / Precision / Slippage / Risk
                 |
          Paper Execution
     Cycle State / Portfolio / Fills
                 |
       Persistence & Replay
  JSONL Archive / SQLite / Audit Records
                 |
        Observability / Health
~~~ 

## 4. Proposed source tree

~~~text
LUNA/
  pyproject.toml
  README.md
  .gitignore
  .env.example
  config/
    settings.example.yaml
    markets.example.yaml
    fees.example.yaml
    risk.example.yaml
  docs/
    v2/
  src/
    luna/
      __init__.py
      app/
        runtime.py
        lifecycle.py
        health.py
      config/
        models.py
        loader.py
        validation.py
      domain/
        assets.py
        markets.py
        orderbook.py
        events.py
        decisions.py
        cycles.py
      adapters/
        base.py
        nobitex/
          rest.py
          websocket.py
          protocol.py
          parser.py
          mapper.py
      market_data/
        collector.py
        synchronizer.py
        freshness.py
        registry.py
        book_store.py
      arbitrage/
        graph.py
        cycle_finder.py
        scanner.py
      engines/
        conversion.py
        fees.py
        precision.py
        liquidity.py
        slippage.py
        profitability.py
        risk.py
        decision.py
      execution/
        paper_executor.py
        cycle_state.py
        portfolio.py
        fills.py
      storage/
        archive.py
        sqlite.py
        repositories.py
        schemas.py
      replay/
        reader.py
        engine.py
        reports.py
      observability/
        logging.py
        metrics.py
        diagnostics.py
      interfaces/
        cli.py
  tests/
    unit/
    contract/
    integration/
    replay/
    fixtures/
  .github/
    workflows/
      tests.yml
~~~

This is a target structure. Directories and modules must be added incrementally when requirements and tests justify them; empty scaffolding is not considered implementation.

## 5. Dependency direction
- Domain modules must not import HTTP clients, database drivers, or dashboard frameworks.
- Exchange adapters may depend on domain contracts but not on strategy or paper execution.
- Market-data services normalize external payloads into domain objects.
- Strategy and engines consume immutable validated snapshots and explicit configuration.
- Paper execution consumes accepted decisions and cannot call exchange adapters.
- Storage persists domain events and records but must not alter financial calculations.
- Presentation reads application queries and health state; it cannot access exchange write operations.
- Runtime composition is the only layer that wires concrete adapters and services.

## 6. Event and state boundaries
Initial event types:
- MarketSnapshotReceived
- MarketUpdateReceived
- MarketBookValidated
- MarketBookInvalidated
- MarketMetadataUpdated
- CandidateDiscovered
- CandidateEvaluated
- DecisionAccepted / DecisionRejected / DecisionHeld
- CapitalReserved / CapitalReleased
- PaperLegStarted / PaperFillRecorded / PaperLegRejected
- CycleCompleted / CycleIncomplete
- ArchiveWriteFailed
- RuntimeHealthChanged

Events must have schema version, event ID, run ID, source time where applicable, receive time, and correlation ID. Events that affect decisions must be persisted or reproducible from persisted inputs.

## 7. Concurrency and synchronization
- Async tasks handle REST, WebSocket, timers, and lifecycle supervision.
- Financial calculations are pure functions over immutable snapshots and explicit config.
- Shared order-book state is updated atomically per market/version.
- Candidate evaluation captures a consistent snapshot set; it must not read a mixture of changing mutable books.
- Queues are bounded; overload results in explicit degradation and health reporting, not unbounded memory growth.
- Reconnect invalidates affected market state until REST snapshot and subscription recovery succeed.

## 8. Security and safety architecture
- Initial runtime contains only public REST and public WebSocket adapter capabilities.
- Do not implement authenticated private endpoints or exchange write methods in the initial source tree.
- No API key is needed; configuration examples must not include secrets.
- Paper executor has no dependency on the exchange adapter.
- Dashboard/API is read-only.
- Shutdown stops candidate admission and persists state; it never sends exchange-side cancellation or order requests.

## 9. Observability
Every run records:
- run ID, software version, config hash and start/end times;
- connection and subscription state;
- per-market freshness and validation state;
- number of books, updates, candidates, accepted/rejected/held decisions;
- reason-code counts, scan duration, archive errors and paper-cycle outcomes;
- incomplete cycles and residual inventory.

Structured logs must be bounded, redact secrets and correlate events by run/cycle IDs.

## 10. Architecture decision gates
Before implementation:
- Confirm all interfaces against the requirements baseline.
- Verify Nobitex REST and WebSocket contracts using captured/sanitized fixtures.
- Define event schema and state ownership.
- Define error taxonomy and retry policy.
- Define startup/shutdown and recovery semantics.
- Define exact module-level test responsibilities.

## 11. Stage 7 status
**IMPLEMENTED BUT NOT VALIDATED.** The proposed architecture and dependency boundaries are documented. Architecture validation requires interface review, failure-injection tests and a working runtime prototype.


## 12. Repeated route execution and cycle bound
The strategy layer must support closed cycles of 3, 4 or 5 conversion legs. Five legs is the absolute maximum. A route that completed successfully is not permanently disabled: if the route's characteristics recur, the scanner may emit a new opportunity instance. Admission must always use fresh book versions and rerun the full calculation and risk checks. The opportunity/execution instance IDs must be new. Deduplication is scoped to the same instance, not to the route forever. Active duplicates are blocked, and incomplete-cycle residual exposure must be reconciled before a new entry is considered.
