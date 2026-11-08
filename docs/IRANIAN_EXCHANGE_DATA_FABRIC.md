# LUNA — Iranian Exchange Data Fabric
Version: 0.1.0  
Status: **DESIGN SPECIFICATION — NOT IMPLEMENTED OR LIVE-VALIDATED**  
Scope: Public, read-only spot-market data from five Iranian exchanges.

## 1. Decision and scope

The first five venues targeted for the Iranian market-data fabric are:

1. Nobitex
2. Wallex
3. Bitpin
4. Tabdeal
5. Ramzinex

This is an **engineering-priority shortlist based on documented public market-data access and integration feasibility**, not a verified ranking by trading volume, liquidity, market share, or current uptime. Those rankings require a separately collected and time-bounded dataset.

The fabric is a data-acquisition subsystem for LUNA. It is not a cross-exchange trading engine and it must never submit, amend, cancel, or withdraw orders.

### Hard safety boundary

- Public market-data endpoints only.
- No API keys, bearer tokens, account credentials, balances, orders, deposits, withdrawals, or private account endpoints.
- REST client permits only explicitly allowlisted GET routes.
- WebSocket client permits only public market channels and subscription messages.
- No arbitrary URL, redirect, proxy, or hostname supplied by exchange payloads.
- HTTPS/WSS certificate verification remains enabled.
- Exchange-specific adapters are isolated; one adapter cannot call another venue's host.
- All exchange hosts and paths are configuration-controlled and reviewed.
- Any endpoint whose public/read-only nature is unclear is disabled until verified from official documentation or a controlled contract test.

## 2. Venue adapter matrix

| Venue | Primary live path | Snapshot / recovery path | Public data scope | Important qualification |
|---|---|---|---|---|
| Nobitex | Public WebSocket order-book channels | REST GET /v3/orderbook/{SYMBOL} and market catalogue/statistics | Markets, order book, ticker/statistics; public trades where documented | Official docs and API announcements have shown WebSocket host changes. Keep WS URL configurable and verify handshake/channel behaviour before enabling. |
| Wallex | Socket.IO public depth/trade channels | REST GET /v1/depth?symbol=... and public market catalogue | Market metadata, depth, public trades, market stats | Socket.IO protocol/version and channel payloads must be pinned and contract-tested. |
| Bitpin | Public Centrifugo WebSocket | Public REST market endpoints, including order book and market metadata | Markets, order book, matches/trades, tickers/candles where supported | Official SDK specification documents api.bitpin.org and paired WS domain, plus .ir and .market alternatives. Alternative domains are failover candidates, not independent market sources. |
| Tabdeal | REST first; public spot WebSocket only after spot channel verification | Public/read-only REST market info and depth endpoints | Spot market metadata and depth; other feeds only after verification | Official Python SDK exists. Do not infer spot stream support from futures/margin WebSocket examples. Confirm exact spot endpoints and rate limits from current docs before enabling. |
| Ramzinex | Public REST polling | Separate public pair list / all-orderbooks / per-pair orderbook endpoints | Pairs, prices, currencies, order books | Public endpoint evidence is currently available through community integration material referencing the public API/Postman collection. Treat as provisional until matched against current official documentation. No WS path is assumed. |

### Evidence references

- Nobitex official API documentation repository: https://github.com/nobitex/docs-api
- Nobitex public order-book endpoint and documented no-token access: https://github.com/nobitex/docs-api/blob/master/source/includes/_market_data.md
- Nobitex WebSocket documentation: https://github.com/nobitex/docs-api/blob/master/source/includes/_websocket.md
- Wallex API reference: https://api-docs.wallex.ir/
- Wallex developer documentation: https://developers.wallex.ir/
- Bitpin official SDK and API specification: https://github.com/bitpin-dev/bitpin-sdk
- Bitpin API specification: https://github.com/bitpin-dev/bitpin-sdk/blob/main/spec/bitpin.yaml
- Tabdeal official Python SDK and documentation link: https://github.com/Tabdeal-Exchange/tabdeal-python
- Tabdeal documentation: https://docs.tabdeal.org
- Ramzinex public API paths currently identified in community integration material: https://github.com/dwin-gharibi/ramzinex-mcp

The evidence above establishes candidate integration surfaces, not live endpoint availability, SLA, rate-limit entitlement, or legal permission for every deployment. Each adapter remains disabled until its endpoint contract has been verified.

## 3. Multi-path acquisition design

Each venue gets an independent adapter and an independent health state. The fabric uses the following paths, in order of preference:

### Path A — WebSocket stream

Use the venue's documented public market stream for low-latency updates.

- Start with a REST snapshot where the exchange protocol requires it.
- Subscribe only to public order-book / ticker / trade channels.
- Validate message schema, venue timestamp, receive timestamp, symbol, sequence/update ID (when supplied), and channel identity.
- Apply deltas only when sequence continuity can be proven.
- If sequence continuity is unavailable or a gap is detected, mark the book invalid and rebuild from REST; never continue using a possibly corrupted book.
- Heartbeat, ping/pong, reconnect with exponential backoff and jitter.
- On reconnect, resubscribe and rebuild/reconcile the book before publishing it as usable.

### Path B — REST snapshot and reconciliation

REST is the authoritative recovery/bootstrap path where documented.

- Fetch market catalogue and symbol metadata at startup and on a conservative refresh schedule.
- Fetch order-book snapshots for configured markets.
- Reconcile the local stream book periodically and after reconnects.
- Use conditional requests only if the venue documents support for them.
- Respect venue rate limits and Retry-After headers.
- A REST response is not automatically fresh: validate exchange timestamp and local receive time.

### Path C — Bulk public market endpoint

Where a venue exposes a documented all-market ticker or all-order-books endpoint, use it for discovery and lower-frequency reconciliation. Do not use bulk endpoints as a substitute for per-market depth if the payload is aggregated or truncated.

### Path D — Official alternate hostname

Use only when the exchange itself documents multiple equivalent hostnames. Bitpin's public specification lists paired REST and WebSocket domains for .org, .ir, and .market. Treat them as infrastructure failover, not independent price confirmation. Do not invent alternate domains for other venues.

### Path E — Cross-venue corroboration

The other four exchange adapters can provide independent context and data-quality comparison. Never merge order books from different exchanges into one executable book. Preserve venue, symbol, quote asset, fee schedule, precision and timestamp on every record. A price from venue B is not a fallback execution price for venue A.

### No scraping fallback

Do not scrape browser-rendered pages, undocumented internal endpoints, mobile-app traffic, or third-party proxy APIs as a silent fallback. Such sources are brittle and may violate terms or create security risk. Add a new path only after documenting ownership, permission, schema, rate limits, and test evidence.

## 4. Adapter contract

Every adapter must implement the same read-only interface:

- get_markets() — public market catalogue and market status.
- get_orderbook_snapshot(symbol, depth) — full snapshot with source metadata.
- stream_orderbook(symbols) — async public stream, if officially supported.
- get_recent_trades(symbol, limit) — public trades, if officially supported.
- get_ticker(symbol) — public ticker, if officially supported.
- health() — connection state, last message, last successful snapshot, latency, error and stale status.

Every returned event carries:

- venue
- native_symbol
- canonical_base / canonical_quote (nullable until verified)
- exchange_event_time (nullable)
- received_at_utc
- sequence_id (nullable)
- source_path (WS, REST_SNAPSHOT, REST_BULK, REST_RECONCILIATION)
- schema_version
- raw_payload_hash
- validation_status

Raw payloads are retained only under bounded retention and secret-redaction rules. Financial values are parsed from strings into Decimal; binary float is not used for price/quantity arithmetic.

## 5. Canonical data model

Do not assume identical symbols imply identical markets. The market registry must map:

- venue-native market ID and symbol;
- base and quote assets;
- quote denomination (IRR, IRT/toman, USDT, etc.);
- venue precision, tick size, step size, minimum notional and market status;
- market type (spot only for this subsystem);
- source and verification timestamp for every metadata field.

IRR and IRT must remain distinct until an explicit, documented unit conversion is applied. Unknown quote denomination, precision, fee, or market status blocks downstream executable calculations.

Order-book levels are stored as Decimal price and Decimal quantity, with source order preserved and validated for sorting, positivity, duplicates, and crossed-book conditions.

## 6. Security architecture

### Network controls

- Egress allowlist: exact official hostnames per adapter, exact HTTPS/WSS ports, no wildcard domains.
- TLS certificate and hostname validation on every connection.
- Disable automatic redirects; if a redirect is received, reject it and alert.
- No user-controlled URL construction.
- DNS resolution is monitored; unexpected address/host changes trigger review rather than trust-on-first-use bypass.
- REST method allowlist is GET only.
- Reject any path containing private/account/order/trade-write/withdraw/deposit semantics unless explicitly reviewed; the initial adapter code should not contain such routes at all.
- WebSocket subscriptions are generated from a fixed public-channel builder, never copied from untrusted payloads.

### Credential controls

- No API key is required or accepted by the data-only service.
- Do not load exchange credentials from environment variables.
- If another LUNA component later needs credentials, it must be a separate service and secret boundary; it must not share this process or its network policy.

### Process isolation

- Run collectors as a non-root service/container.
- Read-only filesystem except for a dedicated bounded data volume.
- Separate network policy per adapter where practical.
- Resource limits, bounded queues, bounded retries and backpressure.
- Structured logs must redact headers, query secrets, tokens, and any accidental credential-like values.

## 7. Reliability, freshness and fail-closed policy

- Per-venue token bucket rate limiter; use documented venue limits, not guessed global defaults.
- Exponential backoff with jitter for network errors and HTTP 429/5xx; honour Retry-After.
- Circuit breaker after repeated failures; half-open probes are low frequency.
- Stale thresholds are configurable per feed and must be calibrated from observed cadence.
- If a book is stale, sequence-gapped, crossed, malformed, incomplete, or timestamp-skewed, mark it UNUSABLE.
- Never replace a missing venue book with another venue's book.
- If WebSocket fails, switch to REST polling only within the venue's allowed rate budget; otherwise mark the market unavailable.
- If REST reconciliation disagrees with stream state beyond configured tolerance, invalidate and rebuild the book.
- Store both exchange event time and local UTC receive time; monitor clock offset.
- Publish health states: HEALTHY, DEGRADED, STALE, DISCONNECTED, DISABLED.

## 8. Data pipeline

Venue Registry → Adapter → Raw Event Gate → Schema Validation → Symbol/Unit Normalization → Order-Book State Builder → Freshness & Sequence Gate → Event Bus → Storage → Read-only API / LUNA Consumers

Recommended initial components:

- Python 3.12+
- HTTPX async client for REST
- WebSocket client chosen per protocol (plain WebSocket, Socket.IO, or Centrifugo-compatible client)
- Pydantic for schema validation
- Decimal for monetary values
- SQLite for initial local archive; PostgreSQL for multi-process/production storage
- Pytest + respx + protocol fakes for offline contract tests

Do not force all WebSocket protocols into one low-level implementation. Keep protocol drivers separate behind the adapter contract.

## 9. Suggested repository layout

~~~text
src/luna/data_fabric/
  registry/
    venues.yaml
    symbols.py
  adapters/
    base.py
    nobitex/
      rest.py
      websocket.py
      adapter.py
    wallex/
      rest.py
      socketio.py
      adapter.py
    bitpin/
      rest.py
      centrifugo.py
      adapter.py
    tabdeal/
      rest.py
      websocket.py       # disabled until spot stream contract is verified
      adapter.py
    ramzinex/
      rest.py
      adapter.py         # REST polling only until official WS evidence exists
  transport/
    http.py
    websocket.py
    rate_limit.py
    circuit_breaker.py
    host_allowlist.py
  models/
    market.py
    orderbook.py
    trade.py
    health.py
  validation/
    timestamps.py
    orderbook.py
    schema.py
  normalization/
    assets.py
    symbols.py
    quote_units.py
  storage/
    archive.py
  tests/
    unit/
    contract/
    security/
    integration/
~~~

## 10. Implementation order and acceptance gates

1. **Registry and security gate:** exact host/path allowlists, GET-only transport, no credential support; unit tests prove POST/PUT/PATCH/DELETE, redirects, unapproved hosts and private paths are blocked.
2. **Nobitex adapter:** REST snapshot + public WS, snapshot/delta recovery and stale-book invalidation. Reuse existing LUNA Nobitex models where compatible; do not duplicate its current adapter without review.
3. **Wallex adapter:** public REST + Socket.IO depth/trade stream; protocol and payload contract tests.
4. **Bitpin adapter:** public REST + Centrifugo stream; document and test rate limits and any official domain failover.
5. **Tabdeal adapter:** public spot REST first; enable WS only after exact spot channel contract is verified.
6. **Ramzinex adapter:** public REST polling and bulk/per-pair reconciliation; keep WS disabled unless official documentation confirms it.
7. **Cross-venue normalization:** symbol identity, quote-unit and precision registry; unknown mappings remain unresolved.
8. **Storage and observability:** append-only raw event archive, normalized snapshots, per-venue health, latency, stale rate, reconnect count and API error metrics.
9. **Soak and evidence:** run paper-data collection, record coverage/gaps/latency/rate-limit behaviour, and produce a venue-by-venue report.

A venue adapter is not COMPLETE AND TESTED until it passes mocked unit/security tests, official-contract tests, and a controlled live public read-only smoke test. Until then it is IMPLEMENTED BUT NOT VALIDATED or NOT IMPLEMENTED. No profitability or liquidity ranking is claimed before a representative data-collection period.

## 11. Initial status

- Five-venue shortlist: **COMPLETE as an engineering selection; not a liquidity ranking**.
- Multi-path architecture: **SPECIFIED; not implemented**.
- Public/read-only security boundary: **SPECIFIED; enforcement tests not yet implemented in this increment**.
- Nobitex adapter: existing LUNA baseline is documented in the repository README, but its live connectivity is not established by this specification.
- Wallex, Bitpin, Tabdeal, Ramzinex adapters: **NOT IMPLEMENTED by this document**.
- No live trading or private account functionality is authorized or required.
