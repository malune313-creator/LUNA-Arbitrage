# LUNA Connectivity — Technology Evaluation

Status: decision record draft; no production benchmark has yet been run.
Decision rule: choose the smallest reliable dependency set that meets measured throughput, latency, protocol and operational requirements. Do not treat vendor popularity as benchmark evidence.

## Async runtime

| Option | Advantages | Costs / risks | Current decision |
|---|---|---|---|
| Python asyncio | Standard library, structured task orchestration, broad ecosystem | Requires disciplined cancellation and task isolation | Selected |
| AnyIO | Portable asyncio/Trio abstraction, strong test utilities | Adds abstraction/dependency; no current Trio requirement | Evaluate only if portability is needed |
| Trio | Strong structured concurrency model | Smaller compatibility surface for exchange SDKs | Not selected for current package |

## HTTP transport

| Option | Advantages | Costs / risks | Current decision |
|---|---|---|---|
| HTTPX AsyncClient | Async/sync APIs, explicit timeouts, pooling, testable interface | HTTP/2 and performance must be benchmarked for our workload | Selected for first implementation |
| aiohttp | Mature async client/server, high concurrency | Different API and lifecycle; another candidate to benchmark | Benchmark alternative |
| requests | Simple, mature | Blocking I/O; unsuitable for many concurrent feeds without thread pools | Not selected |
| urllib | Standard library | Low-level ergonomics, less convenient async support | Not selected |

HTTPX transport policy: TLS verification on, explicit timeout and connection limits, redirects disabled, GET-only allowlist, no automatic retries. Retry/failover is owned by the route supervisor so it can honor exchange-specific limits and record decisions.

## WebSocket protocols

| Option | Advantages | Costs / risks | Current decision |
|---|---|---|---|
| websockets | Small focused RFC 6455 client; suitable for raw WS/Centrifugo-compatible transport | Does not implement Socket.IO semantics | Candidate for Nobitex, Bitpin and Tabdeal after contract tests |
| python-socketio AsyncClient | Implements Socket.IO events/transports | More protocol complexity and dependency; must match server version | Required candidate for Wallex Socket.IO only |
| aiohttp WS client | Shares aiohttp session/pooling ecosystem | Ties WS transport choice to HTTP client | Benchmark alternative |
| Exchange SDKs | May encode undocumented details | Version drift, broad surface area, license and security review | Inspect as reference; do not add blindly |

A generic WebSocket connection is not a substitute for Socket.IO. Protocol mismatch must be treated as a contract failure, not worked around.

## Storage and event archive

| Option | Advantages | Costs / risks | Current decision |
|---|---|---|---|
| JSONL append-only archive | Human-readable, simple replay and fixture generation | Indexing/queries and concurrent writes require care | Initial local evidence/archive candidate |
| SQLite | Zero service operations, transactions, useful for a single collector | Write concurrency and large-scale retention limits | Initial local metadata/state candidate |
| PostgreSQL | Durable multi-process storage, indexes, partitioning and queries | Operational service, backups and migrations | Production candidate after throughput and query requirements |
| Redis | Fast ephemeral coordination/cache/pub-sub | Not a source of truth; operational complexity | Defer until measured multi-process fan-out need |

Raw and normalized records should be separable. Preserve payload hash and route provenance even if raw payload retention is configured off.

## Gateway and observability

| Option | Advantages | Costs / risks | Current decision |
|---|---|---|---|
| FastAPI | Typed HTTP gateway, OpenAPI and health endpoints | Not needed inside acquisition core | Defer until gateway contract stabilizes |
| Prometheus | Pull-based metrics and alert rules | Cardinality discipline required | Adopt for deployed collector metrics |
| Grafana | Operational dashboards | Visualization only; requires metrics backend | Adopt with Prometheus when deployment exists |
| OpenTelemetry | Traces across async tasks and transports | More instrumentation complexity | Evaluate after baseline metrics |
| Docker | Reproducible deployment and isolation | Image build, patching and runtime operations | Add after clean install and graceful shutdown are stable |

## Required benchmark plan

No benchmark result is claimed in this decision record. Before production selection is finalized, benchmark HTTPX vs aiohttp and websockets vs aiohttp WS under identical fixtures and network conditions.

Measure:
- request/handshake latency p50/p95/p99;
- messages per second and CPU/memory under 1, 10, 50, 100 and 250 subscriptions where exchange limits permit;
- reconnect time and recovery time after network interruption;
- parser throughput and allocation rate;
- queue depth, dropped messages and event-loop lag;
- steady-state resource use over a minimum 60-minute soak.

Do not stress public exchange services. Use local mock servers or captured/replayed fixtures for load testing; live checks must remain low-rate and within documented limits.

## License and supply-chain gates

For every runtime dependency, record package version, license identifier, source repository, release cadence and known vulnerabilities. Pin compatible version ranges, generate a lockfile/SBOM for deployment, and run dependency vulnerability scanning in CI. Community exchange connectors remain research references unless their code, tests, license and transitive dependencies pass review.
