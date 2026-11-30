# UNVERIFIED inputs and claims

Every item here is not established by a live or recorded source. Nothing below may be presented as a market fact. Snapshot date for documentary sources: 2026-11-20 (nobitex/docs-api @ d5330f0).

| ID | Input or claim | Current handling | What would verify it |
|---|---|---|---|
| D3 | Trading fee schedule | PARTLY RESOLVED 2026-11-23. Official page nobitex.ir/pricing (operator copy) gives the base 30-day tier taker rates: IRT 0.25%, USDT 0.13%; maker IRT 0.25%, USDT 0.10%. Used as taker in the model. Still open: the tier applies per account 30-day volume, so VIP tiers are not modelled; the page's maker rates are not used because arbitrage takes liquidity. Break-even fee module still reports thresholds only; no profit is claimed. | Confirm the page is current on the day of any run, or account fee data for tier |
| I6 | IRT/IRR naming and conversion ratio | Names kept as in market symbols; no ratio is applied. Research 2026-11-20: no official ratio statement found in docs-api; the snapshot's quote assets are IRT and USDT only | Official statement of the ratio; market list with asset codes |
| M-1 | Live market list | Documentary snapshot only (`_symbols.md`) | Live GET of the market list from an allowed network |
| M-2 | USDT/IRR direct market (`USDTIRR`) | Present in the snapshot, assumed usable | Live listing and order book |
| M-3 | Minimum cycle length of 4 legs (user observation) | Not assumed in code; discovery prices 3 to 5 legs | Replay on recorded books counting profitable 3-leg and 4-leg cycles |
| M-4 | Ten-leg routes | Not built. Under two hubs, simple cycles are at most 4 legs | Third hub in the live list, or an approved chaining design |
| M-5 | Book freshness thresholds | Values in tests are synthetic | Measured latency and update rates on recorded data |
| M-6 | Clock offset with the exchange | Not measured | Server time comparison over many samples |
| M-7 | Order-book depth per leg (D4) | Not implemented; only pricing failures are reported | Per-leg depth gate, then replay |
| M-8 | REST rate limits (300/min book, 60/min trades) and backOff body | From docs only | Observed responses under load |
| M-9 | WebSocket feed (I3) | Not implemented. Documented spec recorded in docs/NOBITEX_WEBSOCKET_SPEC.md; frame envelope and fossil delta unverified | One recorded frame session from an allowed network, then offline tests |
| M-10 | Profitability of any route | No claim. All results are synthetic | Replay on recorded data with snapshot date |
| M-11 | Execution latency per leg (`required_latency_ms`) | Operator input only; no measured value in repo | Measured round-trip time from the paper host to the exchange, over many samples |
| M-12 | Unwind model (single direct market, residue counted as zero) | Conservative design choice, not market data | Replay of real failure cases; compare with actual unwind results |
| M-13 | Slippage cap and unwind-loss ratio thresholds | Operator inputs; no default | Distribution of measured values on recorded data before choosing a cap |
| M-14 | Partial fill and queue behavior | Not modeled; all legs assumed fully filled | Recorded execution fills in a live or test environment |
| M-15 | Liveness window (30 s) and cross-rate quarantine threshold (5%, 3 observations) | Operator inputs; 1% would quarantine normal-looking markets (13 assets on recorded data) | Review on longer recordings; compare with replayed outcomes |
| M-16 | Content-age guard (disabled by default) | Cannot be evaluated on a 334 s recording; needs warm-up on live data | Enable after a live warm-up period and measure how often quiet hubs are rejected |
| M-17 | Exchange rate limit for `/v3/orderbook/all` | Docs state 300/min for `/v3/orderbook/SYMBOL`; the all-symbols endpoint's own limit is not stated. Recorder uses 60/min locally | Observe 429 replies from the endpoint during a long recording |
