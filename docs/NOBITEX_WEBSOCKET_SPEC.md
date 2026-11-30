# Nobitex public order-book WebSocket: documented spec (I3 research)

Status: documented spec read; frame envelope not yet verified against a recorded sample. No WebSocket client code exists in this branch, and none may be written until a recorded frame sample is available or the user approves implementing against the documented payload only.

Source: nobitex/docs-api @ d5330f0, `source/includes/_websocket.md` (read-only clone, snapshot 2026-11-20).

## Documented facts

| Item | Documented value |
|---|---|
| Endpoint | `wss://ws.nobitex.ir/connection/websocket` (Centrifugo protocol) |
| Connection limit | 100 connections per IP |
| Subscription limit | 450 subscriptions per connection |
| Keepalive | Client must answer a server ping with pong within 25 s; ping payload `{}` |
| Public channel | `public:orderbook-{SYMBOL}`, e.g. `public:orderbook-BTCIRT` |
| Subscribe message | `{"id":2,"subscribe":{"channel":"public:orderbook-BTCIRT"}}` |
| Publication data | `asks` and `bids` as `[price, quantity]` pairs, `lastTradePrice`, `lastUpdate` (milliseconds) |
| Update rule | Messages are sent only when the book changes |
| Fossil delta | Optional. The docs say non-official clients must decode it themselves. Not specified in enough detail to implement |
| Private channels | Need a token from `GET https://apiv2.nobitex.ir/auth/ws/token/`. Out of scope (paper trading, public data only) |

## Not verified (remain UNVERIFIED)

- Outer frame envelope: exact JSON shape of each server message (reply, push, and publication wrappers) beyond the subscribe example.
- Whether `asks` and `bids` in a publication are full snapshots or deltas when the fossil option is off.
- Fossil delta encoding and any sequence or version field for gap detection.
- Price and quantity string versus number types in publications.
- Reconnect behavior and whether a resubscribe returns a full snapshot.

## Consequence for the design

- The WebSocket feed cannot be trusted for gap-free books until a recorded sample confirms whether each publication is a full snapshot. Until then, REST `/v3/orderbook/{SYMBOL}` stays the book source, and staleness uses the REST timestamp.
- Any adapter must fail closed: a publication without a parseable `lastUpdate`, or with an unknown shape, produces STALE_ORDERBOOK or MARKET_UNTRUSTED, never a silent partial book.
- Required to close I3: one recorded session (frames with timestamps) from an allowed network, stored under `data/recorded/` with the snapshot date, then offline tests against those frames.
