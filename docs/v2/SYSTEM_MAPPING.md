# LUNA V2 — System Mapping
**Document ID:** LUNA-SM-001  
**Version:** 1.0.0  
**Status:** DRAFT FOR REVIEW  
**Created:** 2026-11-08  
**Target branch:** rebuild-v2

## 1. Purpose
Establish the system boundary, actors, inputs, outputs, subsystems, data flows, and failure paths for a clean LUNA rebuild. This document is a mapping artifact, not proof that any component is implemented or connected to Nobitex.

## 2. Product definition
LUNA is a deterministic, event-driven, single-exchange Spot arbitrage research and paper-trading system for Nobitex. It identifies executable conversion cycles across Nobitex assets and simulates execution against public order-book liquidity.

### In scope
- Nobitex Spot public market data.
- Triangular arbitrage as the initial cycle type.
- Configurable multi-asset cycles after triangular paths are validated.
- REST snapshots and WebSocket market-data updates.
- Market metadata, trading constraints, and explicitly configured fee assumptions.
- Executable-price calculations using order-book depth.
- Opportunity validation, ranking, and capital-conflict prevention.
- Local paper execution, portfolio/inventory simulation, historical replay, and audit records.
- Read-only monitoring and dashboard capabilities in later phases.

### Out of scope for the initial release
- Cross-exchange arbitrage.
- Futures, margin, leverage, lending, staking, or derivatives.
- Real order placement, amendment, cancellation, or withdrawal.
- Private-account access and account-balance retrieval.
- AI/LLM-based market decisions.
- Profitability claims based only on theoretical prices or synthetic test data.

## 3. System actors and external systems
| Actor / system | Responsibility | Trust boundary |
|---|---|---|
| Project operator | Sets configuration, starts/stops LUNA, reviews reports | Human input; configuration must be validated |
| Nobitex public REST API | Supplies snapshots and public market metadata | External, rate-limited, may fail or change |
| Nobitex public WebSocket | Supplies market-data updates | External, asynchronous, disconnectable |
| Local configuration | Holds symbols, fee assumptions, limits, risk policy | Version-controlled examples only; runtime secrets never committed |
| Local archive / database | Stores normalized events, decisions, and replay data | Local persistence; corruption and disk exhaustion considered |
| Paper portfolio | Tracks simulated balances, reservations, fills, and residual inventory | Simulation only; never represents exchange balances |
| Read-only dashboard (later) | Displays health, markets, opportunities, and simulation results | Must not expose exchange write actions |

## 4. Context and trust-boundary view
~~~text
                  OPERATOR
                     |
              validated config
                     v
+---------------------------------------------------------+
|                         LUNA                            |
|                                                         |
|  Ingestion -> Validation -> Market Registry             |
|       |             |                |                  |
|       v             v                v                  |
|  Normalized Events / Synchronized Order-Book State      |
|                         |                               |
|                         v                               |
|  Asset Graph -> Cycle Discovery -> Executable Pricing   |
|                                      |                  |
|                                      v                  |
|  Fees -> Liquidity -> Slippage -> Risk / Validation     |
|                                      |                  |
|                                      v                  |
|                      Decision & Allocation              |
|                                      |                  |
|                                      v                  |
|                         Paper Execution                 |
|                                      |                  |
|                  Portfolio / Event Archive              |
|                                      |                  |
|                     Replay / Reports / UI               |
+---------------------------------------------------------+
          ^                               |
          | public read-only data         | no exchange writes
          |                               v
   +---------------+                NO LIVE EXECUTION
   |   NOBITEX     |
   | REST + WS API |
   +---------------+
~~~

## 5. Inputs
Every market-data input must retain source, exchange timestamp (if provided), local receive timestamp, market symbol, and validation state.

| Input | Source | Required handling |
|---|---|---|
| Order-book snapshot | Public REST | Parse bid/ask levels; reject malformed, empty, crossed, or stale books |
| Order-book updates | Public WebSocket | Apply only to the correct market and sequence/version context; detect gaps and resynchronize |
| Market list / metadata | Public REST or verified official source | Normalize market identity, base/quote assets, status, precision and minimums |
| Fee schedule | Official public source plus explicit operator configuration | Record fee type, tier, effective date, source and review date; unknown fee blocks acceptance |
| Runtime policy | Local config | Validate cycle length, freshness, capital, risk, fee assumptions and storage settings |
| Historical records | Local archive | Validate schema version, timestamps, ordering and integrity before replay |

No account balance, API secret, or private endpoint is required for the initial paper-only system.

## 6. Outputs
- Normalized market snapshots and feed-health state.
- Discovered candidate cycles with ordered markets and conversion directions.
- Executable estimates derived from order-book depth, not last-traded price.
- Gross and net estimates, fees, slippage assumptions, consumed depth, and residual asset amounts.
- Decision state: ACCEPT, REJECT, or HOLD, with deterministic reason codes.
- Paper fills, partial fills, rejected legs, incomplete cycles, and simulated portfolio state.
- Durable event/audit records and replayable archives.
- Health, diagnostic, and performance reports.

Every reported opportunity must include calculation inputs, timestamps, configuration version, and a traceable decision reason.

## 7. Core subsystem map
1. **Configuration & Policy** — typed settings, validation, explicit fee tier and risk limits.
2. **Exchange Adapter** — isolated Nobitex REST and WebSocket public-data clients.
3. **Market Data Ingestion** — snapshot acquisition, streaming updates, rate-limit handling.
4. **Data Quality & Synchronization** — freshness, timestamp skew, continuity, duplicate and gap detection.
5. **Market Registry** — canonical assets/markets, status, precision and minimum constraints.
6. **Order-Book State** — normalized depth, immutable snapshots or safely versioned state.
7. **Graph & Cycle Discovery** — directed asset conversion graph and bounded cycle enumeration.
8. **Execution Mathematics** — depth-aware conversion, fee calculation, rounding and residual amounts.
9. **Liquidity & Slippage** — executable quantity, depth consumption, market impact and conservative bounds.
10. **Risk & Decision Engine** — capital/inventory constraints, fail-closed validation and deterministic ranking.
11. **Paper Execution & Portfolio** — virtual orders/fills, partial completion, reservations and residual inventory.
12. **Archive & Replay** — versioned event persistence and deterministic historical replay.
13. **Observability & Reporting** — structured logs, metrics, health and decision explanations.
14. **Read-only API/UI (later)** — presentation and inspection only.

## 8. End-to-end data and decision flow
1. Start with validated configuration; refuse startup for invalid or ambiguous critical settings.
2. Fetch market metadata and REST order-book snapshots within documented rate limits.
3. Establish WebSocket subscriptions and reconcile updates with snapshots using verified protocol semantics.
4. Normalize incoming data and attach source timestamps, receive timestamps and sequence/version context where available.
5. Mark each market book VALID, STALE, DESYNCHRONIZED, INVALID, or UNAVAILABLE.
6. Build the active market registry and directed conversion edges only from eligible markets.
7. Discover bounded cycles; triangular cycles are the first supported target.
8. Calculate executable conversions by consuming the relevant bid/ask levels for the proposed quantity.
9. Apply explicit fee schedules, precision, minimum-size, depth and conservative slippage constraints at every leg.
10. Evaluate capital, asset inventory, incomplete-cycle exposure, market-data age, and operational risk.
11. Return ACCEPT only when all mandatory gates pass; otherwise REJECT or HOLD with reason codes.
12. Reserve virtual capital and run paper execution, including partial fills, rejected legs, latency and residual inventory.
13. Persist inputs, decisions, simulated fills and portfolio changes with schema/config versions.
14. Replay archived data and compare expected versus simulated realized outcomes.

## 9. Critical invariants
- One exchange only: Nobitex Spot.
- Public market data only in the initial release.
- No live exchange write capability in the paper-only runtime.
- No private-account or withdrawal capability.
- Decimal arithmetic for all financial values; binary floating point is prohibited for monetary calculations.
- Last-traded price is informational and never an executable conversion price.
- Bid is used when selling base asset; ask is used when buying base asset, with depth consumed in price order.
- A missing/unknown fee, precision, minimum, market status, or required data-quality field must fail closed.
- Stale, crossed, malformed, incomplete, or desynchronized order books cannot produce ACCEPT decisions.
- Each leg must satisfy market-specific precision, minimum quantity/notional and available depth.
- A cycle is not considered complete merely because its first leg filled.
- Partial fills and residual inventory remain visible and valued conservatively.
- Every decision must be deterministic, explainable and reproducible from recorded inputs and configuration.
- The operator can stop the runtime without initiating exchange-side actions.

## 10. Failure paths and required response
| Failure | Detection | Required safe response |
|---|---|---|
| REST timeout / rate limit | Request error, 429, timeout | Back off; retain last known data only as stale; do not trade on it |
| WebSocket disconnect | Connection close / missed heartbeat | Mark affected books stale; reconnect and obtain fresh REST snapshot |
| Update gap or invalid update | Sequence/version or parser inconsistency where supported | Invalidate affected book and resynchronize |
| Timestamp skew | Exchange/receive timestamp policy | HOLD affected markets until synchronized |
| Malformed/crossed/empty book | Schema and market sanity checks | Reject snapshot/update; record diagnostic |
| Unknown fee or market constraint | Configuration/metadata validation | Reject opportunity; never substitute a guessed value |
| Insufficient depth / minimum failure | Per-leg executable calculation | Reject or reduce candidate size and recalculate all legs |
| Partial fill / rejected paper leg | Paper executor result | Mark cycle incomplete; retain residual inventory and risk exposure |
| Archive write failure / disk full | Persistence error and disk health | Stop new paper-cycle admissions; surface critical health state |
| Process crash / restart | Supervisor or startup recovery | Restore only validated persisted state; reconcile archive; never infer a completed cycle |
| Configuration drift | Config version/hash change | Start a new run identity; preserve prior decision provenance |

## 11. Security and operational boundaries
- Do not commit environment files, credentials, tokens, private keys, account identifiers or private data.
- The initial public-data runtime must not request API credentials.
- Future credential-based features require a separate security review and explicit scope approval.
- Logs must redact secrets and avoid unnecessary personal/account data.
- Dashboard/API access must be read-only by design in the paper-only release.
- Apply request timeouts, bounded queues, rate limits, retry budgets and graceful shutdown.
- Persist schema version, software version, config hash and timestamps for reproducibility.

## 12. Initial deployment shape
**Development:** one Python process, typed configuration, local SQLite/JSONL archive, deterministic tests, no credentials.

**Paper runtime:** supervised process with REST bootstrap, WebSocket feed, in-memory synchronized books, deterministic scanning, paper portfolio and durable archive.

**Later expansion:** read-only API/dashboard and optional PostgreSQL only after event contracts, data retention and runtime stability are validated. Distributed services are not justified until measured scale requires them.

## 13. Unresolved questions (Research / Requirements)
- Current official REST endpoint contracts, pagination, symbols and rate limits.
- Current WebSocket protocol, subscription lifecycle, heartbeat and resynchronization semantics.
- Official market metadata source and exact precision/minimum semantics per market.
- Current maker/taker fee sources, tiers, fee currency and discount rules.
- Whether public market metadata exposes every field needed for safe Spot execution simulation.
- Timestamp semantics, update sequencing guarantees and cross-market synchronization limits.
- Conservative paper-fill model and treatment of queue position / latency.
- Supported cycle-length ceiling and resource budget.
- Archive retention, expected disk usage and operational runtime target.

Until these questions are resolved with evidence, corresponding features remain unvalidated and must not be treated as production-ready.

## 14. Stage 1 exit criteria
Stage 1 can be marked COMPLETE AND TESTED only after:
- Scope, actors, boundaries, inputs, outputs and subsystem ownership are reviewed.
- Data flow and failure paths are traced end to end.
- Every critical invariant has an owner and a validation method.
- Open questions are transferred into the Research and Requirements registers.
- The operator approves this mapping baseline.

**Current stage status: IMPLEMENTED BUT NOT VALIDATED.** This document is committed as a draft mapping baseline; operator review and evidence-backed research are still required.
