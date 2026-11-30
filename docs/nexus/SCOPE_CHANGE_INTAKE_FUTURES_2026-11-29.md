# NEXUS scope-change intake: futures market (2026-11-29)

Status: INTAKE ONLY. No code, no research output, no approval. The owner decides.

## Why this is a scope change
- The project scope excludes futures, margin and leverage (`RULES_CONSOLIDATED_2026-11-28`, Market row, OWNER).
- NEXUS drift rule: work that departs from the approved goal needs an owner decision before continuation.
- Therefore no futures code, data, or venue integration is started under the current approval.

## Questions the owner must answer before any research
1. Which venue? Nobitex is spot-only in this project; a futures venue must be named explicitly.
2. Is the change paper-only, as now? Live futures is a separate, higher-risk gate.
3. Leverage: excluded now. Keep excluded, or allow a fixed cap? Any leverage needs its own risk record.
4. Does the change replace or extend LUNA? A separate project is safer than mixing spot and futures rules.

## Required evidence before a design (if approved)
- Official API documentation for the chosen venue: endpoints, limits, funding and liquidation rules, fee tiers.
- Contract specifications: tick, step, contract size, minimum notional (none of these are verified here).
- Risk model for leverage and liquidation; without it, futures are not analysed.
- Independent review of live-trading risk before any execution (project gate).

## Options
- A. Keep the project spot-only. Decline the futures change. (Lowest risk.)
- B. Open a separate project for futures research (paper only), with its own NEXUS record and gates.
- C. Extend this project to futures under a formal scope change. Highest coordination cost.

## Recommendation (not an approval)
Option B if the goal is research. Option A if the goal is this project's current spot strategy.
