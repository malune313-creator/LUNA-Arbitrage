# Engine audit, 2026-11-29 (NEXUS G2)

Scope: every engine in the LUNA structure, checked against code, tests and wiring. Paper only.
Result: 628 tests pass. This audit is not a live test.

## Engines
| Engine | Code | Tests | Live wiring | Status | Gap |
|---|---|---|---|---|---|
| Connectivity (REST) | nobitex_rest, mvp/feed | yes | yes | complete | live behaviour not verified from deployment network |
| Connectivity (WebSocket) | mvp/ws_feed, wsclient | yes | yes | complete in code | live stability not measured; ref-drop counters only |
| Request budget | request_budget, rate_policy | yes | yes (300/min ceiling, 1 s poll) | complete | official limits unverified (owner table only) |
| Rules gate | mvp/rules | yes (23) | yes | complete | no verified tick/step; no rules file on live service |
| Value-based minimum (DECISION-8) | rules, exchange_snapshot | yes | gated closed | complete | owner_activation block needed |
| Derived minimum (DECISION-5) | derived_min_quantity | yes | off | complete, disabled | owner decision |
| Freshness 5 s (DECISION-7) | derived_min_quantity.decision_freshness, service | yes | yes | complete | feed window still 10 s (stricter hunt check applies) |
| Market graph and discovery | graph_builder, discovery, cycles | yes | yes | complete | universe small (4 to 6 markets observed) |
| Pricing (depth walk, fees) | cycle_pricing, stepped_pricing | yes | yes | complete | fees base tier only; no tick/step-rounded pricing without rules |
| Liquidity and depth | liquidity, leg_depth | yes | yes | complete | own impact modelled by blocking shared markets, not by reducing depth |
| Slippage | slippage | yes | modules only | built, not wired | value not given (owner) |
| Recurrence | recurrence | yes | modules only | built, not wired | value not given (owner) |
| Stress test (adverse move) | not built | no | no | planned | owner values needed |
| Risk controls | risk, risk_controls, controls | yes | yes | complete | per-cycle and daily limits use configured values |
| Re-entry control | service (fingerprint, consumed) | yes | yes | complete | time cooldown now 0 (DECISION-9) |
| Paper ledger and settlement | paper_ledger, settlement | yes | yes | complete | state directory ephemeral on Render (see below) |
| Unwind / partial fills | journal, execution_eval (analysis) | partial | no | gap | not in live path; no live execution |
| Journal and replay | journal, replay | yes | manual | complete (tools) | needs REST recordings; WebSocket input not supported |
| Data log | data_log | yes | manual | complete (tools) | no scheduled job |
| Monitoring | monitoring | no | no | orphan | no users |
| Validated pricing | validated_pricing | yes | no | orphan | no users |
| Break-even | break_even | yes | one non-src user | orphan-like | check the user |
| Admission (2 modules) | cycle_admission, cycle_execution_admission | yes | no | orphan | no users |
| Order placement guard | rate_policy.OrderPlacementGuard | yes | no | prepared | orders disabled by policy |
| Dashboard | mvp/web, dashboard_page | yes | yes | complete | read-only; token required off loopback |

## Change made in this audit
- `paper_config.HUNT_MAX_BOOK_AGE_MS`: 30 000 ms -> 5 000 ms. The hunt path used by replay and simulation
  still had the old 30 s value after DECISION-7. Live already passed 5 s; this aligns the default.
  Tests: 628 pass.

## Gaps that need an owner decision (not changed)
1. **State persistence on Render:** `LUNA_STATE_DIR` for luna-sim is `/tmp/luna-sim`, which is ephemeral.
   A restart loses the paper ledger and the deduplication state. Owner decides storage.
2. **Feed window 10 s:** `ws_max_age_ms` (config). Lower to 5 s or keep, owner decides.
3. **Orphan modules:** validated_pricing, monitoring, cycle_admission, cycle_execution_admission (and
   break_even, to confirm). Wire or delete, owner decides.
4. **Stress test and slippage/recurrence values:** owner gives values.
5. **Unwind model in the live path:** needed before any live execution; not part of paper.
6. **DECISION-3 tick and step:** owner acknowledgement or operator evidence.

## Verdict
Engines that are on the live path are complete in code and tested on synthetic data. Gaps are either owner decisions
(values, storage, orphan modules) or evidence that only a live run can give (latency, stability, real rules).
