# Research Addendum and Solutions (blocking items)

Date: 2026-11-20
Base: `docs/research/NOBITEX_PROTOCOL.md` (official docs at d5330f0).

## 1. Trading fee (D3) — what was searched and what was found
- Official docs (`source/includes/_other.md`, `_market_trade.md`, `_websocket.md`): no trading-fee schedule. Options response has no fee-ladder fields. Trade records carry a realized `fee` amount, not a rate.
- Public trade channel `public:trades-{SYMBOL}` (official docs) carries `price`, `time`, `type` (buy/sell), `volume`. No fee field.
- Third-party fee pages (iranbroker.net, arzdigital.com, zoomg.ir, virgool) were found by search but their robots.txt blocks retrieval. They are also not official, so they cannot be used as evidence anyway.
- Conclusion: the spot fee rate cannot be verified from accessible official sources.

Solutions, in order of priority:
1. **Break-even fee analysis (do now, no dependency):** for every accepted cycle, report the maximum uniform fee rate at which net profit is still ≥ 0. This turns an unknown into a measured threshold. Report it next to every P&L figure.
2. **Fee sensitivity grid:** run the paper session at several fee values and report net P&L for each. The grid is labelled as scenarios, not as the exchange fee.
3. **Written confirmation:** ask Nobitex support for the current spot maker/taker schedule and any tier rules. Store the answer in an options/config file with the source, the date, and the reviewer name. Until then the fee stays labelled UNVERIFIED.
4. **Never** infer a tier from third-party sites or from the `fee` field of private trades.

## 2. Buy/sell convention (D-convention) — empirical check available
- Public trades include `type` (buy or sell). A `buy` trade is a taker buy, so it should print at or above the best ask at that time. A `sell` trade should print at or below the best bid.
- Solution: a validation job on recorded data. For each recorded trade, compare its price with the nearest recorded book. Count violations. Acceptance: violations are within the book-timing tolerance. This verifies that our "quote→base consumes asks" rule matches the exchange, using the exchange's own data.
- Requires recorded public trades and order-book snapshots (I1). No live trading is needed.

## 3. IRT versus IRR (I6)
- Market symbols and the book prices are in IRT (toman). The options object uses `rls` for rial thresholds, which means both units appear in the API.
- The ratio 1 toman = 10 rial is widely used in Iran, but I could not confirm it from an accessible source. Retrieval of the candidate pages was blocked by robots.txt.
- Solution: use IRT as the single accounting unit in the MVP. Do not convert. Any conversion must be an operator-configured constant with its source and date. Rename the default accounting asset from IRR to IRT in config (not in logic).

## 4. REST rate-limit handling (I7)
- The docs define the 429-like body: `status: failed`, `code: TooManyRequests`, `backOff` in seconds, `limit`.
- Solution for the adapter:
  - Parse the JSON before checking the schema.
  - If `code == TooManyRequests`, wait `backOff` seconds (plus a small margin) and retry at most once.
  - Keep the local request budget below the documented 300 requests per minute for `orderbook`.
  - Never retry in a tight loop (terms of use).
- Tests: a mocked response with the TooManyRequests body must produce a wait, not a schema error.

## 5. Public WebSocket (I3) — ready to port
- Endpoint, channel naming, subscription limits (450 per connection, 100 connections per IP) and keepalive (pong within 25 seconds) are verified.
- Solution: port the adapter from the connectivity branch and add a test for the pong deadline. Use the official SDK only if its dependency is approved; otherwise implement the documented message format.

## 6. Terms of use (compliance)
- Only documented endpoints may be used. The current REST adapter uses `/v3/orderbook/{SYMBOL}`, which is documented.
- The public trades channel and `/v2/trades/{SYMBOL}` are documented and can be used for validation.
- Requests must stay within the documented limits; 429 must be respected.

## Decisions this addendum needs from you
- Accept break-even fee plus sensitivity grid as the MVP fee policy until confirmation (recommended).
- Approve asking Nobitex support in writing for the spot fee schedule (you or the exchange account holder must send it).
- Confirm IRT as the single MVP accounting unit.
