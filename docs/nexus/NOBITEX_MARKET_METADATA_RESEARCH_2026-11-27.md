# LUNA — Nobitex market metadata research note
Date: 2026-11-27
Project map: docs/nexus/project-map.json (revision 1)
Scope: Nobitex public market configuration and market-rule evidence; paper-only.

## 1. Evidence classes

This note separates:
- OFFICIAL_DOCUMENTED: stated in the current public Nobitex API documentation.
- USER_OBSERVED: output captured by the project owner from a local API request; no raw response timestamp/hash was included in the chat.
- REPOSITORY_OBSERVED: recorded in the repository status/evidence files; not a complete per-market rule catalog.
- UNKNOWN: not established by the evidence currently available.

## 2. /v2/options observation supplied by project owner

Endpoint: GET https://apiv2.nobitex.ir/v2/options
Authentication: none.
User-provided output:
- minOrders.rls = 500000
- minOrders.usdt = 0.5
- minOrders."2" = 500000
- minOrders."13" = 0.5
- amountPrecisions.BTCIRT = 0.000001
- amountPrecisions.BTCUSDT = 0.000001
- pricePrecisions.BTCIRT = 10
- pricePrecisions.BTCUSDT = 0.01
- activeCurrencies includes btc and usdt.

Evidence classification: USER_OBSERVED, NOT independently fetched by engineering in this session. The raw response, HTTP Date, capture time, and hash were not supplied. Preserve as an observation, not an accepted market rule.

## 3. Official documentation cross-check

The official Nobitex API repository documents GET /v2/options as the public system-options endpoint and shows:
- minOrders.rls = 3000000
- minOrders.usdt = 11
- amountPrecisions and pricePrecisions are separate precision metadata.

Official spot order documentation describes SmallOrder rejection and states the minimum total order value is 3,000,000 rial for rial markets and 11 USDT for tether markets.

Official market-data documentation describes:
- GET /v3/orderbook/SYMBOL
- GET /v3/orderbook/all
- lastUpdate as the exchange order-book update timestamp.
- bids and asks as price/quantity pairs.
- Public read access without token.
- API docs recommend avoiding sub-second polling because of cache behavior; for sustained market-book maintenance, WebSocket is recommended.

Sources:
- https://github.com/nobitex/docs-api/blob/master/source/includes/_other.md
- https://github.com/nobitex/docs-api/blob/master/source/includes/_market_trade.md
- https://github.com/nobitex/docs-api/blob/master/source/includes/_market_data.md

## 4. Conflict disposition

The owner-provided live /v2/options output conflicts with the values in current official docs and the existing repository owner decision:
- Live observation: 500,000 RLS and 0.5 USDT.
- Official docs / existing conservative floor: 3,000,000 RLS and 11 USDT.

Disposition: retain the stricter 3,000,000 RLS and 11 USDT floor until:
1. a timestamped sanitized raw /v2/options response is captured;
2. Nobitex support confirms whether the lower values are current and under what conditions;
3. the project owner explicitly approves whether to replace the conservative floor.

Do not assume that minOrders applies to every non-hub quote market unless official documentation or exchange confirmation establishes that scope.

## 5. Precision is not tick or step

The precision fields above are decimal-place/format precision metadata. They do not prove tickSize, stepSize or minQty.

A Nobitex docs-api issue titled "Add Trade Rules" requests explicit per-pair stepSize, tickSize, minQty and minNotional. This is evidence of a documentation gap, not evidence that those values are unavailable through every UI or private support channel.

Repository status also records prior observations from a one-hour live observation:
- BTCIRT observed price gap: 10 rial.
- BTCUSDT observed price gap: 0.01 USDT.
- observed volume grid: 0.000001 BTC.
- isClosed was false at that observation time.

These are REPOSITORY_OBSERVED historical observations, not current verified constraints. They must not be copied into canonical metadata as authoritative tick/step/minQty without fresh evidence and a documented acceptance decision.

## 6. Current market metadata classification

| Field | BTCIRT | BTCUSDT | Evidence / disposition |
|---|---|---|---|
| base/quote identity | BTC/IRT | BTC/USDT | symbol mapping; validate against catalog |
| amount precision | 0.000001 | 0.000001 | USER_OBSERVED |
| price precision | 10 | 0.01 | USER_OBSERVED |
| min notional | 3,000,000 RLS conservative floor | 11 USDT conservative floor | OFFICIAL_DOCUMENTED + prior owner decision; conflict with latest USER_OBSERVED |
| price tick | NOT_VERIFIED | NOT_VERIFIED | historical observed grid only |
| quantity step | NOT_VERIFIED | NOT_VERIFIED | historical volume grid only |
| min quantity | NOT_VERIFIED | NOT_VERIFIED | no authoritative per-market evidence |
| market active status | NOT_VERIFIED | NOT_VERIFIED | activeCurrencies is not market-pair status |
| fee rate and unit | NOT_VERIFIED | NOT_VERIFIED | profile skipped |
| fee deduction asset | NOT_VERIFIED | NOT_VERIFIED | profile does not by itself establish semantics |

## 7. Required next evidence

1. Capture a fresh /v2/options response with UTC timestamp, HTTP status, and SHA-256 of the sanitized response.
2. Query /market/stats for BTCIRT and BTCUSDT and record isClosed plus response timestamp. A non-closed result is a time-scoped observation, not a permanent guarantee.
3. Obtain written support confirmation or safe order-form evidence for tick, step and minQty for both symbols. Do not submit an order.
4. Run /users/profile locally with a read-only token; share only sanitized fee fields (fee, feeUsdt, isManualFee, profile ID if safe). Never share token or raw profile.
5. Establish fee unit and deduction asset from authoritative evidence before creating executable metadata.
6. Keep market_metadata.json and market-rules file empty for these symbols until every required field passes.

## 8. Safety decision

No market is promoted to executable status by this research note. No synthetic metadata, order placement, account mutation, live trading or Render configuration change is authorized or performed.
