# LUNA Connectivity — Route Research Matrix

Review date: 2026-11-08
Legend: VERIFIED-DOC = contract visible in official docs/SDK; COMMUNITY = community implementation only; CANDIDATE = requires adapter fixtures/live read-only verification; DISABLED = do not activate yet.

## Executive finding

Three genuinely independent routes do not currently exist as proven for every venue. Multiple endpoints on one host are path-level alternatives, not independent network failure domains. Alternate Bitpin domains are explicitly documented as serving the same API and switching REST+WS together; they must be recorded as alternate hostnames with likely shared service dependencies, not claimed as independent origins. The 90% P1 target remains unmeasured.

## Venue matrix (order-book capability)

| Venue | Candidate P1 | Candidate P2 | Candidate P3 | Failure-domain reality | Current activation |
|---|---|---|---|---|---|
| Nobitex | Official public WS channel `public:orderbook-{SYMBOL}` | Official REST `GET /v3/orderbook/{SYMBOL}` snapshot/poll | No third documented public orderbook origin verified | WS and REST are distinct protocols but same exchange service/domain family; not independent ISP/origin proof | REST snapshot is implementable; WS contract documented but adapter disabled pending sequence/delta tests |
| Wallex | Socket.IO WS `Broadcaster` depth channel | REST `GET /v1/depth?symbol=...` | REST all-depth `GET /v2/depth/all` | All documented routes use `api.wallex.ir`; path/protocol diversity only, same origin | Candidate; docs need current contract fixture and live read-only check |
| Bitpin | Centrifugo WS on `centrifugo.bitpin.org` | REST orderbook on `api.bitpin.org` | Alternate official domain pair `.ir` or `.market` | Official SDK says three domains serve the same API and REST+WS domains switch together; do not count as three independent failure domains | Official SDK/spec inspected; route candidates pending adapter and service tests |
| Tabdeal | Spot WS stream `wss://api1.tabdeal.org/stream/` with `{symbol}@depth@2000ms` | Spot REST read endpoint `GET /r/api/v1/depth?symbol=...` | No verified separate public origin | Both are on `api1.tabdeal.org`; transport diversity only | Official SDK source exposes Spot depth and WS subscription; fixture and current contract verification required |
| Ramzinex | Public combined book `GET /exchange/api/v1.0/exchange/orderbooks/{pair_id}/buys_sells` | Separate buy/sell endpoints `.../{pair_id}/buys` and `.../{pair_id}/sells` | All-pairs orderbooks endpoint `.../orderbooks/buys_sells` | Community implementation documents public base `publicapi.ramzinex.com`; these are same-host paths, not independent origin | COMMUNITY evidence only; verify against official docs/Postman and live public response before enabling |

## Data capability notes

- **Nobitex:** official docs show public unauthenticated REST orderbook and 300 requests/minute; official WS docs show public orderbook channel and update payload with `lastUpdate`. Stream delta mode/offset semantics must be implemented exactly, not guessed.
- **Wallex:** published API reference documents `/v1/depth`, `/v2/depth/all`, and Socket.IO `subscribe` + `Broadcaster` depth channel. Currentness and rate limits need confirmation.
- **Bitpin:** official `bitpin-dev/bitpin-sdk` spec lists REST/WS URLs, three domain pairs and rate-limit declarations including orderbook 60/minute and market public 200/minute. The same spec says REST and WS domain switch together; domain aliases are not proof of independent backend infrastructure.
- **Tabdeal:** official `Tabdeal-Exchange/tabdeal-python` source contains Spot REST depth using the read-only base `/r/api/v1/` and Spot WS depth subscription `{symbol}@depth@2000ms`; WS base is `wss://api1.tabdeal.org/stream/`. This verifies an SDK implementation, but exact currently supported public Spot contract still needs fixtures and read-only verification.
- **Ramzinex:** `dwin-gharibi/ramzinex-mcp` is explicitly unofficial/community-built. It documents public no-auth market routes on `https://publicapi.ramzinex.com`, including combined and separate-side orderbook paths. Treat as candidate until corroborated by first-party documentation or a controlled public smoke test.

## What P1/P2/P3 means in practice

A priority chain is per data capability. For order books, a WS stream can be P1 while REST snapshot/poll is P2 degraded mode. REST polling cannot preserve continuous deltas; it returns periodically sampled snapshots and must be labelled accordingly. A route may be a P3 candidate but disabled until verified. Do not invent a third route just to fill the matrix.

## Outstanding research

1. Confirm official current API/SDK versions, exact Spot channels and rate limits for each venue.
2. Inspect source, tests, commit history and licenses for every adopted community connector; no community connector is imported as a runtime dependency without review.
3. Verify DNS CNAME/A/AAAA resolution and TLS certificate identity from the intended deployment region; record timestamp and resolver. DNS checks are observational, not a reason to bypass geo-controls or blocks.
4. Test route-level connectivity and payload contracts at conservative rates; do not infer uptime from a one-off request.
5. Record service/upstream dependency relationships; do not label alternate hostnames as independent unless evidence supports it.

## Source register

- Nobitex official API docs: https://github.com/nobitex/docs-api
- Nobitex REST orderbook source: https://github.com/nobitex/docs-api/blob/master/source/includes/_market_data.md
- Nobitex WebSocket docs: https://github.com/nobitex/docs-api/blob/master/source/includes/_websocket.md
- Wallex API reference: https://api-docs.wallex.ir/
- Bitpin official SDK/spec: https://github.com/bitpin-dev/bitpin-sdk and https://github.com/bitpin-dev/bitpin-sdk/blob/main/spec/bitpin.yaml
- Tabdeal SDK: https://github.com/Tabdeal-Exchange/tabdeal-python (Spot REST and WebSocket client source)
- Ramzinex community connector: https://github.com/dwin-gharibi/ramzinex-mcp (unofficial; public endpoints only)
