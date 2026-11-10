# LUNA — Multi-Exchange Connectivity & Market-Data Transport

Deterministic, read-only connectivity and market-data ingestion for **Nobitex, Bitpin, and Ramzinex**.

## Product boundary
- Scope includes two independent read-only data access paths: unauthenticated Public and authenticated API-Key paths, plus ingestion, normalization, synchronization, delivery, storage, observability, diagnosis, and recovery.
- Authenticated access is limited to explicitly verified read-only data endpoints and granted scopes. No order placement/cancellation, deposits, withdrawals, or trading execution.
- No strategy, arbitrage decision engine, or profitability claims are part of this connectivity workstream.
- Monetary values remain decimal strings at transport boundaries and use Decimal in normalized calculations.
- Unknown endpoint semantics, units, symbols, timestamps, sequence behavior, or protocol features must remain explicitly unknown and block trusted publication; never guess.

## Architecture
1. Venue-specific REST and WebSocket adapters.
2. Canonical immutable event models with venue, native symbol, canonical market identity, exchange timestamp, receive timestamp, source, sequence/offset, and schema version.
3. Schema and semantic validation.
4. Snapshot/stream reconciliation and sequence-aware integrity monitoring.
5. Bounded ingestion queues, explicit backpressure, deduplication, and ordered delivery guarantees.
6. Append-only event archive and deterministic replay.
7. Connection health, structured diagnostics, metrics, alerts, and recovery runbooks.

See [Connectivity Architecture](docs/CONNECTIVITY_ARCHITECTURE.md), [Implementation Roadmap](docs/IMPLEMENTATION_ROADMAP.md), and venue status documents.

## Venue evidence baseline
- **Nobitex:** public REST order-book endpoint and public Centrifugo channel are documented. A prior short GitHub Actions run validated one BTCIRT REST/WS sample; it is not a soak or recovery certification.
- **Bitpin:** official SDK specification describes public markets, tickers, order-book, matches endpoints and public Centrifugo channels. Existing adapters retain raw payloads pending live schema verification and reconciliation tests.
- **Ramzinex:** current repository evidence lists community-sourced public REST endpoint candidates. Official contract confirmation and live schema evidence are still required. Do not assume WebSocket support.

## Validation
Offline fixtures and mocked transport tests are useful but do not prove live compatibility. Each venue must pass documented discovery, live handshake, semantic validation, deliberate disconnect/recovery, snapshot reconciliation, bounded-load, and archive/replay gates before its feed is marked trusted.

## Development
Work on the dedicated connectivity branch:
`test/nobitex-live-connectivity`

Do not merge to the default branch without explicit approval.
