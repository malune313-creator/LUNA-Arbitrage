# LUNA Connectivity — Master Engineering Specification

Version: 0.1.0-draft
Status: Engineering baseline; route contracts require adapter-level verification.

## Mission and non-goals

Build a deterministic, public, read-only connectivity subsystem for Nobitex, Wallex, Bitpin, Tabdeal and Ramzinex. It acquires market metadata, tickers, order books, trades, OHLCV and other explicitly documented public market data; preserves provenance; validates and normalizes records; and exposes them through a unified gateway.

Explicitly excluded: account/private APIs, credentials, order placement/amendment/cancellation, deposits, withdrawals, trading, and attempts to evade access controls, geo-restrictions, CAPTCHA or rate limits.

## P1/P2/P3 contract

Priorities are defined per venue AND data capability, not globally. An order-book stream and an order-book snapshot are different capabilities: a REST snapshot can restore a canonical book, but it cannot be represented as a continuous delta stream.

- P1 is attempted first.
- P2 is eligible only after P1 is unavailable, times out, is rate-limited (after honoring Retry-After), or produces a rejected/stale record.
- P3 is eligible only after P2 fails.
- A route is enabled only after its method, host, path/channel, payload schema, timestamps/sequence semantics, rate limits and provenance have been reviewed and fixture-tested.
- A route's priority is stable configuration; health controls eligibility, not priority.
- A failure in one venue cannot cancel, pause or mutate another venue's supervisor.
- Every failover is audited with cause, old/new route, timestamps and validation result.
- The system probes P1 while on fallback. It returns to P1 only after a configurable number/duration of successful health probes AND a fresh snapshot/delta reconciliation.
- If all routes fail, publish UNAVAILABLE for that venue/capability. Never substitute another exchange.

## Failure taxonomy and handling

| Failure | Action |
|---|---|
| DNS resolution failure | Mark route unhealthy; bounded retry; advance to next route |
| TCP connect / TLS handshake / certificate failure | Fail closed; do not disable certificate verification; advance route |
| Connect/read timeout | Close session/stream; mark suspect; advance after threshold |
| HTTP 429 | Parse Retry-After; pause that route until permitted; use next documented route if available; never rotate IPs |
| HTTP 401/403 | Do not retry aggressively or attempt bypass; mark route blocked/needs operator review |
| HTTP 5xx | Bounded exponential backoff with jitter; advance route after threshold |
| Invalid JSON/schema/market identity | Reject payload; record parser failure; advance route |
| Stale timestamp / sequence gap / checksum mismatch | Invalidate book; request a new snapshot and rebuild before accepting |
| WebSocket close / heartbeat loss | Mark stream down; reconnect with bounded backoff; use REST snapshot polling as degraded mode if available |
| All routes exhausted | Venue capability becomes UNAVAILABLE; alert and continue other venue supervisors |

## Data model and provenance

Every canonical event must include:
- venue ID and native market symbol;
- base/quote asset IDs and quote unit (IRR vs IRT/Toman must never be implicit);
- capability and event type;
- route ID, transport, host and endpoint/channel identifier;
- source timestamp (when supplied), receive timestamp (UTC), and monotonic receive measurement;
- sequence/update ID and previous sequence where supplied;
- schema/parser version;
- raw payload hash and optional raw archive reference;
- validation state and explicit rejection reason;
- normalized Decimal price/quantity values.

Never convert JSON floating-point values to Decimal after precision has already been lost. Parse numeric strings or integer representations; reject unsafe float fields for financial quantities.

## Order-book synchronization

1. Connect and subscribe to the documented stream.
2. Obtain a fresh REST snapshot when required by the venue's protocol.
3. Apply deltas only according to documented sequence/update rules.
4. Reject gaps, duplicates where disallowed, crossed/locked books, invalid sorting and non-positive levels.
5. On reconnect, sequence gap, checksum mismatch or route switch: discard the local book and rebuild from a new snapshot; do not stitch incompatible sequence domains.
6. When operating in REST polling fallback, label the book as snapshot/polled and expose its sampling interval and freshness. Never claim delta-stream continuity.

## Reliability measurement

The target "90% valid P1 first-attempt success" is a per-venue, per-capability SLO target, not a current fact. Compute:
- valid first-attempt P1 responses / total eligible P1 attempts;
- separately for each venue and capability (orderbook, ticker, trades, candles, metadata);
- report sample count, time window, excluded maintenance windows and confidence interval;
- also track stale-response ratio, schema rejection ratio, latency p50/p95/p99, route switch count, recovery time and all-routes-down duration.

Do not declare the target met without a minimum sample threshold and representative observation period agreed in release criteria.

## Independent process topology

Each venue/capability supervisor owns its route state, retry budget, circuit breakers, WebSocket tasks and health metrics. Use structured asyncio task groups with per-venue cancellation boundaries. One venue's exception must be contained and surfaced, not propagated into sibling supervisors.

## Technology decision baseline

- Python 3.12+: selected for current package baseline; retain async-first interfaces.
- asyncio: selected for concurrent venue supervisors and bounded task lifecycle.
- HTTPX AsyncClient: candidate/selected REST transport; redirects disabled, explicit timeouts, TLS verification enabled, connection limits and GET-only policy.
- websockets: evaluate as a small protocol client; use python-socketio only where a venue requires Socket.IO and the official protocol contract is verified.
- FastAPI: defer until a stable unified gateway contract exists; not required in the collector core.
- Redis: defer; use only if measured multi-process fan-out/cache coordination requires it.
- PostgreSQL: evaluate for queryable long-term normalized events; begin with append-only JSONL/SQLite for local reproducibility if throughput requirements allow.
- Prometheus: expose metrics once metric names/cardinality are specified; Grafana is a visualization layer, not a runtime dependency.
- Docker: add after local install, config and graceful shutdown are reproducible.

No technology is adopted solely because it appears in the prompt. Benchmarks and operational need govern deferred choices.

## Security and compliance

- Public HTTPS/WSS only, certificate validation on, no insecure TLS override.
- GET-only REST transport and public market-data channels only.
- Host/path/channel allowlists; redirects disabled to prevent allowlist escape.
- No secrets, private endpoints, cookies, account identifiers or user data.
- Honor documented limits and Retry-After; no proxy/IP rotation or alternate route intended to evade a block.
- Keep raw payloads bounded and redact unexpected sensitive fields before logs.
- Dependency license and vulnerability inventory is mandatory before release.

## Release gates

- Verified route registry for each enabled capability.
- Fixture-backed parser and contract tests per enabled route.
- Same-venue/same-market failover and independent venue supervisors tested.
- P1 recovery/failback with snapshot reconciliation tested.
- DNS/TLS/timeout/429/5xx/schema/stale/sequence fault injection passes.
- CI green on supported Python versions.
- Read-only live smoke/soak tests use conservative rate limits and documented authorization.
- Measured P1 SLO, latency, stale ratio, failover and recovery evidence.
- No trading/private-account capability.
