# LUNA MDI — Market Data Intelligence Architecture

Status: Architecture proposal / design baseline  
Branch: feature/luna-multi-exchange-connectivity  
Scope: Public, read-only market data. This document defines the target architecture; it does not claim implementation or live exchange certification is complete.

## 1. Mission and boundary

LUNA MDI is the single governed market-data layer between external providers and every downstream LUNA engine. It acquires, preserves, validates, synchronizes, normalizes, correlates and serves market data with explicit provenance and quality state.

MDI may describe market conditions; it must not make trading decisions. It must not create, amend or cancel orders, withdraw assets, access private account data, choose leverage, or issue trade instructions. Deterministic downstream engines remain responsible for their own calculations and decisions.

No downstream strategy or analytics engine may connect directly to exchange APIs. All external market data must pass through MDI contracts and quality gates.

## 2. Architectural principles

1. Source truth is preserved: raw exchange payloads are immutable evidence; normalization never overwrites them.
2. Provenance travels with every datum: exchange, market, endpoint, protocol, path priority, receive time, source time (if supplied), sequence, schema version and validation state.
3. Validity before availability: stale, malformed, sequence-broken or ambiguous data is not silently served as valid.
4. Per-exchange fault isolation: each exchange has independent connection controllers, retry budgets, circuit breakers and health state.
5. Capability-aware fallback: a fallback can serve only the data types and semantics it actually supports.
6. Deterministic behavior: rules, thresholds and state transitions are configured, versioned, testable and reproducible.
7. No hidden bypass: only documented/authorized endpoints and permitted network routes; never evade 403, geo-policy, authentication, CAPTCHA or rate limits.
8. Degradation is explicit: consumers receive quality/degradation metadata rather than an apparently complete but compromised dataset.
9. No cross-exchange substitution: one venue's book is never used as another venue's book.
10. Backpressure is visible: queues are bounded; critical book deltas are never silently discarded.

## 3. Logical architecture

    EXTERNAL PUBLIC DATA SOURCES
    Nobitex | Wallex | Bitpin | Tabdeal | Ramzinex
                       |
    CONNECTIVITY CONTROL PLANE
    Exchange Registry | Path Catalog | P1/P2/P3
    Health Probes | Circuit Breakers | Controlled Failback
                       |
    ACQUISITION DATA PLANE
    REST / WebSocket / Socket.IO Adapters
    Rate Budgets | Reconnect | Snapshot/Stream Resync
                       |
    RAW EVIDENCE
    Immutable payloads | timestamps | source/path | schema/version
                       |
    DATA QUALITY GATE
    Schema | Freshness | Sequence | Duplicates | Numeric validity
                       |
    NORMALIZATION & SYNCHRONIZATION
    Decimal-safe canonical events | clock domains | symbol mapping
                       |
    DATA FUSION & CONTEXT
    Cross-venue comparison | spreads | liquidity | divergence
    Source agreement | coverage | confidence/limitations
                       |
    MDI OUTPUT CONTRACT
    Raw Evidence | Validated Data | Market Context
                       |
    LUNA ANALYTICS / QUANT ENGINES

Observability, security, configuration/versioning and audit are transversal services across all components.

## 4. Component responsibilities

### 4.1 Exchange Registry
Stores immutable, versioned configuration for each venue: exchange identifier, official documentation references, supported markets, symbol mapping, data capabilities, documented hosts, protocol settings, rate-limit policy and legal/operational restrictions.

### 4.2 Path Catalog
Defines ordered P1/P2/P3 candidates per exchange and per data capability. Each path record includes endpoint, protocol, host, API version, capability, evidence status, rate budget, expected heartbeat, freshness objective, known shared dependencies and confidence.

A path is not considered infrastructure-independent merely because its URL or protocol differs. Record DNS, CDN, hosting, origin and upstream relationships as known, unknown or empirically observed.

### 4.3 Connectivity Controller
One isolated state machine per exchange and capability. It selects P1 first, promotes to P2 only after classified P1 failure, and promotes to P3 only after P2 failure. It uses bounded retries, exponential backoff with jitter, retry budgets, cooldown and circuit breakers. A recovered P1 must pass consecutive probes and a stability window before controlled failback. No exchange controller may mutate another exchange's state.

### 4.4 Exchange Adapters
Translate venue-specific REST, WebSocket or Socket.IO protocols into internal transport events. Adapters own protocol details: heartbeat, subscription, reconnect, compression, sequence parsing, payload schema and error mapping. They do not decide whether data is globally valid.

### 4.5 Snapshot/Stream Resynchronizer
For order books, obtains a fresh REST snapshot and applies stream deltas only according to the exchange's documented sequence/offset rules. It detects sequence gaps, duplicates and out-of-order updates. If continuity cannot be proven, the book enters INVALID/REBUILDING and is withheld as valid until rebuilt.

A REST snapshot may be exposed as a snapshot with its own timestamp and quality state; it must not be represented as a continuous delta stream.

### 4.6 Raw Evidence Store
Persists source payloads and acquisition metadata before transformation. Retention, encryption, access controls and storage technology are deployment decisions to be specified separately. Raw evidence is append-only from the application's perspective.

### 4.7 Data Quality Gate
Checks schema compatibility, required fields, numeric bounds, timestamp plausibility, freshness, market identity, sequence continuity, duplicate events and source status. Every check produces a machine-readable result and reason code.

### 4.8 Normalizer
Maps venue-specific payloads to canonical typed events. Use decimal-safe numeric representation (never binary float for prices/quantities in canonical financial values), preserve native units and quote asset, and retain original venue symbol alongside canonical market identity. Unknown fields are preserved in raw evidence, not silently guessed.

### 4.9 Synchronization Engine
Maintains event-time and receive-time separately, measures clock skew where possible, and aligns observations within configured windows. It must not manufacture simultaneity. If source timestamps are absent or incomparable, mark synchronization quality as limited.

### 4.10 Data Fusion Engine
Compares independently validated venue observations for the same canonical asset/quote and time window. It can calculate descriptive context such as cross-venue price dispersion, indicative spread, depth/liquidity differences, source agreement and outlier flags. It must retain per-venue observations and must not collapse disagreements into an unsupported single “true price”.

### 4.11 Market Context Engine
Produces a descriptive state of the observed market: coverage, freshness, venue agreement/disagreement, liquidity distribution, volatility context (only if defined by deterministic calculations), and known data-quality limitations. It does not issue BUY/SELL/NO-TRADE or position sizing decisions.

### 4.12 MDI Output Gateway
Publishes versioned contracts to downstream consumers. Consumers can request raw evidence, validated market data or market context. Every response includes provenance, quality, freshness, degradation and schema version.

## 5. Three output layers

| Output | Meaning | Consumer rule |
|---|---|---|
| Raw Data Intelligence | Original payloads plus acquisition metadata | Audit, replay, adapter diagnosis; never assume validated |
| Validated Market Data | Canonical events that passed applicable quality checks | Quantitative engines may consume subject to quality policy |
| Market Intelligence Context | Deterministic cross-source relationships and descriptive market state | Analytical context only; not a trading signal |

## 6. Canonical event envelope

The following is a conceptual contract; exact language/schema (Pydantic, JSON Schema, Protobuf or equivalent) is selected during implementation.

    {
      "schema_version": "1.0.0",
      "event_id": "stable-or-deterministic-id",
      "event_type": "orderbook_snapshot",
      "exchange": "bitpin",
      "native_symbol": "BTC_IRT",
      "canonical_market": "BTC/IRT",
      "base_asset": "BTC",
      "quote_asset": "IRT",
      "source": {
        "path_id": "bitpin.spot.orderbook.p1",
        "priority": "P1",
        "protocol": "websocket",
        "endpoint_id": "official_ws_v1",
        "documentation_ref": "https://github.com/bitpin-dev/bitpin-sdk"
      },
      "time": {
        "source_time": null,
        "received_at": "RFC3339 timestamp",
        "sequence": null
      },
      "quality": {
        "state": "VALID",
        "freshness_ms": 0,
        "sequence_integrity": "NOT_APPLICABLE",
        "degradation": [],
        "validation_profile": "orderbook.v1"
      },
      "payload": {}
    }

The example is illustrative, not an exchange-specific wire format. Production schemas must define required/optional fields, units, precision, null semantics, event identity and compatibility rules.

## 7. State models

### 7.1 Path state
- DISABLED: not eligible under configuration/policy.
- READY: configured and eligible, not currently selected.
- CONNECTING: connection attempt in progress.
- HEALTHY: connection and required data checks pass.
- DEGRADED: connected but latency/freshness/coverage is outside target.
- OPEN: circuit breaker is open after retry budget exhaustion.
- COOLDOWN: waiting before a permitted retry.
- POLICY_BLOCKED: access denied by policy/auth/region; do not bypass.
- UNSUPPORTED: capability is not supported by this path.

### 7.2 Data quality state
- VALID: all mandatory checks pass.
- DEGRADED: usable only under an explicitly documented reduced-quality policy.
- STALE: freshness threshold exceeded.
- INVALID: schema, identity, numeric or sequence integrity failure.
- REBUILDING: order book or stream state is being reconstructed.
- UNAVAILABLE: no eligible valid source.

### 7.3 Failover rule
A path failure is classified before transition. A transient timeout may consume a bounded retry budget; 429 triggers a cooldown honoring Retry-After; 401/403 becomes an authentication/policy state; invalid symbol/request is a configuration/data error and is not retried as a network outage. Promotion is per exchange and capability, not global.

## 8. Fusion and conflict detection

Fusion is descriptive and evidence-preserving. For a canonical market and synchronization window:
1. Select only observations whose market identity is verified.
2. Exclude INVALID/STALE observations from validated comparisons; retain them in raw/audit output.
3. Record observation timestamps and maximum inter-source time skew.
4. Calculate cross-venue price dispersion only across comparable quote units.
5. Compare best bid/ask and depth only where definitions, aggregation levels and units match.
6. Flag outliers using configured deterministic rules; never silently delete them.
7. Report source count, eligible source count, excluded source reasons and quality coverage.
8. Preserve all venue-specific books and trades independently.

No average or median is automatically designated as executable or authoritative market price. A derived aggregate must be labelled as an estimate with method, input set and timestamp window.

## 9. Reliability, observability and SLO candidates

Instrument at minimum:
- connection attempts and valid-session success by exchange/path/capability;
- P1 first-attempt valid-session success ratio;
- P1 usage share during healthy operation;
- failover count, failback count, time-to-detect and recovery time;
- DNS/TCP/TLS/HTTP/WS latency distributions;
- stream heartbeat age, reconnects, sequence gaps and rebuild duration;
- event freshness, schema failures, duplicate/out-of-order counts;
- queue depth, backpressure, dropped non-critical events (must be explicit);
- fusion coverage, inter-source skew and disagreement.

The 90% P1 objective is an empirical target, never a guarantee. Publish numerator, denominator, sample size, observation window and confidence interval per exchange/path/capability and deployment location. Do not combine all venues into one misleading score.

SLO thresholds are not fixed in this architecture document. They must be measured from permitted baseline observations and approved before production.

## 10. Security and operational policy

- Public/read-only market data only.
- Store no exchange credentials unless a separately approved requirement exists; this scope does not need private credentials.
- Use TLS certificate verification; no TLS impersonation or fingerprint spoofing.
- No proxy/IP rotation or alternate egress to evade geo restrictions, rate limits or blocks.
- Respect published rate limits, Retry-After, terms and regional restrictions.
- Bound response sizes, queue sizes, concurrency, retry counts and memory usage.
- Keep secrets out of logs; sanitize payloads and errors.
- Pin dependencies, review licenses, scan vulnerabilities and produce an SBOM before release.
- Separate live-network tests from offline tests; live tests must be explicitly enabled and conservative.

## 11. Testing strategy and release gates

### Unit tests
Path state transitions, error classification, retry budgets, Decimal conversion, schema validation, market mapping, freshness, sequence handling, deterministic fusion calculations.

### Contract tests
Recorded sanitized fixtures for each exchange adapter; documented endpoint/field semantics; schema compatibility and malformed payload cases.

### Simulation tests
Fault injection for DNS failure, timeout, TLS error, HTTP 429/5xx, policy 403, WebSocket close, heartbeat timeout, stale data, sequence gap, duplicate/out-of-order deltas, slow consumer and queue saturation.

### Integration tests
Mocked transport by default. Explicit opt-in live smoke tests only against documented public endpoints within conservative rate limits.

### Acceptance gates
1. Existing Nobitex-only tests remain unchanged and pass.
2. Each exchange adapter has documented capabilities and fixture-backed tests.
3. No P1/P2/P3 route is labelled independent without evidence.
4. Order-book resync passes sequence-gap and reconnect tests.
5. Cross-exchange data is never substituted for venue-native books.
6. Policy blocks and rate limits are handled without bypass.
7. Deterministic replay yields identical normalized/fusion outputs for the same fixtures and configuration.
8. Metrics expose P1 ratios with correct denominators.
9. Documentation, configuration and implementation versions agree.
10. Release is blocked while critical security, data-integrity or license issues remain open.

## 12. Delivery sequence

- MDI-0 — Baseline and contracts: inspect repository, reconcile existing plan/test-count discrepancy, define package boundaries and canonical schemas.
- MDI-1 — Core framework: registry, typed models, path state machine, error taxonomy, metrics interfaces and mock transport.
- MDI-2 — First adapter: implement one exchange (Nobitex is the initial candidate) with fixtures, documented heartbeat and order-book resynchronization.
- MDI-3 — Remaining adapters: add Wallex, Bitpin, Tabdeal and Ramzinex only after official capability evidence is complete.
- MDI-4 — Quality and synchronization: freshness, sequence, market mapping, event-time/receive-time and deterministic replay.
- MDI-5 — Fusion/context: cross-venue descriptive comparisons with explicit exclusions and uncertainty.
- MDI-6 — Hardening: fault injection, load/backpressure, security, SBOM, operational dashboards and release runbooks.

Each increment must be separately tested and committed on the feature branch. Do not merge into main or connect to live trading until the relevant acceptance gates are met and reviewed.

## 13. Open decisions

The following are deliberately not guessed:
- implementation language/runtime and compatibility constraints after full repository inspection;
- event bus and persistence technology;
- deployment region and approved egress locations;
- per-data-type freshness thresholds and SLOs;
- raw-data retention and privacy/security policy;
- exact canonical market identity and quote-unit mapping;
- whether historical, derivatives, funding, dominance and macroeconomic feeds belong in a later MDI extension.

These decisions require repository evidence, official provider documentation, operational measurements or explicit project-owner approval.
