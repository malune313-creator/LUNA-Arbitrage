# Nobitex public market-data adapter — implementation status

## Scope
This increment is read-only. It accesses only the public BTCIRT order book:
- REST: `GET https://apiv2.nobitex.ir/v3/orderbook/BTCIRT`
- WebSocket: `wss://ws.nobitex.ir/connection/websocket`
- Public channel: `public:orderbook-BTCIRT`

No credentials, private channels, account endpoints, or trading operations are used.

## Implemented
- `tools/nobitex_adapter.py`: small adapter exposing `get_orderbook()` and async `stream_orderbook()`.
- `tools/nobitex_orderbook_integrity.py`: deterministic validation of timestamps, price/quantity levels, sorting, and uncrossed best bid/ask.
- `tests/test_nobitex_adapter.py`: canonical normalization tests.
- `tests/test_nobitex_orderbook_integrity.py`: validation and REST-to-WebSocket timestamp non-regression tests.
- `.github/workflows/nobitex-live-probe.yml`: unit tests followed by a live public REST/WebSocket probe.

## Canonical event
The adapter yields an immutable `OrderBookUpdate` with:
- venue, symbol
- timestamp_ms
- bids and asks as tuples of (price, quantity) strings
- last_trade_price
- source (rest or websocket)
- stream_offset (when supplied by Centrifugo)

Prices and quantities remain strings to avoid binary floating-point conversion at ingestion.

## Verified in GitHub Actions
- Public REST HTTP 200 and valid order book.
- Centrifugo WebSocket connection and public channel subscription.
- First WebSocket publication timestamp is not older than the REST snapshot.
- Ten consecutive full-book publications passed validation.
- Zero observed timestamp regressions and zero observed Centrifugo offset regressions.
- Twelve deterministic unit tests passed.

Run: https://github.com/malune313-creator/LUNA-Arbitrage/actions/runs/42618563778

## Important limits
- This verifies one live run for BTCIRT, not every symbol or every Iranian exchange.
- Timestamp non-regression and ten increasing publication offsets are evidence from this sample, not a proof of zero packet loss over arbitrary durations.
- The adapter currently does not implement reconnect/recovery, durable event storage, multi-symbol orchestration, or a long-duration soak test.
- Fossil/delta mode is deliberately disabled. Do not enable it unless the client-side delta decoding behavior is explicitly tested.
- The adapter is a tested isolated module on the connectivity test branch; it has not been merged into the default branch or wired into a larger runtime.

## Next engineering gate
Run a longer observation (for example, 10–15 minutes), record publication offsets and timestamps, then test a deliberate disconnect/reconnect and verify the subscription recovery behavior before declaring the feed production-ready.


## Trust bridge integration increment (2026-11-14)

- Added `tools/nobitex_feed_bridge.py` to bridge REST snapshot + first full WebSocket publication into the canonical trust pipeline.
- The bridge compares timestamp monotonicity and, for equal timestamps, requires identical full-book content. A newer first publication is accepted only through the core integrity and persistence boundary.
- On transport loss the bridge degrades the feed and clears continuity state; a new attempt increments the connection epoch and requires a fresh bootstrap.
- Six deterministic bridge tests pass in CI. This is bridge-level evidence, not yet evidence of automatic live socket-loop orchestration.
- CI: https://github.com/malune313-creator/LUNA-Arbitrage/actions/runs/43605005708


## Bounded runtime integration increment (2026-11-15)

- Added `tools/nobitex_feed_runtime.py`, which orchestrates REST snapshot acquisition, first full WebSocket publication, bridge reconciliation, trusted updates, publication timeout and bounded exponential reconnect attempts.
- Each retry gets a fresh REST snapshot; the trust gate cannot reopen from stale in-memory state.
- Three async tests pass for retry + fresh snapshot, exhausted retry budget, and configuration validation.
- Combined connectivity CI run: https://github.com/malune313-creator/LUNA-Arbitrage/actions/runs/43675043226 — 91 tests passed across core, Bitpin, bridge and runtime suites.
- Limitation: no live socket interruption was injected in this test run. Live recovery and long-duration stability remain open acceptance criteria.
