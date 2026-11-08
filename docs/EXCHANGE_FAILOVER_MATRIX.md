# LUNA — Per-Exchange Multi-Path Failover Matrix
Version: 0.2.0
Status: RESEARCHED DESIGN — implementation and live endpoint verification pending
Branch: feature/iranian-exchange-data-fabric

## Purpose

Define venue-specific, read-only recovery paths so one failed feed or endpoint does not unnecessarily stop all collection. This is not permission to bypass exchange controls, scrape undocumented interfaces, or route around access restrictions.

A fallback is usable only if it returns the same data type, same venue, same market identity, compatible depth and a verifiable timestamp. A ticker is never a substitute for an executable order book. A last-known snapshot is never treated as current market data.

## 1. Community research findings

Community evidence reviewed before repository-specific design:

- `sepehr071/iran-crypto-mcp` is an unofficial public-data-only integration covering Nobitex, Wallex, Bitpin, Ramzinex and Tabdeal among other Iranian venues. Its published capability matrix notes that some ticker endpoints do not expose bid/ask and that order-book calls are needed for best bid/ask. It also documents Rial/Toman unit differences and per-venue failures.
- `NabiKAZ/arbitrage` describes a public order-book collector and reports a historical archive of more than 800,000 order-book records, collected every five seconds for two weeks across six Iranian exchanges. This is a maintainer-reported project result, not an independently audited uptime or performance guarantee.
- `dwin-gharibi/ramzinex-mcp` documents several public Ramzinex order-book routes: all books, per-pair combined book, and per-pair buy/sell sides separately.

These community projects are useful implementation evidence, not official exchange guarantees. Exact endpoint behaviour, rate limits, and access policy must be confirmed against current exchange documentation and controlled read-only tests.

## 2. Failover rules shared by all venues

### 2.1 State machine

1. **PRIMARY_STREAM** — consume public WebSocket/Socket.IO/Centrifugo feed when its exact market channel is verified.
2. **STREAM_SUSPECT** — heartbeat timeout, stale event age, malformed message, subscription loss, or sequence gap. Immediately stop publishing the affected book as usable.
3. **REST_RESYNC** — fetch a fresh public REST snapshot. Replace the local book atomically; never apply uncertain deltas to a possibly corrupted book.
4. **REST_DEGRADED** — if streaming cannot recover, poll the documented REST snapshot within the venue's published rate budget. Mark lower freshness/quality and publish source_path=REST_POLL.
5. **ENDPOINT_FAILOVER** — use only a documented equivalent public endpoint or official alternate host listed for that venue below.
6. **UNAVAILABLE** — if no valid route returns a fresh complete book, publish health=UNAVAILABLE and no executable book.
7. **RECOVERY_PROBE** — low-rate probe the preferred route; restore primary only after successful snapshot, schema validation, and stream resynchronization.

Never switch to another exchange's book as a replacement for the failed venue. Cross-venue data is a separate observation, not the same market's fallback.

### 2.2 Failure classification

- Network timeout / connection reset: bounded retry, then next documented route.
- HTTP 429: honour Retry-After; do not rotate hosts to evade rate limits.
- HTTP 403 / 401: stop repeated attempts; classify access denied. Do not use anonymous proxy pools or rotate IPs to bypass controls.
- HTTP 5xx: exponential backoff with jitter; fail over only to an officially documented equivalent route.
- 404 / schema change: disable route and alert; do not guess a replacement path.
- Stale timestamp / invalid book / crossed book / sequence gap: invalidate book, resync; do not publish cached data as live.
- TLS or certificate error: fail closed. Never disable certificate verification.
- DNS failure: retry normal resolution; do not trust an unreviewed IP or redirect.

### 2.3 Data-quality gate

Every candidate fallback must pass:
- same venue and exact native market ID;
- correct base/quote and quote unit;
- both bid and ask sides for a full order book;
- positive Decimal prices and quantities;
- correct sorting and no crossed book unless the exchange explicitly documents the condition;
- timestamp freshness and receive-time skew checks;
- depth sufficiency for the consumer's configured size;
- schema version and source-path provenance.

If the route provides only ticker/last price, it may update a non-executable indicative feed but must not restore an executable order book.

## 3. Venue-specific route hierarchy

## 3.1 Nobitex

### Route N1 — primary live stream
- Protocol: Centrifugo WebSocket.
- Host: `wss://ws.nobitex.ir/connection/websocket`.
- Public channel: `public:orderbook-{SYMBOL}`, e.g. `public:orderbook-BTCIRT`.
- A single connection can subscribe to multiple public channels; documented limit is 450 channels per connection.
- Respond to ping within the documented 25-second window.
- The public order-book channel may publish only on changes; a quiet market does not by itself prove disconnection.

### Route N2 — bootstrap / recovery snapshot
- Method: GET only.
- URL pattern: `https://apiv2.nobitex.ir/v3/orderbook/{SYMBOL}`.
- Public, no token documented.
- Documentation states 300 requests/minute for this endpoint.
- Fetch a snapshot before relying on stream updates; after reconnect or a delta gap, discard the old local book and rebuild from this snapshot.

### Route N3 — REST polling degraded mode
- Reuse N2 at a conservative, centrally rate-limited cadence while stream is unavailable.
- This is the same endpoint and same service, not an independent host. It provides transport diversity, not origin redundancy.
- If N2 is unavailable, mark that market unavailable. Do not use lastTradePrice or another venue's order book as a substitute.

### Host failover
- A community collector has used `api.nobitex.ir`, while current official market-data docs identify `apiv2.nobitex.ir`. The alternate hostname is **NOT APPROVED** until Nobitex officially documents equivalence or a controlled owner-approved verification confirms it. It must not be automatically enabled.

## 3.2 Wallex

### Route W1 — primary live stream
- Protocol: Socket.IO over WebSocket transport.
- Host: `https://api.wallex.ir`.
- The public API reference documents Socket.IO client compatibility around v2.5.0 and subscription via the documented `subscribe` event.
- Implement the exact public depth/trade channel payloads from the current Wallex reference; do not infer channel names or payload fields.

### Route W2 — REST order-book snapshot
- Method: GET.
- URL pattern: `https://api.wallex.ir/v1/depth?symbol={SYMBOL}`.
- Community collectors use this public route without credentials.
- Use it for initial snapshot, stream recovery, and reconciliation.

### Route W3 — REST recent-trades corroboration
- Method: GET.
- URL pattern used by community collectors: `https://api.wallex.ir/v1/trades?symbol={SYMBOL}`.
- This is a trade-tape corroboration path only; it cannot replace missing depth or reconstruct a full order book.

### Route W4 — REST degraded polling
- Poll W2 only at a conservative rate within the exchange's allowed budget.
- No independent official alternate Wallex hostname or equivalent full-depth endpoint has been verified in this research. If W2 is down or denied, mark the market unavailable.

## 3.3 Bitpin

### Route B1 — primary live stream
- Protocol: Centrifugo WebSocket.
- Default host: `wss://centrifugo.bitpin.org/connection/websocket`.
- Use only the public market order-book channel defined by the official SDK/specification.
- Keep the Centrifugo client protocol and subscription schema pinned and contract-tested.

### Route B2 — REST order-book snapshot
- Host: `https://api.bitpin.org`.
- Community collector path: `GET /api/v1/mth/orderbook/{SYMBOL}/`, e.g. `BTC_IRT`.
- Use for bootstrap, recovery and reconciliation.
- Official SDK/specification rate-limit table lists orderbook at 60 requests/minute; central limiter must enforce the current published value.

### Route B3 — official paired-domain failover
Bitpin's official SDK specification lists three paired REST + WebSocket domains:
- org: `https://api.bitpin.org` + `wss://centrifugo.bitpin.org/connection/websocket`
- ir: `https://api.bitpin.ir` + `wss://centrifugo.bitpin.ir/connection/websocket`
- market: `https://api.bitpin.market` + `wss://centrifugo.bitpin.market/connection/websocket`

These are documented equivalent service domains, not independent exchanges or independent price sources. Switch the REST and WebSocket host as a **paired configuration**, verify TLS and schema, then take a fresh REST snapshot before trusting the new stream. Do not mix an old stream with a new REST origin during an unresolved sequence.

### Route B4 — REST matches corroboration
- Community collector path: `GET /api/v1/mth/matches/{SYMBOL}/`.
- Trade history is not an order-book fallback.

## 3.4 Tabdeal

### Route T1 — public REST read surface
The official Tabdeal Python SDK identifies:
- REST host default: `https://api1.tabdeal.org`.
- Read-only base prefix: `/r/api/v1/`.
- The SDK's GET helper uses the read-only base prefix.

The exact public spot depth endpoint and response schema must be taken from current official documentation / verified SDK market methods before implementation. Do not invent the path.

### Route T2 — public WebSocket candidate
The official SDK source contains a generic stream transport default:
- `wss://api1.tabdeal.org/stream/`.

However, this source alone does not prove the exact spot order-book channel, subscription naming, sequencing or snapshot/delta semantics. Therefore the WebSocket route is **DISABLED pending spot-market contract verification**. Do not enable it just because the generic stream transport exists.

### Route T3 — community adapter fallback
The community `iran-crypto-mcp` project reports public Tabdeal order-book and recent-trade support. This is a discovery lead only. Inspect its exact current request path and validate it against Tabdeal's current official public API before adopting it.

### Route T4 — degraded mode
Until T1 is verified and T2 is proven, Tabdeal has no approved multi-transport fallback. If its verified public REST depth endpoint fails, mark the market unavailable. Ticker or last price cannot substitute for depth.

### Host failover
No alternate official Tabdeal public API hostname has been verified in this research. Do not use `api.tabdeal.org`, `api1.tabdeal.org`, or any other host interchangeably without official confirmation. The SDK default `api1.tabdeal.org` is the documented candidate.

## 3.5 Ramzinex

### Route R1 — per-pair combined order book
- Public host: `https://publicapi.ramzinex.com`.
- Method: GET.
- Path: `/exchange/api/v1.0/exchange/orderbooks/{pair_id}/buys_sells`.
- This is the preferred per-market snapshot route.

### Route R2 — all-market order books
- Method: GET.
- Path: `/exchange/api/v1.0/exchange/orderbooks/buys_sells`.
- Use as bulk recovery/discovery only when response size, freshness and rate budget are acceptable.
- Extract the exact pair ID and verify the returned book identity before publishing.

### Route R3 — separate buy and sell sides
- Buy path: `/exchange/api/v1.0/exchange/orderbooks/{pair_id}/buys`.
- Sell path: `/exchange/api/v1.0/exchange/orderbooks/{pair_id}/sells`.
- If R1 fails but both side endpoints work, fetch both and assemble only if their timestamps / update markers are compatible within a strict configured skew. If not, reject the assembled book.

### Route R4 — prices endpoint (non-executable fallback only)
- Method: GET.
- Path: `/exchange/api/exchange/prices`.
- Can be used for indicative price monitoring and service-health corroboration only. It is not an order-book replacement and cannot feed executable profit calculations.

### Route R5 — pair registry
- Method: GET.
- Path: `/exchange/api/v1.0/exchange/pairs`.
- Refresh pair IDs and market identity. If the registry is unavailable or pair identity is uncertain, do not guess numeric pair IDs.

### Host failover
- Community code references `publicapi.ramzinex.com`; another API base or browser host is not assumed equivalent.
- No independently verified official alternate public host or public WebSocket feed was found in this research.
- If the public host is unavailable, use only already-verified cached metadata for diagnostics, not as a live order book. Mark market unavailable.

## 4. Per-venue summary

| Venue | Primary | First fallback | Additional route | Official host failover | Current confidence |
|---|---|---|---|---|---|
| Nobitex | Centrifugo WS | REST v3 per-symbol snapshot | REST polling / re-sync | None verified | High for documented public WS + REST |
| Wallex | Socket.IO public stream | REST depth | REST trades for corroboration only | None verified | Medium-high; current channel contract test required |
| Bitpin | Centrifugo WS | REST orderbook | REST matches; paired official domains | 3 paired domains documented | High for public REST/WS surface; live test pending |
| Tabdeal | REST read-only surface | Same REST with controlled retry | Generic WS candidate disabled pending exact spot channel | None verified | Medium for SDK transport; low for verified orderbook channel |
| Ramzinex | REST per-pair combined book | REST all-books | Separate buys + sells; prices endpoint indicative only | None verified | Medium; community endpoint evidence, official contract review pending |

## 5. Global failover controller

Implement a per-venue/per-market finite-state machine. Do not let one exchange's failure trip all others.

Suggested states:
- DISABLED
- CONNECTING
- SYNCING_SNAPSHOT
- LIVE_STREAM
- REST_DEGRADED
- CIRCUIT_OPEN
- RECOVERY_PROBE
- UNAVAILABLE

Suggested policy defaults (must be calibrated from measured venue cadence, not treated as exchange guarantees):
- WS heartbeat timeout: configurable per protocol.
- Market freshness: per-venue/per-market configuration; never use one global stale threshold for every venue.
- REST retries: bounded, exponential backoff with jitter.
- Circuit breaker: open after a configurable consecutive-failure count; low-frequency half-open probes.
- HTTP 429: honour Retry-After and suspend that route; never fail over to another domain to evade rate limiting.
- HTTP 401/403: stop and report access policy; no proxy/IP rotation to bypass restrictions.
- Any route switch requires a fresh snapshot and complete data-quality validation before returning to LIVE/USABLE.

## 6. Security requirements

- Read-only process has no exchange credentials and does not read account secrets.
- REST allowlist is exact host + exact GET path template. All other methods are rejected before network I/O.
- No automatic redirects; redirects fail closed.
- TLS certificate and hostname verification are mandatory.
- No third-party proxy pool, residential proxy, IP rotation, or undocumented CDN endpoint.
- WebSocket subscriptions are limited to public market channels. Private channels are not implemented.
- No balance, order, trade-write, deposit, withdrawal, or transfer endpoints in the adapter package.
- Each adapter has its own allowlisted host set; a venue payload cannot select the destination host.
- Log route changes, failures, recovery, source path, timestamps and data-quality decisions; redact headers and credentials defensively.

## 7. Tests required before enabling each route

1. URL allowlist and GET-only tests.
2. Redirect, TLS failure, DNS failure and host-confusion tests.
3. 429/Retry-After and 5xx backoff tests.
4. WS disconnect, heartbeat timeout, malformed payload and reconnect tests.
5. Sequence gap and snapshot resynchronization tests where sequence IDs exist.
6. Stale, crossed, partial, empty and out-of-order book tests.
7. Rial/Toman normalization and symbol identity tests.
8. Ramzinex separate-side timestamp-skew test.
9. Bitpin paired-domain atomic-switch test.
10. Tabdeal test proving no spot WS is enabled before channel contract approval.
11. Live public read-only smoke test, explicitly separated from offline tests.
12. Multi-hour soak test and measured request-rate report.

## 8. Evidence and source links

### Official / exchange-maintained
- Nobitex public market data: https://github.com/nobitex/docs-api/blob/master/source/includes/_market_data.md
- Nobitex public WebSocket: https://github.com/nobitex/docs-api/blob/master/source/includes/_websocket.md
- Wallex API reference: https://api-docs.wallex.ir/
- Bitpin official SDK and API spec: https://github.com/bitpin-dev/bitpin-sdk
- Bitpin public API spec: https://github.com/bitpin-dev/bitpin-sdk/blob/main/spec/bitpin.yaml
- Tabdeal official Python SDK: https://github.com/Tabdeal-Exchange/tabdeal-python
- Tabdeal docs: https://docs.tabdeal.org

### Community implementation evidence
- Iranian public market data MCP: https://github.com/sepehr071/iran-crypto-mcp
- Ramzinex public API integration: https://github.com/dwin-gharibi/ramzinex-mcp
- Iranian multi-exchange order-book collector/archive: https://github.com/NabiKAZ/arbitrage
- Additional exchange connector comparison: https://github.com/ARaminco/gisoo-trader/blob/main/docs/exchanges.md

## 9. Implementation status

- Community research: COMPLETE (source review; not an exhaustive survey of private Telegram groups or closed communities).
- Five venue route hierarchies: SPECIFIED.
- Exact route/host verification: PARTIAL; see confidence table.
- LUNA GitHub branch and code implementation: NOT YET IMPLEMENTED by this document.
- Live endpoint tests: NOT RUN.
- No claim of uninterrupted service, exchange SLA, or live trading readiness is made.
