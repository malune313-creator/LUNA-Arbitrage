# LUNA — Issue Register (Stage 10)

Date: 2026-11-20

| ID | Severity | Description | Root cause | Status | Fix / evidence | Regression test |
|---|---|---|---|---|---|---|
| D1 | high | IRR-origin cycles lost; route returned under another origin | rotation-invariant route_id collapsed origins | FIXED (origin-anchored cycles on mvp/paper-pipeline; no open PR) | origin-anchored route_id | test_irr_origin_and_usdt_origin_are_distinct_candidates |
| D2 | high | pricer rejected any origin other than accounting asset | accounting asset hard-coded to IRR | FIXED (fix/origin-anchor-cycles) | default to cycle origin; explicit mismatch rejected | test_cycle_pricing_defaults_to_cycle_origin |
| D3 | blocking live | no market eligible from live data (fee unknown) | official public docs publish no trading-fee schedule (docs/research/NOBITEX_PROTOCOL.md §4) | OPEN (needs exchange confirmation) | MVP uses explicit UNVERIFIED fee | registry tests |
| D4 | high | per-leg depth not checked | depth gate missing | CLOSED (opt-in) | leg_depth.py: visible depth / required base per leg, THIN_LEG_DEPTH when below min_leg_depth_ratio | done |
| D5 | high | realistic prices rejected for step misalignment | pricing did not round legs to quantity_step | OPEN: stepped pricing in place; strict xfail test_realistic_prices_are_not_rejected_for_step_alignment pending design approval (D5) | stepped_pricing floors legs, residuals separate | test_stepped_pricing.py, test_pipeline_integration.py |
| D6 | low | fee model output-only | single fee mode | OPEN | fail closed on other modes | pricing tests |
| I1 | medium | no multi-hour recording; one 27.5 MB snapshot file analyzed and replayed (docs/RECORDED_SNAPSHOT_ANALYSIS.md) | recorder run not yet performed on a long window | OPEN | run `python -m luna.recorder` for several hours and replay (docs/RECORDER.md) | tests/test_recorder.py, tests/test_replay.py |
| I2 | medium | restart mid-cycle not tested | missing recovery test | CLOSED | tests/test_restart_recovery.py: cycle state, idempotent replay, portfolio reservation survive reopen | done |
| I3 | medium | WebSocket adapter not in rebuild-v2; documented spec in docs/NOBITEX_WEBSOCKET_SPEC.md, frame envelope unverified | no recorded sample; no source on connectivity branch | OPEN (needs recorded frame sample or approval to implement against documented payload) | offline adapter with fail-closed parsing after sample | pending |
| I4 | low | repo CI on main is red: main contains only .github, docs and README (no pyproject.toml, src or tests); CI runs `pip install -e '.[test]'` and fails | incomplete sync of main (verified 2026-11-20 with git ls-tree origin/main) | OPEN (needs approval to change main) | fast-forward or merge the reviewed branch into main after approval | CI |
| I5 | low | README test count from another branch | docs drift | OPEN | update README after merge | n/a |
| I6 | medium | currency naming IRT (toman, market symbols) vs IRR in code; default hub was IRR, so real IRT markets were dropped | naming drift | CLOSED 2026-11-21: DEFAULT_HUBS = {IRT, USDT}; fixtures migrated; regression test test_default_policy_permits_real_irt_market; rial/toman ratio still unconfirmed and not used | docs/research/NOBITEX_PROTOCOL.md §7 | test_market_policy.py, test_discovery_hubs.py |
| I7 | medium | REST adapter does not handle TooManyRequests body or backOff | adapter error mapping | CLOSED | NobitexRateLimited; one bounded retry when backOff <= max_backoff_seconds; 429 with body mapped | done |

Open blocking items: D3 (exchange fee confirmation, external), I3 (no Nobitex WebSocket source on the connectivity branch; frame format needs a recorded sample or verified docs), I4 (CI sync to main, needs approval), I6 (IRT/IRR ratio, external). D4 closed as an opt-in gate. (I2 and I7 closed; R1 hub policy enforced in graph_builder.) Q1 docs and ToS are read (docs/research/NOBITEX_PROTOCOL.md).
