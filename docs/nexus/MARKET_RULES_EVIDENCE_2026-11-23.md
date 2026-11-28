# Market rules evidence, 2026-11-23

Scope: evidence for tick, step, minimum quantity, minimum notional, fees and units for the Nobitex spot markets used by the paper path. No code behaviour changed. Execution stays blocked (fail closed) until tick, step and minimum quantity are verified or operator-confirmed.

## Sources and how they were obtained

| Source | Obtained by | Notes |
|---|---|---|
| `https://apiv2.nobitex.ir/v2/options` (`nobitex.minOrders`, `amountPrecisions`, `pricePrecisions`) | Operator, Termux `curl`, 2026-11-23 | Live response. Sandbox cannot reach the host (403). |
| `https://apiv2.nobitex.ir/v3/orderbook/BTCIRT` | Operator, Termux `curl`, 2026-11-23 21:02 | Live book; `lastTradePrice` 170600000000. |
| `https://nobitex.ir/pricing/` (fees) | Operator, Termux `curl`, 2026-11-23 | Official page, base tier. Re-read recommended before any run. |
| `https://nobitex.ir/policies/user-levels/` | Operator, Termux `curl`, 2026-11-23 | User levels; no fee rates. States that fee discounts use 30-day volume. |
| Trade screens (IRT and USDT order forms, order book) | Operator screenshots, 2026-11-23 17:26 to 21:04 | App shows prices in toman. |
| `https://apidocs.nobitex.ir/spot_trade/...ثبت-سفارش-جدید-اسپات` | Operator `curl`, 2026-11-23 | Order is revalidated before entering the book and may be rejected. No tick, step or minimum listed. |
| docs-api snapshot (rev d5330f0) | Local clone, 2026-11-20 | Precision examples and `minOrders` description only. |

Not reachable from the sandbox and not fetched: `apidocs.nobitex.ir/getting-started` and `.../فهرست-سفارش...` (robots block for the sandbox; the second is account-scoped and not relevant to rules). `nobitex.ir/policies/markets/` returns 404.

## Field status

| Field | Value | Status | Basis |
|---|---|---|---|
| BTCIRT fee, taker | 0.25% (base tier) | OFFICIAL_DOCUMENTED (base tier) | nobitex.ir/pricing |
| BTCUSDT fee, taker | 0.13% (base tier) | OFFICIAL_DOCUMENTED (base tier) | nobitex.ir/pricing |
| Maker fee | IRT 0.25%, USDT 0.10% | OFFICIAL_DOCUMENTED | nobitex.ir/pricing; not used (taker model) |
| `minOrders.rls` | 500000 rial | LIVE_API_OBSERVED | `/v2/options` 2026-11-23 |
| `minOrders.usdt` | 0.5 USDT | LIVE_API_OBSERVED | `/v2/options` 2026-11-23 |
| `minOrders` applies per market | yes, to all markets of that quote | INFERRED | Docs say "minimum Rial and Tether order amount"; not stated per market |
| `amountPrecisions` BTCIRT, BTCUSDT, ETHIRT | 0.000001, 0.000001, 0.00001 | LIVE_API_OBSERVED and DOCUMENTED_SAMPLE | `/v2/options`; docs sample |
| `pricePrecisions` BTCIRT, BTCUSDT, ETHIRT | 10 (rial), 0.01, 10 (rial) | LIVE_API_OBSERVED | `/v2/options` |
| Price grid, BTCIRT live book | smallest gap 10 (rial) | OBSERVED (one snapshot) | `/v3/orderbook/BTCIRT`; other gaps are real order spacing |
| tick_size (price step) | 10 rial is the candidate | OBSERVED only, not verified | Book and precision agree; no official statement |
| step_size (amount step) | unknown | UNKNOWN | Precision is not step (docs, rules.py) |
| min_quantity | unknown | UNKNOWN | Not in options, docs or the order form |
| Order form minimum message | none shown | NOT SHOWN | Buy forms for BTC/IRT and BTC/USDT show no minimum |
| Market trading status | not in public options | UNKNOWN | Status exists only on orders |

## Units (corrected finding)

- API prices for IRT markets are in **rial**. The app displays **toman** (1 toman = 10 rial).
- Evidence: `lastTradePrice` 170600000000 rial (API, 21:02) versus app 17,119,646,424 toman (21:04). The ratio is 10x and the difference is market movement.
- An earlier analysis said the order form accepted a 1-rial price step. That was wrong: the form values are toman, so the step is 1 toman = 10 rial, consistent with `pricePrecisions` 10.

## Rejected inputs

- The sample JSON with `min_notional` 3000000 rial and 11 USDT, and `min_qty`/`tick_size`/`step_size` null, is not a source. Its min_notional values disagree with the live `minOrders` (500000 rial, 0.5 USDT). It is a format example only.
- Test fixtures in `tests/` use 3000000 as synthetic values. They are not market facts.

## What blocks execution now

1. tick_size, step_size and min_quantity are unknown for every market. The loader correctly excludes all markets.
2. `minOrders` per-market application is inferred.
3. Account fee tier is not known; the base tier is used.

## Next evidence needed

- Screenshot or text of the order form error or minimum after a very small amount is entered and the button is not pressed (no order is placed).
- A second live book snapshot to confirm the 10-rial price grid over time.
- Operator confirmation of `minOrders` for one non-hub market (e.g., ADAUSDT or ADAIRT).

## Live observation, 2026-11-24 (one hour, WebSocket, operator's phone)

Source: `recorder.py` on channels `public:trades-BTCIRT`, `public:trades-BTCUSDT`, `public:market-stats-BTCIRT`, `public:market-stats-BTCUSDT`. Raw file `20261124T124155Z_a091d7_000.jsonl` (operator device, not in the repo). Analysed by `tools/nobitex_market_rules/observe.py`. 569 frames, 21 reconnects, 43 errors during the run; error details not yet reviewed. Status of every line below: OBSERVED only.

| Market | Trades frames | Distinct prices | Smallest price gap | gcd of prices | Smallest volume | gcd of volumes |
|---|---|---|---|---|---|---|
| BTCIRT | 235 | 117 | 10 rial | 10 rial | 0.000001 BTC | 0.000001 BTC |
| BTCUSDT | 93 | 54 | 0.01 USDT | 0.01 USDT | 0.000005 BTC | 0.000001 BTC |

- Market status (`isClosed`): False in every frame for both markets over the hour (BTCIRT 39 frames, BTCUSDT 38 frames).
- Interpretation: the price grid is consistent with tick 10 rial and 0.01 USDT (the tick divides the gcd). The volume grid is consistent with a step at or below 0.000001 BTC (the step divides the gcd). Executed volumes are not order minimums, so the minimum quantity is still UNKNOWN.


> Update 2026-11-28 (DECISION-6): the 3,000,000 rial / 11 USDT floor is superseded and no longer used. Minimum order value = live `minOrders` (500,000 rial / 0.5 USDT).
