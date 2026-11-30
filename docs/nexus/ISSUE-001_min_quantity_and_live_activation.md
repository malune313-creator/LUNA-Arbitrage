# ISSUE-001 — No executable market: min quantity and live activation

- Status: OPEN (blocked by owner input)
- Opened: 2026-11-28
- Owner: project owner (decisions); operator (live observation)
- Branch: `mvp/paper-pipeline`. Paper only. No keys, no orders.
- Related: DECISION-3, DECISION-4, DECISION-5; SYSTEM_REVIEW_2026-11-27.md

## Problem
The rules gate returns zero executable markets. `min_quantity` is not published by Nobitex
`/v2/options`. Without it, no paper order can be created, and no profitability result on real rules exists.

## Current state (verified)
- Gate: fail closed. `load_verified_rules` requires all four rules to be verified.
- DECISION-5 implemented (`derived_min_quantity.py`, `rules.py`), 586 tests pass.
- Derived rule is OFF: the service loads rules without `now_ms` or `max_reference_age_ms`.
- No official base minimum found in `nobitex/docs-api` (README; `source/` not reachable; issue #301 has none).
- Sandbox cannot reach `apiv2.nobitex.ir` (egress 403). Live depth must come from the Render service.

## Update 2026-11-28
- DECISION-8 (owner): value-based minimum replaces the base-quantity minimum. Implemented and tested (602 passed). Not deployed.

## Blockers
1. ~~Owner sets `max_reference_age_ms`~~ RESOLVED by DECISION-7: 5000 ms (recorded, not active).
2. Service must re-check reference freshness at every decision, not only at load. Not built.
3. Live depth from Render needs a workspace choice from the owner. Not selected.

## Acceptance criteria (all required before activation)
- [x] `max_reference_age_ms` recorded by the owner in writing (DECISION-7, 5000 ms).
- [ ] Per-decision freshness check in the service, with a test that a stale price excludes the market.
- [ ] Derived markets appear only when a fresh reference exists; otherwise count stays zero and the reason is logged.
- [ ] Live snapshot of depth recorded from Render, with timestamp.
- [ ] Paper run on recorded data reported with the derivation label, no profit claim.

## Next actions
1. Owner: approve activation of the rules file (DECISION-8) and confirm the Render workspace.
2. Agent: build the per-decision freshness check and its test after step 1.
3. Operator: record live depth snapshot.
4. Agent: run paper replay with labels and report results without profit claims.

## Not in scope
Live order submission, keys, withdrawals, changing `main`, and any profit claim.
