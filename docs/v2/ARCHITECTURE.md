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

## 13. NEXUS design and migration on the current LUNA pipeline

**Status:** proposed incremental migration. **Baseline:** main at `35762918`, reviewed in [PR #9](https://github.com/malune313-creator/LUNA-Arbitrage/pull/9). [CI](https://github.com/malune313-creator/LUNA-Arbitrage/actions/runs/46537197035) passed 656 tests on Python 3.12 and 3.13 against the same contents. See the [NEXUS review](../nexus/NEXUS_REVIEW_2026-11-29.md) for known gaps. The design extends the running paper pipeline in `src/luna`. Proposed paths in §4 remain architectural guidance.

**Decision:** use the existing Python/Decimal engines and a shared decision pipeline for live public-data paper mode and replay. Feed source and clock are explicit inputs. Start acceptance with one validated cycle anchored in IRT or USDT. Discover eligible cycles with three, four or five legs from the listed spot market graph. Capture can cover the entire public spot inventory. The broader route bounds in §12 remain design limits.

The paper hunter and paper session search three to five legs by default. Routes can include listed cross pairs between intermediate assets when the caller supplies them. Each cycle starts and closes in the same configured accounting asset (IRT or USDT). For example, IRT → BTC → ETH → USDT → DOGE → IRT requires a listed BTC/ETH or ETH/BTC market and the other four spot pairs. Illustrative routes include USDT → SOL → IRT → USDT and USDT → BTC → IRT → ETH → USDT. The scanner can consider any closed route of three to five legs through listed spot pairs, with IRT or USDT as its start and end. The engine requires supplied market metadata, fees, rules and books. Existing pricing and data gates still apply. The MVP feed currently supplies verified IRT- and USDT-quoted markets only. Direct discovery callers can enable cross pairs with `DiscoveryConfig(allow_cross_pairs=True, max_legs=5)`.

The MVP WebSocket feed tracks connection sessions by slot. `/status` reports active session IDs, requested subscription counts, and ended sessions under `feed.ws_sessions`. Books from an ended session are retired immediately and repopulated by fresh publications. The MVP retains its REST snapshot fallback when WebSocket coverage is insufficient. Offline scripted transport tests cover batched frames and reconnect gaps. A real-feed capture is required to measure live coverage and confirm subscription behavior.

### Concurrent paper allocation by wallet

Use independent IRT and USDT budgets. Among eligible plans, first maximize the number of wallets with one selected cycle, then fill up to one additional slot per wallet if its unallocated balance covers the second cycle. A plan includes at most two cycles per wallet. Size each cycle within its configured per-trade cap and visible depth. The sum of stakes must fit the current balance of that same wallet. All concurrently selected routes must be market-disjoint. If a wallet has no eligible route, it stays idle and the other wallet can still use its own slots. The paper runtime applies accepted plans to its ledger; the slots describe selection within a snapshot.

A settled route may be selected again in a later snapshot when changed, fresh book evidence supports a new opportunity. Recheck all legs using remaining visible depth, current wallet balance, fees, quantity and value limits, profitability and risk controls. The market-disjoint constraint applies to routes selected together. An unchanged opportunity is deduplicated and unresolved exposure must be reconciled before re-entry.

Four focused MVP service checks passed in a direct local run on the wallet code at `bddefce1`: re-entry on changed books with cooldown disabled, rejection of unchanged books, rejection of unchanged books after restart, and removal of recorded consumption when its price level leaves the book. These checks use scripted snapshots and route selections to exercise the service and ledger.

The [five-leg persistence baseline](https://github.com/malune313-creator/LUNA-Arbitrage/actions/runs/46564475444) passed full CI before the wallet change. Direct local checks of the wallet change passed for planner priority and the MVP handoff of wallet balances and per-trade limits. [Full CI for the wallet change](https://github.com/malune313-creator/LUNA-Arbitrage/actions/runs/46564836586) was queued at the documentation update. Real-market acceptance and replay parity are open.

### Engine contracts and migration map

Paths under `src/luna/` are relative unless otherwise noted.

| Engine | Existing implementation | Incremental change and acceptance |
|---|---|---|
| 1. Market intake | `mvp/feed.py`, `mvp/ws_feed.py`, `mvp/wsclient.py` | Record source, session, subscription and receive time. REST supplies inventory and recovery snapshots. Verify reconnect, batched messages and gaps with captured fixtures. |
| 2. Book model and state | `orderbook.py`, `mvp/ws_feed.py` | Use a shared validated book contract with book ID, unit, source and separate exchange/receive times. Preserve a missing exchange time as unknown. Reject invalid or superseded updates and test that they cannot price a route. |
| 3. Market rules and fees | `mvp/rules.py`, `market_constraints.py`, `cycle_pricing.py` | Version symbol, tick, step, minimum quantity/value, fee rate/unit and deduction asset with dated evidence. Require supported, verified metadata on every leg of the paper route. Test one verified cycle and a missing-field rejection. |
| 4. Data quality | `data_quality.py`, `market_data_validation.py`, `mvp/service.py` | Carry quality, skew and reference status into the decision record. Check each leg at discovery and decision time using local receive time. Keep the current 5 s decision limit until replay evidence supports a change. |
| 5. Graph and cycles | `graph_builder.py`, `market_policy.py`, `cycles.py`, `discovery.py` | Use stable IDs scoped to accounting origin. Verify deterministic discovery for three-, four- and five-leg routes with shuffled inputs. |
| 6. Conversion and depth | `conversion.py`, `leg_depth.py`, `liquidity.py` | Retain Decimal, best-first traversal and exact units. Expose consumed levels, executable volume and unfilled quantity. Validate a multi-level fill and an insufficient-depth example. |
| 7. Cycle pricing and size | `stepped_pricing.py`, `cycle_pricing.py`, `route_sizing.py` | Reuse the same pricing logic at each stage. Apply quantity step, minimums and supported fees leg by leg. Report residuals separately and verify that changing capital can change acceptance. |
| 8. Ranking and selection | `selection.py`, `discovery.py` | Compare net amounts within each origin and returns across origins. Test stable ties and rejection of competing routes that would reuse market depth. |
| 9. Replay and latency | `replay.py`, `execution_eval.py`, `journal.py` | Replay against receive-time history with pinned archive and config. Compare 2/3/5/8 s age limits and measured processing delays. Verify that delayed books cannot appear before arrival and distinguish missing data from a measured rejection. |
| 10. Risk and admission | `risk.py`, `risk_controls.py`, `controls.py`, `mvp/service.py` | Record a versioned decision with reason, matching capital unit and checked limits. Test kill switch, shared balance limits and unchanged input parity between adapters. |
| 11. Paper execution and lifecycle | `paper_runner.py`, `mvp/service.py`, `cycle_state.py` | Persist the outcome of each simulated leg, including incomplete conversion and residual assets. Test failure at the second leg and preserve the unresolved exposure. |
| 12. Accounting and settlement | `paper_ledger.py`, `portfolio.py`, `settlement.py`, `accounting.py`, `controls.py` | Identify the active ledger and migrate in an isolated copy. Place balance delta, P&L record and terminal state in one SQLite transaction with a stable settlement ID. Test interruption, retries, concurrent duplicate requests and recovery of legacy incomplete cycles. |
| 13. Archive, diagnostics and dashboard | `recorder.py`, `data_log.py`, `funnel_log.py`, `mvp/web.py`, `tools/nobitex_ws_recorder/recorder.py` | Link run, route and decision IDs to input book IDs, capture hash, software revision and rules version. Trace one read-only dashboard result to the original input and regenerate it. |

### Diagnosing missing cycles

Build candidate routes from the listed spot market metadata supplied to discovery. A pair absent from that catalog cannot form a conversion edge. A listed market can still form a candidate when its order book or constraints are unavailable. Discovery keeps the route ID and names the blocking symbols in `MISSING_ORDERBOOK`, `STALE_ORDERBOOK`, `MARKET_UNTRUSTED` or `MISSING_MARKET_RULES` rejections. These are first-blocking reasons per evaluation. The catalog supplied by the deployed MVP is still limited to markets admitted by its feed and rules layer.

For a listed market with a missing or stale book, use a valid REST recovery snapshot with its own local receive time. Re-evaluate the same route at the five-second freshness limit and record whether it became priceable. Aggregate impacted routes by blocking symbol to prioritize recovery and report unverified rules separately from unprofitable routes.

### Public feed evidence recorded on 2026-12-01

- A [live connectivity check](https://github.com/malune313-creator/LUNA-Arbitrage/actions/runs/46542432650) normalized 478 valid REST books and one WebSocket `BTCUSDT` publication from GitHub Actions.
- A [20.32-second capture](https://github.com/malune313-creator/LUNA-Arbitrage/actions/runs/46542698592/job/142285238606) listed 534 market entries in the raw REST inventory. WebSocket acknowledged all seven requested subscriptions. It normalized 161 book updates across six symbols, with zero reconnects. `USDTIRT` acknowledged the subscription but produced no publication during the capture, so the reference-cycle coverage check failed. The [run artifacts](https://github.com/malune313-creator/LUNA-Arbitrage/actions/runs/46542698592) include the raw inventory, JSONL frames and SHA-256 manifest.
- The [30-minute capture](https://github.com/malune313-creator/LUNA-Arbitrage/actions/runs/46542698592/job/142285238534) targets the same seven symbols. Check actual elapsed time, acknowledged subscriptions, per-symbol valid books and reconnect gaps before using its data for replay.

- The [whole-inventory short capture](https://github.com/malune313-creator/LUNA-Arbitrage/actions/runs/46543261285/job/142287202975) acknowledged 534 subscriptions and recorded 5,595 valid book updates across 440 markets in 30.08 seconds, with zero reconnects.
- The [whole-inventory 30-minute capture](https://github.com/malune313-creator/LUNA-Arbitrage/actions/runs/46545905381/job/142296427820) acknowledged all 534 subscriptions and recorded 316,995 valid book updates across 476 markets in 1,800.41 seconds, with three reconnects. BTCIRT, BTCUSDT and USDTIRT produced 2,990, 3,098 and two updates, respectively. Per-market totals alone cannot establish simultaneous freshness. The [raw archive and manifest](https://github.com/malune313-creator/LUNA-Arbitrage/actions/runs/46545905381/artifacts/15439968691) are retained for seven days.
- A [second reference recovery comparison](https://github.com/malune313-creator/LUNA-Arbitrage/actions/runs/46545905383) found zero complete WebSocket-only samples and 30 of 30 complete samples with bulk REST recovery under the five-second local receive age limit. All eight REST requests returned valid reference books. This short measurement covers book availability. Cycle acceptance still requires verified rules and replay of overlapping freshness.
- In the [reference recovery comparison](https://github.com/malune313-creator/LUNA-Arbitrage/actions/runs/46544924393), 5 of 30 samples had all three books within a five-second local receive age using WebSocket alone. Filling only missing or stale `USDTIRT` from the bulk REST endpoint raised coverage to 29 of 30 samples. All eight bulk requests produced a valid reference book. The [single-symbol REST attempt](https://github.com/malune313-creator/LUNA-Arbitrage/actions/runs/46544766594) returned HTTP 403. These results measure local receive-time coverage in CI. The recovery experiment is separate from the deployed MVP.

The [2026-12-01 public REST probe](https://github.com/malune313-creator/LUNA-Arbitrage/actions/runs/46561921510/job/142351262893) normalized 478 valid books. Every leg of `USDT → SOL → IRT → USDT` and `USDT → BTC → IRT → ETH → USDT` had a valid book in that response. The five-leg example `IRT → BTC → ETH → USDT → DOGE → IRT` lacked both `ETHBTC` and `BTCETH` in the same response. These observations establish availability in one response. Acceptance still requires decision-time freshness, enough depth for the tested amount, and verified market constraints and fees for each leg.

The [2026-12-01 public options probe](https://github.com/malune313-creator/LUNA-Arbitrage/actions/runs/46562079558/job/142351814050) recorded the following raw precision fields at 02:34:31 UTC. Response SHA-256: `c05a622a0ba414289893115ccd9a3479124ee4c598625dc2d9875a702daec112`.

| Market | `pricePrecisions` | `amountPrecisions` |
|---|---:|---:|
| SOLUSDT | 0.001 | 0.0001 |
| SOLIRT | 10 | 0.0001 |
| USDTIRT | 10 | 0.01 |
| BTCUSDT | 0.01 | 0.000001 |
| BTCIRT | 10 | 0.000001 |
| ETHIRT | 10 | 0.00001 |
| ETHUSDT | 0.01 | 0.00001 |

The same response reports minimum order values of 500,000 rial and 0.5 USDT and base taker tiers of 0.25% and 0.13%, respectively. Interpret the precision fields under the existing operator-confirmation rule before assigning tick and step. The probe leaves independent minimum base quantity, account fee tier, and fee deduction asset unverified. It does not activate market eligibility.

The [2026-12-01 directional depth probe](https://github.com/malune313-creator/LUNA-Arbitrage/actions/runs/46562305436/job/142352579121) measured 24 returned levels on the consumed side of each candidate leg from one bulk REST response. Local receive timestamp: `1796092576737`. Response SHA-256: `ec689ca534dc43e17ac007aa6f3a10fc6e7a5fb4a9014e05559a3b290c3c0a1c`.

| Market and side | Best-level base quantity | Visible base quantity | Visible quote value |
|---|---:|---:|---:|
| SOLUSDT asks | 0.007 SOL | 35.0558 SOL | 2,587.2003444 USDT |
| SOLIRT bids | 30.064 SOL | 83.9558 SOL | 18,233,508,113.8290 rial |
| USDTIRT asks | 747.43 USDT | 3,819.07 USDT | 11,455,831,029.50 rial |
| BTCUSDT asks | 0.000249 BTC | 0.147821 BTC | 8,939.03755519 USDT |
| BTCIRT bids | 0.001815 BTC | 0.032182 BTC | 5,787,671,332.885950 rial |
| ETHIRT asks | 0.00189 ETH | 5.73104 ETH | 29,084,952,815.27240 rial |
| ETHUSDT bids | 0.07506 ETH | 17.61354 ETH | 29,539.7068305 USDT |

Visible quote value is the sum of price times quantity over the returned levels. The seven raw `lastUpdate` values spanned 529 ms. This is a spread between exchange fields in one response. Decision-time freshness uses local receive time. The depth figures cover one sample and exclude fees and size rounding. Run stepped pricing with a specified input amount and supported rules to measure whole-route feasibility.

The [2026-12-01 virtual balance check](https://github.com/malune313-creator/LUNA-Arbitrage/actions/runs/46562566818/job/142353467901) priced each route independently with 100 virtual USDT on the same public REST snapshot (SHA-256 `93fd265bf3e240f6f795af09cf35dc4820b42ee1270a79c3e6db02bcfcd427fb`). It used stepped pricing, visible depth, dated options precision as provisional tick/step, value-based minimums and base-tier taker fees deducted from each output. Local snapshot ages at pricing start were 35 and 36 ms.

| Route | Returned USDT | Net USDT before residual valuation |
|---|---:|---:|
| USDT → SOL → IRT → USDT | 98.802375 | −1.197625 |
| USDT → BTC → IRT → ETH → USDT | 99.05481352188 | −0.94518647812 |

The run logs per-leg output, fees, levels traversed and residuals. Both calculations completed with negative returns. This was screen-only: no ledger application or execution acceptance. The provisional rules and one snapshot limit the result to this sample.

A [second 100 USDT check](https://github.com/malune313-creator/LUNA-Arbitrage/actions/runs/46562882189/job/142354531290) passed each example to the paper hunter and applied only a matching selected route to its own in-memory ledger. It used the same provisional rules as the pricing screen. The REST snapshot SHA-256 was `7def4bcfd26f9e1e04bdf5fbeb6c49a4ce64662ce229b12c441e30bb17c9afad`.

| Route | Screen net USDT | Hunter rejection | Closing USDT | Realized P&L | Trades |
|---|---:|---|---:|---:|---:|
| USDT → SOL → IRT → USDT | −0.948250 | `NEGATIVE_NET_PROFIT` | 100 | 0 | 0 |
| USDT → BTC → IRT → ETH → USDT | −1.37832766162 | `MARKET_UNTRUSTED` | 100 | 0 | 0 |

This confirms the rejection path for the two samples through hunter selection and in-memory ledger application. Positive settlement, restart recovery and execution acceptance on verified market rules remain separate checks.

The [depth-sized check](https://github.com/malune313-creator/LUNA-Arbitrage/actions/runs/46563345545/job/142356100517) used 100 virtual USDT as a budget cap and 0.5 USDT as the trial entry floor. Each leg still enforced its own minimum notional. The existing sizer samples 32 geometric grid points, refines the upper feasible size boundary where applicable, and chooses the tested size with the highest positive net return in the origin asset. A separate hunter check keeps the fresh USDTIRT cross-rate reference even for routes that do not trade it. The prior four-leg `MARKET_UNTRUSTED` result came from omitting that reference in the probe.

| Route | Best-price output per 1 USDT after assumed fees | Hunter result | Closing virtual USDT |
|---|---:|---|---:|
| USDT → SOL → IRT → USDT | 0.990490557 | `NEGATIVE_NET_PROFIT` | 100 |
| USDT → BTC → IRT → ETH → USDT | 0.988057349 | `NEGATIVE_NET_PROFIT` | 100 |

Both best-price bounds were below one. Deeper levels and quantity flooring can only reduce the return on this snapshot, so no tested route was allocated funds. Both ledgers recorded zero trades. The run used provisional market rules and one REST snapshot (SHA-256 `ee67688e14cf2be72821779ad4e55f5c7d06d36dcc61cec1aa8d9e22b708b2fd`). Positive selection and settlement still require acceptance evidence.

The [2026-12-01 timing probe](https://github.com/malune313-creator/LUNA-Arbitrage/actions/runs/46563791845/job/142357576378) measured the sizing and hunter calls separately with a monotonic performance counter. The snapshot SHA-256 was `9927de910dfa49cbcbe34c190c807fed726d05b78c29d706cd668fe0a3020265`.

| Route | Local book age at start (ms) | Sizing call (ms) | Hunter call (ms) |
|---|---:|---:|---:|
| USDT → SOL → IRT → USDT | 31 | 2.155 | 0.178 |
| USDT → BTC → IRT → ETH → USDT | 34 | 2.142 | 0.106 |

The hunter rejected both paths with `NEGATIVE_NET_PROFIT`. The two timings are independent diagnostic calls on one CI runner and one snapshot. They exclude network retrieval and do not measure positive settlement or exchange order fills. The 5-second threshold applies to book age at decision time. Full-catalog scan latency and positive paper settlement latency remain unmeasured.

A [synthetic five-leg regression](../../tests/test_discovery_hubs.py) verifies the path from catalog discovery to positive paper settlement. With a 100-rial allocation cap and only 50 DOGE visible on the final sale side, the selected amount fits the estimated capacity and stays below the cap. The test persists one trade and reloads the ledger to verify the route, realized P&L and balance reconciliation against the configured opening balance. An isolated direct run of the entire regression took about 5.2 ms, including discovery, planning and JSON save/reload. This is a single local test measurement with synthetic books, including a synthetic ETHBTC pair. Five-leg timing on real Nobitex books remains open.

`BTCUSDT`, `BTCIRT` and `USDTIRT` are the markets in the measured reference example. Choose an acceptance route from the catalog using the same evidence checks for every leg. Verify overlapping book freshness at decision time from the receive-time history, then establish dated tick, step, minimum quantity/value and fee evidence for every leg. The [consolidated operating rules](../nexus/RULES_CONSOLIDATED_2026-11-28.md) record base taker fees of 0.25% for IRT and 0.13% for USDT. The [market evidence](../nexus/MARKET_RULES_EVIDENCE_2026-11-23.md) records observed BTC price and quantity grids, with minimum quantity still unknown. Treat those observations as evidence for investigation and use the configured rules gate for acceptance. A subscription acknowledgment establishes channel access only. If any leg lacks sufficient coverage or verified metadata, keep the cycle in screen-only evaluation.

### Automatic execution objective

The owner confirmed automatic spot arbitrage as the eventual objective on 2026-12-01. The current migration delivers and validates the paper decision engine. The [live readiness model](../nexus/LIVE_READINESS_MODEL_2026-11-29.md) carries the subsequent L1 account-read, L2 dry-run intent, L3 capped execution and L4 scaling gates, including the documented limitations on order identification and fill reconciliation.

### Progress checkpoint

The migration is at step 6 of 7. The working estimate for stage 6 is approximately 60%, based on completed preparation and synthetic checks. This is a qualitative estimate. The plan assigns no percentage weights, and acceptance remains open until the real-data and operational evidence below is recorded. The source and synthetic baselines are pinned, public-feed and sample-based replay checks have run, and the SQLite settlement fault and backup drills passed on temporary data. The real-feed acceptance run must still show progressing snapshots and a traceable outcome under dated market rules. The [isolated GitHub probe](https://github.com/malune313-creator/LUNA-Arbitrage/actions/runs/46569466613/job/142376688040) passed the closed-rules case with two public REST polls, progressing receive timestamps, HTTP readiness on both polls, and zero trades. REST retrieval took 1,439 and 1,537 ms. Service processing took 77 and 76 ms. The verified-rules acceptance run remains open. [Full CI](https://github.com/malune313-creator/LUNA-Arbitrage/actions/runs/46569482942) passed 668 tests on each of Python 3.12 and 3.13 for `fb51000d`. [CI also passed](https://github.com/malune313-creator/LUNA-Arbitrage/actions/runs/46570885903) for `67a99593`. Replay of the retained event archive and operational recovery on a copy of the actual paper state remain open.

The [archived reference replay workflow](../../.github/workflows/nexus-archive-replay.yml) and the [local replay command](../../tools/replay_reference_archive.py) share the same implementation. It verifies the recorded stream SHA-256 hashes, clears books when their recorder connection ends, and counts timestamps with all three reference books within 2, 3, 5 and 8 seconds of local receive age. A local two-session synthetic check with market parsing stubbed verified freshness counts, disconnect invalidation, JSON output and rejection of a stream whose hash changed. The [latest replay workflow](https://github.com/malune313-creator/LUNA-Arbitrage/actions/runs/46650753699) and [standard CI on the same revision](https://github.com/malune313-creator/LUNA-Arbitrage/actions/runs/46650753796) reported failure. The replay job had no step details, so the cause and the real-archive result remain unverified.

#### Laptop checkpoint: run the archive check locally

Use an authenticated GitHub CLI with access to LUNA-Arbitrage and Python 3.12 or newer. In the repository root, use `codex/nexus-paper-baseline` and an empty destination directory for the capture. If you already have the archive ZIP, extract it into that directory and skip the download command.

```bash
gh run download 46545905381 --repo malune313-creator/LUNA-Arbitrage --name nexus-public-capture-1800s --dir capture-1800
python -m pip install -e .
python tools/replay_reference_archive.py capture-1800 --output archive-reference-coverage.json --records-output archive-reference-snapshots.jsonl
```

The [30-minute archive](https://github.com/malune313-creator/LUNA-Arbitrage/actions/runs/46545905381/artifacts/15439968691) is scheduled to expire on 2026-12-08 at 01:01 UTC. Preserve the JSON report, optional snapshot JSONL, and replay commit SHA with the acceptance evidence. The JSONL can feed `LunaService.replay()` on an isolated paper service. A direct integration check fed the actual synthetic archive export into the service. Its snapshot logs showed `USDTIRT` aging by 50 ms, disappearing after an invalid update, returning with age zero on a valid publication, and disappearing on disconnect. The isolated run had zero ledger entries with market rules absent. Each line contains `received_ms`, a normalized snapshot payload with the available reference symbols, and `book_received_ms` for those symbols. It preserves missing books after invalid updates and disconnects. The export contains WebSocket observations from the three reference markets. Time-aligned REST recovery records and the complete operational acceptance run remain pending. The report measures simultaneous WebSocket book freshness. The `blocking_books_at_5000_ms` field counts missing and stale books by market at each reference-event timestamp, after processing all events at that timestamp. Several markets can block the same timestamp, so counts should be read per market. Route pricing and decision parity still require separate evidence. The archive reader now retires a cached reference book when its owning session sends an invalid replacement, matching the paper feed's invalidation behavior. The [archive regression](../../tests/test_replay_reference_archive.py) covers that case, disconnects, and a mismatched stream checksum.

The focused regression passed locally with the project's publication parser and book validation against a synthetic capture. The local runner invoked the test directly because pytest was unavailable. The replay workflow now runs that pytest regression on Python 3.12 before downloading the retained capture. Changes to the replay script, its regression or the book parsing paths trigger the workflow on this PR. Keep the synthetic result and the real-capture result as separate evidence in the acceptance report.

The laptop checkpoint requires access to the private GitHub archive. Continue synthetic recovery checks and market evidence review independently while the archive report is pending.

#### Remaining acceptance work

| Work | Evidence required to close it |
|---|---|
| Replay the retained 30-minute capture | Preserve the JSON coverage report, source manifest and replay commit. Check reference freshness and reconnect gaps before selecting an acceptance route. |
| Confirm market rules for one route | Record dated tick, step, minimum quantity/value and fee evidence for every leg. Confirm any operator activation required by the rules gate. |
| Compare paper and replay decisions | With identical books, timestamps, starting capital and rules, compare route IDs, leg amounts, residuals, decision reasons and ledger outcomes. Retain the input and result, including zero eligible opportunities when applicable. |
| Verify recovery of the actual paper state | Restore a quiesced backup into isolation. Reconcile incomplete cycles and verify balances and P&L across restart and retry. Record which ledger backend the acceptance run uses. |
| Close stage 6 | Run the isolated paper session and full CI. Archive readiness, progressing snapshots, reason counts, rule versions and a traceable outcome. Stage 7 expansion uses independent recordings after acceptance. |

#### Operational recovery acceptance on an isolated copy

For the deployed JSON paper backend, use a quiesced backup of the entire configured state directory. Record the backup timestamp and file hashes, including `ledger.json` and `dedupe.json`. Check that both files come from the same capture. Preserve the source backup and point the test service to a separate writable copy. Record the revision and rules version used in the test.

1. Before feeding data, compare per-origin balances, realized P&L, and trade count with the backup. If the copied state fails to load, retain the startup error and reconcile the source files before retrying.
2. Replay the last known book input with a fresh decision clock and the saved rules. When the test input exercises an already-applied opportunity, verify the duplicate rejection, unchanged balances and P&L, and unchanged trade count.
3. Restart the isolated service and compare the JSON state again. Verify the source backup hashes and retain the startup and decision outputs. If the recorded books or rules required for the duplicate check are unavailable, record that portion as pending.
4. For a SQLite-based acceptance run, use the backend's backup API while writers are quiesced, verify integrity, and reconcile incomplete cycles on the copies. Record the backend actually used.

Seven focused JSON ledger checks passed in a direct local run after the Decimal reconciliation fix, including JSON reload and recovery after an interrupted save. The [full CI](https://github.com/malune313-creator/LUNA-Arbitrage/actions/runs/46654285871) and [archive replay](https://github.com/malune313-creator/LUNA-Arbitrage/actions/runs/46654286033) on `3de791c` reported failure. The actual-state recovery evidence is pending.

#### Reference route evidence for paper acceptance

Use the NEXUS [change-impact review](https://github.com/malune313-creator/NEXUS/blob/feature/whale-flight-core/nexus-core/docs/CIE_CHANGE_IMPACT.md) to trace the prerequisites for one paper decision. The reference candidate is `USDT → BTC → IRT → USDT`. Its three markets were present in the [public options probe](https://github.com/malune313-creator/LUNA-Arbitrage/actions/runs/46562079558/job/142351814050) on 2026-12-01.

| Leg | Market | Observed price / amount precision | Quote minimum from `minOrders` | Documented base taker tier | Fee deduction asset under the documented received-asset rule |
|---|---|---|---|---|---|
| Buy BTC with USDT | BTCUSDT | 0.01 USDT / 0.000001 BTC | 0.5 USDT | 0.13% | BTC |
| Sell BTC for IRT | BTCIRT | 10 rial / 0.000001 BTC | 500,000 rial | 0.25% | IRT |
| Buy USDT with IRT | USDTIRT | 10 rial / 0.01 USDT | 500,000 rial | 0.25% | USDT |

The [consolidated rules](../nexus/RULES_CONSOLIDATED_2026-11-28.md) record the operator's precision interpretation and its still-pending written acknowledgment, plus the outstanding fee tier check. The table records the observed precision fields and base tiers. The [live readiness evidence](../nexus/LIVE_READINESS_MODEL_2026-11-29.md) cites Nobitex's published received-asset fee basis, which determines the deduction assets in the table for the paper model. Account-specific tier, fee rounding and per-fill reconciliation remain open at their respective gates. Use the approved minimum-quantity model for each leg and obtain any [required owner activation](../nexus/DECISION_8_VALUE_BASED_MINIMUM_2026-11-28.md) before treating the route as eligible.

A [synthetic stepped-pricing regression](../../tests/test_stepped_pricing.py) passed in a direct run for the reference cycle. It verifies deduction in BTC, IRT and USDT at the documented base rates, propagation of each net output into the next leg, and separate accounting of BTC left after quantity-step rounding. The fixture establishes paper model behavior. Market eligibility and real-data acceptance still require the evidence above.

A [synthetic rules-to-graph regression](../../tests/test_mvp_rules.py) passed in a direct run. The draft value-based rules load no markets. A complete activated fixture admits the three reference markets and yields `USDT → BTC → IRT → USDT`. Removing the written source from the USDTIRT rule excludes that market and removes the cycle. Test activation applies only to temporary fixture data. Real-market rules and approval remain pending.

The [same-sample freshness check](https://github.com/malune313-creator/LUNA-Arbitrage/actions/runs/46566122584/job/142365387095) found 29 of 30 complete sets at the five-second threshold with REST recovery and zero with WebSocket alone. Use this evidence to preserve the existing threshold for the reference candidate. For event-archive parity, retain the input source and receive time per book and apply a REST recovery book only after its recorded arrival. The short probe does not supply the complete time-aligned input needed for that replay. Record the route as an acceptance candidate with rules confirmation and event-archive parity open.

### Build order on the existing project

1. **Freeze the baseline.** Pin the source SHA, rules format and existing CI run. Use the [deterministic paper baselines](../../tests/test_nexus_baseline.py) for the IRT → BTC → USDT → IRT and IRT → BTC → USDT → ETH → IRT cycles. The fixtures pin route IDs, leg amounts, residuals and acceptance and stale-book decisions. The four-leg fixture also checks discovery and rejection when only the final book is stale. Both fixtures use synthetic inputs. Step 3 requires dated market evidence for each leg of the initial acceptance cycle.
2. **Capture and normalize.** Use the public recorder on a laptop or host with a verified API and WebSocket connection. Start with a 30-minute spot-market capture and retain raw data plus a checksum manifest, inventory, subscription outcomes and reconnect gaps. Record actual duration and per-symbol coverage. Test normalization against the captured message format.
3. **Verify one cycle.** Select a discovered cycle for which every market has supported, dated rules and fee evidence and sufficient fresh book coverage. Keep screen-only runs explicitly labeled and keep incomplete markets gated. An accepted metadata record may still yield zero eligible trades.
4. **Align both decision paths and measure.** Feed identical books, timestamps, capital and rule versions to replay and paper evaluation. Compare route IDs, leg amounts, residuals and reason codes. On the same recording compare each age limit's book and route coverage, retained depth and net return after delay, and explain missing periods. Repeat across market conditions before changing the limit.
   A [synthetic REST parity regression](../../tests/test_mvp_service.py#L635) passed in a direct local run. Two isolated services process eight identical timestamped snapshots through direct steps and replay. Their per-snapshot decisions, balances, realized P&L and complete ledger entries match. A direct run of the extended test also confirmed byte-for-byte equality of the persisted JSON ledger and duplicate-prevention files. Each books the same route twice, once after warm-up and once after changed depth. The actual hunter and ledger run in both paths. Both services now load the same temporary rules file through the normal configuration path, including after restart. A direct run confirmed that file-backed rules preserve parity and the two expected synthetic ledger entries. The restart extension reloads both services and processes four more unchanged snapshots. It exposed a JSON recovery failure because Decimal addition may round differently when summing realized P&L from zero and when applying the same trades to an opening balance. Ledger loading now validates the balance against the aggregate identity or against the ordered trade postings, and still reconciles realized P&L against the trade history. In a direct rerun, both services restarted, produced identical decisions and persisted state, and kept the two original trades without duplication. An inconsistent trade history was still rejected. This establishes same-input REST service parity for the synthetic fixture before and after restart. The retained real-feed replay, delay and age-window comparisons, and per-leg residual parity remain open.

   The [four-window reference probe](https://github.com/malune313-creator/LUNA-Arbitrage/blob/be2feca16c692034ee72a9a0490e87aaa2a94ecd/.github/workflows/nobitex-reference-recovery.yml) compares complete BTCIRT, BTCUSDT and USDTIRT book sets at 2, 3, 5 and 8 seconds of local receive age on the same sampled timestamps. It reports WebSocket-only coverage and coverage with REST recovery of USDTIRT. The REST retrieval trigger remains at 5 seconds for all comparisons, with at least 4 seconds between requests. The probe records per-sample ages and outcomes. A scripted age comparison passed locally. The [live 30-sample comparison](https://github.com/malune313-creator/LUNA-Arbitrage/actions/runs/46566122584/job/142365387095) found zero complete WebSocket-only samples at each window. With REST recovery, complete sets numbered 20, 25, 29 and 29 at 2, 3, 5 and 8 seconds respectively. All eight REST requests returned valid reference books. In this sample, widening from 5 to 8 seconds added no coverage. The decision threshold remains 5 seconds. This probe measures book coverage. Depth and net return after delay still require replay.

   The [fixed-snapshot delay probe](https://github.com/malune313-creator/LUNA-Arbitrage/actions/runs/46566645411) extends the same-sample comparison with 0, 250 and 1,000 ms decision delays. For each freshness window it counts complete, priceable and positive samples for USDT → BTC → IRT → USDT at a fixed 100 virtual USDT. The report retains the reference source, pricing errors, net USDT and visible-depth-to-required-quantity ratios per leg. It uses provisional rules and output-deducted base-tier fees. It ages already received books without consuming later arrivals, so the results measure freshness sensitivity for held snapshots. Repricing against subsequent books requires a timed replay. The pricing path passed a local synthetic check. The [live 30-sample run](https://github.com/malune313-creator/LUNA-Arbitrage/actions/runs/46566645411/job/142367164354) returned the following complete and priceable counts. Every complete sample priced successfully.

   | Receive-age window | 0 ms delay | 250 ms delay | 1,000 ms delay |
   |---|---:|---:|---:|
   | 2 s | 18 | 16 | 13 |
   | 3 s | 23 | 23 | 18 |
   | 5 s | 30 | 30 | 30 |
   | 8 s | 30 | 30 | 30 |

   No priceable sample had a positive net return at the 100 USDT test size. The current 5-second threshold remains in place.

   A next-sample comparison reprices the same 100 USDT reference cycle using the books available at each of two consecutive observation times, with the 5-second receive-age limit. The report retains actual elapsed time and changes in net USDT and the weakest leg's visible-depth ratio. Pairs with missing or unpriceable observations remain in the report without a numeric delta. A scripted check passed for elapsed time, signed deltas and missing observations. The [live run](https://github.com/malune313-creator/LUNA-Arbitrage/actions/runs/46567130270/job/142368807913) priced both observations in all 29 consecutive pairs. Elapsed time ranged from 1,000 to 2,189 ms. Net return changed in 9 pairs, with changes from −0.179550 to +0.179550 USDT. Changes in the weakest leg's visible-depth ratio ranged from −0.069534 to +0.069534. The sampling interval is about one second plus collection time. This comparison measures repricing of the entire cycle at the next observed sample. Per-leg execution timing on the event archive remains open.

   The per-leg replay probe uses `priced_with_latency` on receive-ordered books retained by the reference sampler. It evaluates 0, 250 and 1,000 ms between legs, with a 5-second age limit and a fixed 100 USDT test stake. Attempts extending beyond the last observation are counted separately. A local check confirmed that a later reference book changes the estimate only once the final leg reaches its receive time. The [30-sample public run](https://github.com/malune313-creator/LUNA-Arbitrage/actions/runs/46567767597/job/142370949798) priced 30, 29 and 24 starts at 0, 250 and 1,000 ms between legs, respectively. Four starts failed pricing at 1,000 ms. One start at 250 ms and two at 1,000 ms extended beyond capture. Each delay had zero positive outcomes and a priced net range of −1.028050 to −0.908350 USDT. The sampler retains observed books at approximately one-second intervals, so this is a replay of sampled states. Full event capture, reconnect invalidation and live fill behavior require separate evidence.

5. **Harden settlement in parallel with data collection.** Reproduce the existing interruption after balance application and before P&L recording. Verify rollback/retry behavior at each write boundary in the new design. Back up existing paper state and test the schema upgrade on a copy. Send legacy partial records to reconciliation unless their prior writes can be established.
   The SQLite settlement path now acquires one write transaction for cycle creation, reservation, balance deltas, realized P&L and completion under the stable settlement ID. A single database and existing split SQLite files are supported in durable rollback-journal mode. Split files use SQLite attached databases in one transaction. Reopening after an injected failure at the balance, P&L or completion write boundary allowed exactly one successful retry. A concurrent duplicate on one database committed once. A pre-existing incomplete cycle with an applied balance delta is flagged for reconciliation without applying another delta. Eight direct local settlement checks passed on temporary databases. The live paper MVP continues to use its JSON ledger. A [JSON ledger interruption regression](../../tests/test_paper_ledger.py) injected a failure immediately before the atomic file replacement. A direct run on temporary files confirmed that the last committed JSON stayed byte-identical and that an isolated backup could load, apply the pending trade once, and reload with reconciled balances, P&L and records. A [service-level recovery regression](../../tests/test_mvp_service.py) also passed in a direct run. It closes the service, copies the temporary state directory, starts a new service on the copy, and feeds the same order books and a scripted route. The restored service rejects the route as `UNCHANGED_BOOK`, retains one ledger entry, and leaves the original ledger and deduplication files byte-identical. Two additional direct service checks restored synthetic state with a missing or malformed deduplication file. Startup refused both copies and preserved the original state and the restored ledger bytes. Operational recovery still requires a quiesced backup of the actual state directory. Keep the JSON ledger and its deduplication state from the same backup, since these checks cover missing and unreadable files and do not establish consistency between separately captured files. The [backup and recovery regression](../../tests/test_settlement.py) restored three synthetic legacy stores using SQLite's backup API while no writer was active. Each copy passed `PRAGMA integrity_check`. Running the revised settlement against only the copies moved the incomplete cycle to `NEEDS_RECONCILIATION`; the original stayed `FILLED`, and the restored balance and P&L stayed at 1,060.5 IRT and zero. The change uses the existing SQLite schema. Before operational acceptance, repeat the restore on a quiesced backup of the actual paper state and reconcile incomplete cycles.

6. **Run an isolated paper acceptance session.** Use verified metadata, separate state and persistent archive storage. Check readiness, advancing snapshots, reason counts and traceability. Run full CI and restart tests. Archive the acceptance report with actual coverage and results, including a zero-opportunity outcome if observed.
   An [isolated MVP acceptance regression](../../tests/test_mvp_web.py) uses a temporary state directory and two synthetic snapshots. It verifies liveness before input, readiness after input, advancing snapshot timestamps, an explicit closed rules gate and an empty trade ledger. The service and HTTP request handler passed a direct local check. The sandbox denied a listening socket, so the real loopback transport remains for CI. This checks the fail-closed path. Real-feed acceptance still requires verified rules and retained input data.

7. **Expand from evidence.** Repeat with recordings from independent periods. Increase market eligibility only when metadata is verified and measure actual bottlenecks before changing language or runtime. Acceptance remains paper-only.
