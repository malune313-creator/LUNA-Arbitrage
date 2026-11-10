# Ramzinex public market-data integration — status

## Scope and safety
This integration is read-only and is designed for two independent paths: (1) unauthenticated public market data and (2) a separately supervised authenticated path, but only if an official, read-only market-data endpoint and its required scope are verified. No credentials are currently required by the public probe. Do not call private endpoints, token issuance, account/order/funds APIs, order placement/cancellation, deposits, withdrawals, or API-key-management endpoints as part of the current implementation.

## Candidate endpoints
The following paths are reported by community-maintained integrations and are not yet confirmed against an official public API specification:

- `GET https://publicapi.ramzinex.com/exchange/api/v1.0/exchange/pairs`
- `GET https://publicapi.ramzinex.com/exchange/api/v1.0/exchange/orderbooks/buys_sells`
- `GET https://publicapi.ramzinex.com/exchange/api/exchange/prices`

These are candidates for live verification, not claims of official support. The numeric `pair_id` required by the per-market order-book endpoint must be discovered from the live pairs response; do not hardcode an assumed ID.

## Current implementation
- `tools/ramzinex_github_probe.py` performs bounded-timeout GET requests to the three public candidates.
- It records HTTP status, latency, content type, JSON root type, top-level keys, item count, and response size.
- `.github/workflows/ramzinex-live-probe.yml` runs the probe on relevant branch changes and can be manually dispatched.
- No credentials or trading endpoints are used.

## Verification gates
1. Confirm each endpoint returns HTTP 200 and valid JSON in a live runner.
2. Inspect actual response schemas and identify the pair ID for the intended market from the live pairs response.
3. Verify a per-pair order book and its bid/ask field semantics, units, sorting, timestamps, and precision.
4. Only then implement the normalized read-only adapter and deterministic schema/integrity tests.
5. Investigate WebSocket support separately. Do not infer that a WebSocket exists from REST endpoints or third-party code.

## Limitations
A successful reachability probe alone does not establish data correctness, freshness, complete market coverage, WebSocket support, or production readiness. Official API documentation and live schema evidence remain required.


## Resilience update (2026-11-10)

The public probe now has bounded retries for transient network failures and HTTP 429/5xx responses, honors numeric Retry-After with a strict delay cap, enforces a 12-second per-attempt timeout and a 5 MiB response cap, validates JSON content type/root, and refuses to select an arbitrary BTC pair when multiple candidates are found. It never prints raw response bodies or credentials.

### Authenticated market-data research finding

The current community-maintained Ramzinex integration documents the public market-data surface (pairs, order books, prices) on publicapi.ramzinex.com. Its private authenticated surface is described for orders, balances/funds, deposits/withdrawals, and API-key access management; it does not establish a second authenticated market-data feed. A separate official Ramzinex PHP SDK documents token/header usage but does not prove a read-only authenticated market-data endpoint. Therefore the Authenticated Market-Data route remains BLOCKED/UNVERIFIED and must not be simulated by calling account or order endpoints.

Research leads (not treated as official specification):
- https://github.com/dwin-gharibi/ramzinex-mcp
- https://github.com/ramzinex/php-sdk
- https://ramzinex.com/exchange/apidocs

No live API call, token issuance, private endpoint call, or credential use was performed as part of this research increment.
