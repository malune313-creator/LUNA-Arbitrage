# LUNA — Issue Register (Stage 10)

Date: 2026-11-20

| ID | Severity | Description | Root cause | Status | Fix / evidence | Regression test |
|---|---|---|---|---|---|---|
| D1 | high | IRR-origin cycles lost; route returned under another origin | rotation-invariant route_id collapsed origins | FIXED (PR open: fix/origin-anchor-cycles) | origin-anchored route_id | test_irr_origin_and_usdt_origin_are_distinct_candidates |
| D2 | high | pricer rejected any origin other than accounting asset | accounting asset hard-coded to IRR | FIXED (fix/origin-anchor-cycles) | default to cycle origin; explicit mismatch rejected | test_cycle_pricing_defaults_to_cycle_origin |
| D3 | blocking live | no market eligible from live data (fee unknown) | official public docs publish no trading-fee schedule (research/NOBITEX_PROTOCOL.md §4) | OPEN (needs exchange confirmation) | MVP uses explicit UNVERIFIED fee | registry tests |
| D4 | high | per-leg depth not checked | depth gate missing | CLOSED (opt-in) | leg_depth.py: visible depth / required base per leg, THIN_LEG_DEPTH when below min_leg_depth_ratio | done |
| D5 | high | realistic prices rejected for step misalignment | pricing did not round legs to quantity_step | MITIGATED in mvp/paper-pipeline (stepped pricing); legacy gate still xfail | stepped_pricing floors legs, residuals separate | test_stepped_pricing.py, test_pipeline_integration.py |
| D6 | low | fee model output-only | single fee mode | OPEN | fail closed on other modes | pricing tests |
| I1 | medium | archive/replay has no real data | no ingestion run yet | OPEN | record public snapshots (after Q1) | pending |
| I2 | medium | restart mid-cycle not tested | missing recovery test | CLOSED | tests/test_restart_recovery.py: cycle state, idempotent replay, portfolio reservation survive reopen | done |
| I3 | medium | WebSocket adapter not in rebuild-v2 | branch split | OPEN | port from connectivity branch after review | pending |
| I4 | low | repo CI on main is red (no src/pyproject) | incomplete sync | OPEN | sync reviewed source to main | CI |
| I5 | low | README test count from another branch | docs drift | OPEN | update README after merge | n/a |
| I6 | medium | currency naming IRT (toman, market symbols) vs IRR in code; rial/toman ratio unconfirmed | naming drift | OPEN | unify to IRT in config; confirm ratio from docs before any conversion | pending |
| I7 | medium | REST adapter does not handle TooManyRequests body or backOff | adapter error mapping | CLOSED | NobitexRateLimited; one bounded retry when backOff <= max_backoff_seconds; 429 with body mapped | done |

Open blocking items: D3 (exchange fee confirmation, external), I3 (no Nobitex WebSocket source on the connectivity branch; frame format needs a recorded sample or verified docs), I4 (CI sync to main, needs approval), I6 (IRT/IRR ratio, external). D4 closed as an opt-in gate. (I2 and I7 closed; R1 hub policy enforced in graph_builder.) Q1 docs and ToS are read (docs/research/NOBITEX_PROTOCOL.md).
