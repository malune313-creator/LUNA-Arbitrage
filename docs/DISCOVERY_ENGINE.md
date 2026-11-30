# Opportunity discovery engine (v1, paper-only)

Module: `src/luna/discovery.py`. Tests: `tests/test_discovery.py`.

## Pipeline
1. Hub policy (`market_policy.apply_market_policy`): keep markets with at least one hub side (IRR or USDT). Intermediate/intermediate markets are dropped and listed in `policy_rejected_markets`.
2. Edges (`graph_builder.build_conversion_edges`) from permitted markets only.
3. Cycles (`cycles.find_cycles`) with `min_legs` to `max_legs`, both within 3..5. Origin-anchored, so each rotation is its own candidate. Only hub origins (IRR, USDT) are kept, because the paper runner's accounting asset must be a hub.
4. Freshness (optional, when `now_ms` and `max_book_age_ms` are given): any leg with a stale book rejects the cycle (`STALE_ORDERBOOK`).
5. Book status: any leg whose status is not VALID rejects the cycle (`MARKET_UNTRUSTED`).
6. Depth-aware pricing (`stepped_pricing.price_cycle_stepped`) on a deterministic capital grid. Best tested amount = highest net profit; ties go to the smaller amount. Capacity = largest feasible grid amount.
7. Non-positive net profit rejects (`NEGATIVE_NET_PROFIT`). Pricing errors map to `INSUFFICIENT_DEPTH`, `BELOW_MARKET_MINIMUM` or `INVALID_ROUTE`.
8. Ranking (`selection.rank`): lexicographic on net profit, capacity, fewer hops, route_id.
9. Selection (`selection.select_non_overlapping`): greedy, no shared market. Rotations of one loop share markets, so only one is selected.

## Limits of v1
- Two-hub model: a simple cycle has at most 4 legs. Longer routes (up to 10 in the discussion) need chaining (`docs/CHAINING_PROPOSAL.md`), which is not built.
- Freshness is enforced only when the caller supplies `now_ms`. Otherwise the caller must validate upstream.
- Error classification maps pricing `ValueError` messages to codes. This is a stopgap; typed exceptions in pricing would be cleaner.
- Capital conflicts across the IRT and USDT portfolios are not handled here. Portfolio Controller is not built.
- Wired: `graph_builder` enforces the hub policy (R1 closed). `DiscoveryResult.selected_cycles` feeds `run_paper_session` directly (tested in `tests/test_discovery_pipeline.py`).
- No recorded Nobitex order-book data exists in this repo or its branches, so replay on real data is not possible yet.
- Synthetic books only. No claim about real-market profitability.
