# Recorded Nobitex snapshot analysis (2026-11-20)

Input: `ceb88283-nobitex_books.jsonl` (60 snapshots, 28.8 MB, supplied by the user; not committed). Reproduce with `analysis/run_discovery.py` and `analysis/cross_rate_check.py`.

No profit claim is made. All profits below are upper bounds at stated assumptions.

## Data profile
- 60 snapshots over 334 s. Gap between snapshots: median 5.0 s, min 1.5 s, max 48.8 s.
- 524 symbols, every one quoted in IRT or USDT (262 each). The hub policy for IRT and USDT admits all of them.
- 466 symbols have both sides in every snapshot. 3,480 symbol-snapshot entries have an empty side (about 11%).
- No crossed or unsorted books.
- Received time minus `lastUpdate`: min -195 ms, median 581 ms, p95 1,403 ms, max 3,834 ms. The negative values mean the exchange clock runs ahead of ours. This does not separate clock offset from network delay (M-6 partly measured).

## Finding 1: `lastUpdate` is a poll stamp, not a change signal
- `lastUpdate` changed on all 30,916 symbol-poll pairs.
- In 14,749 of them (47.7%) the bid and ask content was identical to the previous poll.
- 62 symbols never changed content across the 60 snapshots.
- Consequence: a freshness gate that reads `lastUpdate` will pass stale books. Freshness must be measured as time since the last content change, computed by us.

## Finding 2: Cross-rate consistency is tight, with one persistent outlier
- For 13,920 asset-snapshot pairs, the implied USDT/IRT from the asset's IRT and USDT mids, compared with the direct USDTIRT mid: median 0.23%, p90 0.83%, p99 2.2%.
- 7.3% of pairs deviate by more than 1%. 0.4% deviate by more than 5%.
- RDNT deviates by -46.1% in every snapshot. The RDNTIRT ask is 7,500 IRT with 13,333 RDNT visible. The RDNTUSDT bid is 0.00427 USDT, which implies about 11,600 IRT.
- The cause is not established. Candidates: a stale or placeholder order, an IRT price-unit issue (I6), or a real dislocation blocked by transfer, fee, or withdrawal constraints. This is UNVERIFIED.

## Finding 3: The engine's top result is that outlier
- Discovery with the default IRR hub found 0 cycles on this data. Cause: `discover()` ignored `config.hubs` when building the graph. Fixed in commit `8076c2d`, with regression tests. Default behavior is unchanged.
- With hubs set to IRT and USDT: 108,112 cycles per snapshot. Priced routes per snapshot: median 696 at fee 0, median 519 at fee 0.1%.
- The best route is `IRT>RDNT>USDT>JUP>IRT` in all 60 snapshots. Net profit at fee 0 is about 5,744 IRT on 10,000 IRT (57%). It is an artifact of Finding 2, not a market fact.
- Routes through RDNT dominate the top-3 list in every snapshot at both fee levels.

## Assumptions behind these numbers (all UNVERIFIED)
- Fee: 0 and 0.1% per leg. The official schedule is not available (D3).
- Constraints: quantity_step 1e-8, no minimums. The real values are not in the file.
- Freshness: `received_ms` used as now, max age 5,000 ms.
- Hubs: IRT and USDT (I6). The engine default is IRR.

## Implications for the design
1. Quarantine routes whose cross-rate deviation exceeds a threshold that persists across snapshots. Treat it as a data or liquidity anomaly, not an opportunity. The threshold is an operator choice; 1% and 5% are the observed breakpoints.
2. Replace `lastUpdate`-based freshness with content-change age.
3. Use the persistence metric from `execution_eval` over these snapshots, with the 5 s cadence. A route that never changes has no meaningful half-life.
4. Decide the hub default (I6) before any further discovery run. Requires approval.

## Gated re-run (data-quality gates, opt-in)

Gates: liveness (received within 30 s), cross-rate quarantine at 5% over 3 consecutive observations. The content-age guard is disabled (`None`) because this recording is 334 s long, shorter than any useful guard, and the hub USDTIRT is quiet most of the time (changed 3 times; median unchanged ~115 s).

| snapshot | unfiltered priced (fee 0.1%) | gated priced | quarantined | top route (gated) |
|---|---|---|---|---|
| 15 | 408 | 182 | 2 (RDNT pair) | PROVE route, ~162 IRT on 10,000 |
| 45 | 510 | 286 | 2 | PROVE route, ~257 IRT on 10,000 |
| 59 | 539 | 313 | 2 | PROVE route, ~273 IRT on 10,000 |

Quarantine removes the RDNT artifact. The remaining top routes rely on PROVE and JUP, whose cross-rate deviations are about 1.6% and 2.8%. Those are below the 5% threshold but above the 1% warning level. Whether they are real is UNVERIFIED. They must pass execution evaluation (latency, unwind, slippage) and replay before any claim.

Earlier freshness design (content age 60 s) was rejected: it would have emptied the results at 3 of 4 tested snapshots because of the quiet hub.

## Replay through execution evaluation (REPLAYED, fee 0.1% UNVERIFIED, constraints placeholder)

Command: `python3 -m luna.replay <recording> --indices 15,30,45,59 --fee 0.001 --top 20`. Each of the top 20 gated routes per snapshot is evaluated across the whole recording with latency 0, 5 s, 10 s. Result: 80 routes, 79 ACCEPTED, 1 INFEASIBLE_AT_REQUIRED_LATENCY; worst unwind loss 0.3% to 1.9% of the amount.

Reading these results:
- Latency does not change any profit. The first leg is priced at t0 by convention. The other legs of the top routes use JUPIRT, JUPUSDT, USDTIRT and PROVEUSDT, which changed content 6, 1, 2 and 4 times in 334 s. The lookup was checked: a 5 s delay does select the next snapshot's book (PROVEIRT ask changed from 388110 to 384370 at +5 s).
- Acceptance here means "these quotes did not move within the test window". It is not evidence of executability. Quiet quotes are exactly what a stale or thin market looks like, and liveness does not detect them.
- The content-age guard would catch them, but a 334 s recording cannot evaluate it (warm-up). A longer recording is required.

Status: not a profit claim. The replay pipeline works end to end; the evidence it produces is insufficient for any decision. Required before any claim: recordings of several hours, the content-age guard evaluated on them, exchange rules (fee, step, minimum) from an official source, and a measured latency (M-11).
