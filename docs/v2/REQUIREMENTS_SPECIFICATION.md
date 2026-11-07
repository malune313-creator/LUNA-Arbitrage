# LUNA V2 — Requirements and Specification
**Document ID:** LUNA-REQ-001  
**Version:** 0.1.0  
**Status:** BASELINE DRAFT — OPERATOR REVIEW REQUIRED  
**Date:** 2026-11-08  
**Branch:** rebuild-v2

## 1. Purpose
Define testable functional and non-functional requirements for the initial LUNA paper-only release. Requirements are implementation-independent unless a technology is explicitly constrained.

## 2. Product boundary
- Exchange: Nobitex only.
- Market: Spot only.
- Strategy: triangular arbitrage first; configurable multi-asset cycles only after triangular validation.
- Operating mode: public market data, local simulation and historical replay.
- Prohibited in initial release: authenticated private-account access, real order placement/amendment/cancellation, withdrawals, cross-exchange trading, futures/margin, and AI/LLM decision-making.

## 3. Requirement priority
- MUST: release-blocking requirement.
- SHOULD: expected unless a documented exception is approved.
- COULD: deferred enhancement.

## 4. Functional requirements

### Configuration and startup
- FR-CFG-001 MUST: Load runtime configuration from an explicit file/environment layer with documented precedence.
- FR-CFG-002 MUST: Validate required settings at startup and fail with actionable errors; no silent defaults for fee tier, capital, precision, minimums or risk limits.
- FR-CFG-003 MUST: Assign each run a unique run identifier and record software version and configuration hash.
- FR-CFG-004 MUST: Start in public-data/paper-only mode; no live-trading mode flag may be exposed in the initial release.

### Market data
- FR-MD-001 MUST: Retrieve public Nobitex Spot order-book snapshots using documented REST endpoints.
- FR-MD-002 MUST: Parse prices and quantities directly from decimal strings into Decimal.
- FR-MD-003 MUST: Maintain source timestamp, local receive timestamp, market identity and validation state for each book.
- FR-MD-004 MUST: Subscribe to configured public order-book channels through an isolated adapter.
- FR-MD-005 MUST: Obtain a REST snapshot before a market book is considered synchronized after initial connection or reconnect.
- FR-MD-006 MUST: Mark a book stale or invalid after disconnect, parse error, timestamp violation or uncertain update continuity.
- FR-MD-007 MUST: Apply centralized request-rate limiting and bounded retry/backoff.
- FR-MD-008 SHOULD: Support controlled refresh of market metadata and record the source/effective time.

### Market registry and data quality
- FR-MKT-001 MUST: Represent each market with canonical market symbol, base asset, quote asset and active/disabled state.
- FR-MKT-002 MUST: Store price precision, quantity precision, minimum quantity/notional and fee assumptions only when sourced or explicitly configured.
- FR-MKT-003 MUST: Reject ambiguous, duplicate or conflicting market definitions.
- FR-DQ-001 MUST: Validate order-book schema, positive prices/quantities, ordering, non-crossed best bid/ask and freshness.
- FR-DQ-002 MUST: Detect duplicate or out-of-context updates where protocol metadata permits.
- FR-DQ-003 MUST: Expose per-market states VALID, STALE, DESYNCHRONIZED, INVALID and UNAVAILABLE.
- FR-DQ-004 MUST: Fail closed when a required quality property cannot be established.

### Graph and opportunity discovery
- FR-GR-001 MUST: Model assets as graph nodes and executable market directions as directed edges.
- FR-GR-002 MUST: Discover cycles with deterministic ordering and duplicate elimination.
- FR-GR-003 MUST: Support cycle lengths of 3, 4, or 5 conversion legs; no cycle may exceed five legs.
- FR-GR-004 MUST: Exclude inactive markets and edges whose metadata or books are not valid.
- FR-GR-005 MUST: Prevent unbounded cycle enumeration and enforce configured resource limits.
- FR-GR-006 MUST: Validate that a cycle is closed (start asset equals end asset), has no repeated intermediate asset unless an explicitly approved strategy later allows it, and uses a valid directed market edge for every leg.
- FR-GR-007 MUST: Evaluate both valid directions where the market graph supports them.
- FR-GR-008 MUST: Preserve cycle length and ordered asset/market path in every candidate and execution record.

### Execution mathematics and profitability
- FR-MATH-001 MUST: Use Decimal for all monetary and quantity calculations.
- FR-MATH-002 MUST: Use asks when buying base asset and bids when selling base asset.
- FR-MATH-003 MUST: Consume multiple order-book levels when required by the proposed quantity.
- FR-MATH-004 MUST: Calculate per-leg input, output, consumed depth, fee, rounding and residual amount.
- FR-MATH-005 MUST: Apply fee currency and fee timing exactly as specified by verified configuration.
- FR-MATH-006 MUST: Enforce market-specific precision, minimum quantity and minimum notional for every leg.
- FR-MATH-007 MUST: Report gross and net results separately and include all known costs.
- FR-MATH-008 MUST: Never use lastTradePrice as an executable price.
- FR-MATH-009 MUST: Return HOLD/REJECT when fees, constraints, or required data are unknown.
- FR-MATH-010 MUST: Produce identical results for identical ordered inputs and configuration.

### Risk and decision
- FR-RISK-001 MUST: Enforce configured maximum capital and per-asset inventory exposure.
- FR-RISK-002 MUST: Prevent overlapping accepted candidates from reserving the same paper capital.
- FR-RISK-003 MUST: Bound market-data age and cross-market timestamp skew using explicit configuration.
- FR-RISK-004 MUST: Reject candidates whose any leg fails liquidity, minimum, fee, precision or risk checks.
- FR-RISK-005 MUST: Return ACCEPT, REJECT or HOLD with machine-readable reason codes and human-readable explanations.
- FR-RISK-006 MUST: Rank accepted candidates using deterministic configured criteria.
- FR-RISK-007 MUST: Prevent duplicate concurrent execution of the same cycle/opportunity instance and prevent double reservation of capital.
- FR-RISK-008 MUST: Permit a completed cycle to be evaluated and entered again when the same route and profitability characteristics recur, provided a fresh market snapshot, all admission checks, capital availability and risk limits pass.
- FR-RISK-009 MUST: Not treat a historical completed opportunity or a scanner deduplication cooldown as a permanent ban on re-entry. Cooldowns, if configured, must be explicit, finite and strategy-scoped.

### Paper execution and portfolio
- FR-PAPER-001 MUST: Simulate fills locally without sending exchange orders.
- FR-PAPER-002 MUST: Support full fill, partial fill, no fill, rejected leg and delayed leg outcomes.
- FR-PAPER-003 MUST: Track cycle state, leg state, reservations, balances and residual inventory.
- FR-PAPER-004 MUST: Never mark a cycle complete until every required leg has reached its defined completion condition.
- FR-PAPER-005 MUST: Preserve incomplete-cycle exposure and prevent it from being hidden in aggregate profit.
- FR-PAPER-006 MUST: Make the fill model and assumptions explicit and versioned.

### Archive, replay and audit
- FR-ARC-001 MUST: Persist versioned normalized market events and decision records.
- FR-ARC-002 MUST: Record run ID, software version, config hash, event timestamps and schema version.
- FR-ARC-003 MUST: Detect malformed or incompatible archive records during replay.
- FR-ARC-004 MUST: Replay recorded inputs deterministically without network access.
- FR-ARC-005 MUST: Preserve rejection reasons, paper fills, fees and residual positions for audit.

### Safety and interface
- FR-SAFE-001 MUST: Initial release must contain no callable exchange write methods in the active runtime path.
- FR-SAFE-002 MUST: Initial release must not require API keys or private-account credentials.
- FR-SAFE-003 MUST: Never log credentials or secrets.
- FR-UI-001 COULD: Provide a read-only dashboard after runtime and event contracts stabilize.
- FR-UI-002 MUST: Any initial dashboard/API must not expose trading or exchange-write actions.

## 5. Non-functional requirements
- NFR-DET-001: Deterministic calculations and replay for fixed ordered input events and configuration.
- NFR-MONEY-001: Decimal-only financial arithmetic; explicit rounding rules per market.
- NFR-REL-001: Fail closed on stale, malformed, incomplete or desynchronized market data.
- NFR-REL-002: Bounded retries, queues, memory growth and resource use.
- NFR-REL-003: Graceful shutdown must stop new paper admissions and persist recoverable state.
- NFR-SEC-001: No secrets in repository, logs, test fixtures or market archives.
- NFR-SEC-002: Least-privilege design; public endpoints only in initial release.
- NFR-TEST-001: Unit tests for each calculation and state transition.
- NFR-TEST-002: Contract tests using captured/sanitized Nobitex responses.
- NFR-TEST-003: Integration tests for success, stale data, disconnect, resync, partial fill, rejection and restart.
- NFR-OBS-001: Every decision must be traceable to input books, config version and reason codes.
- NFR-MAINT-001: Exchange-specific behavior must be isolated behind an adapter interface.
- NFR-PERF-001: Performance targets must be set only after representative workload measurement; no unsubstantiated latency promise.

## 6. Initial acceptance test matrix
| Test ID | Scenario | Expected result |
|---|---|---|
| AT-001 | Valid REST snapshot | Parsed Decimal book with provenance |
| AT-002 | Malformed or crossed book | INVALID; no candidate accepted |
| AT-003 | Stale book | HOLD/REJECT with stale reason |
| AT-004 | WebSocket disconnect | Book invalidated; reconnect and REST resync required |
| AT-005 | Unknown fee | No ACCEPT decision |
| AT-006 | Insufficient depth | Candidate rejected or resized and fully recalculated |
| AT-007 | Minimum/precision violation on any leg | Candidate rejected |
| AT-008 | Profitable theoretical cycle but negative net after fees | REJECT |
| AT-009 | Two candidates compete for same capital | Deterministic allocation; no double reservation |
| AT-010 | Partial fill on second/third leg | Incomplete cycle and residual inventory recorded |
| AT-011 | Archive replay | Same decision output for same input/config |
| AT-012 | Runtime shutdown | No new admissions; state safely persisted |
| AT-013 | Attempt to invoke exchange write/private endpoint | Capability absent from initial runtime |
| AT-014 | Configuration omits critical fee/capital/risk field | Startup or candidate admission fails closed |
| AT-015 | Candidate cycle has 6 or more legs | Rejected by cycle-length limit |
| AT-016 | Same route reappears after prior cycle completed, with fresh valid books and available capital | New independent evaluation; may be accepted again |
| AT-017 | Same opportunity instance is emitted concurrently twice | Only one capital reservation / paper execution admitted |
| AT-018 | Prior cycle is incomplete and still has residual exposure | No blind duplicate re-entry; exposure is reconciled and risk checked first |

## 7. Traceability
System Mapping defines actors, inputs, outputs and failure paths. Research Register supplies exchange-contract evidence. Exploration Decisions records design alternatives. Evaluation defines feasibility and risk gates. This specification turns those findings into testable requirements. Each requirement must map to implementation modules and one or more tests before release.

## 8. Open parameters requiring operator approval
- Initial configured market universe.
- Initial paper capital and asset allocation.
- Fee schedule source, fee tier and fee currency assumptions.
- Maximum cycle length is fixed at five legs; whether 3-, 4- and 5-leg cycles are enabled simultaneously or phased by validation.
- Maximum order-book age and cross-market timestamp skew.
- Slippage/latency stress assumptions.
- Paper fill model and archive retention.
- Supported runtime OS and deployment environment.

No numerical value above is implicitly approved by this draft. Missing critical values must remain unset and block acceptance.

## 9. Stage 5 status
**IMPLEMENTED BUT NOT VALIDATED.** A testable draft requirements baseline exists. Operator approval, parameter decisions, and traceability to implementation/tests are pending.
