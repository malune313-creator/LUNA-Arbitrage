# Chained opportunities (proposal, awaiting approval)

Status: proposal only. No code. Requires approval before implementation, because it changes how state carries across cycles.

## Idea
After a cycle completes, the funds sit in a hub asset (IRR or USDT). If a new permitted route starts from that hub and is profitable on fresh evidence, it may be taken as the next link of a chain. A chain is an ordered list of links L1..Lk with a total leg count bounded by `max_chain_legs` (configurable; the observed target is 10, not yet verified on Nobitex data).

## Rules
1. Each link is evaluated as a new opportunity, not as a projection of the previous one.
2. Link i+1 starts from the actual settled balance of its origin hub after link i. Projected amounts are never used as capital.
3. Link i+1 requires a snapshot newer than the one that completed link i (recurrence gate, `docs/RECURRENCE_POLICY.md`).
4. Each link passes the full pipeline: freshness, liquidity, stepped pricing, fees, risk controls, portfolio availability.
5. No lookahead by default: link i+1 is evaluated only after link i is settled (paper settlement). Lookahead is an optimisation and needs its own approval.
6. Stop conditions: a link with non-positive net profit, any risk halt, the kill switch, `max_chain_legs` reached, or a per-chain time budget exceeded.
7. P&L is reported per link and per chain: chain P&L = final hub balance minus initial hub balance.

## Parity constraint (why a 10-leg chain needs a model decision)
Under the two-hub policy, every market touches IRR or USDT, so consecutive non-hub assets are not allowed. A closed simple cycle therefore has at most 4 legs (2 hubs, each visited once). A closed chain of 4-leg links gives totals of 4, 8, 12, and so on. A total of 10 legs needs either an open walk (a path that does not close per link, with holdings tracked across links) or a third hub. Choosing between these is a design decision. Do not implement either before approval.

## Open questions
- Third hub: RESOLVED FOR NOW. The official docs snapshot (nobitex/docs-api @ d5330f0, `source/includes/_symbols.md`) lists quote assets IRT and USDT only (for example BTCIRT, USDTIRT, BTCUSDT). No BTC/ETH-quoted market appears. The base model therefore stays two-hub. Re-check against the live market list before release, because the live endpoint was not reachable from this sandbox.
- Structural note: USDTIRT exists in the snapshot, so a 3-leg triangle IRR→USDT→X→IRR is structurally possible. The observed minimum of 4 legs must come from profitability or liquidity, which needs measurement on recorded data, not from market structure.
- Open walk versus closed links: which one is accepted?
- Is there a minimum profit per link, separate from the per-chain minimum?
