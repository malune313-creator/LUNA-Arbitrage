# Route recurrence policy (re-use of a completed route)

Status: implemented as a standalone gate (`src/luna/recurrence.py`). Not yet wired into `run_paper_session`; wiring needs explicit approval.

## Rule
A route that completed a cycle may be evaluated again only when all hold:
1. The route is reconciled (not in the unreconciled set).
2. The repeat count is below `max_repeats_per_route`.
3. The new snapshot fingerprint differs from the one that completed the route (no new evidence = no re-run).
4. At least `cooldown_ms` has elapsed since the last completion.

A passing gate does not approve the route. The full pipeline still runs on the new evaluation: freshness, liquidity, stepped pricing, risk controls and available portfolio balance. A new OpportunityInstance is created.

## Denial reasons
`ROUTE_UNRECONCILED`, `IDENTITY_MISSING`, `REPEAT_LIMIT_REACHED`, `SAME_SNAPSHOT_NO_NEW_EVIDENCE`, `COOLDOWN`.

## Open items
- Wire into `run_paper_session` (needs approval).
- Replace the private `_unreconciled_routes` access with a public method on `OpportunityAdmission`.
- Loss after re-evaluation must count toward the consecutive-failure halt.
